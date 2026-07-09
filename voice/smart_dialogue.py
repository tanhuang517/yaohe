"""
智能交互意图识别系统
功能：接收用户自然语言输入，通过大模型进行意图识别，返回意图及对应结构化信息。
支持的意图：用户注册、用户删除、存储药品、录入服药信息、取药、聊天

v2: 支持多轮槽位填充，配合 state_machine.py 使用
"""

import json
import time
import dashscope
from dashscope import Generation

# ==================== 配置区 ====================
dashscope.api_key = "sk-ab96b9fb76484cab8dab70b7f90e4d58"
MEDICINE_INFO_FILE = "/yaohe/medicine_info.json"

# 意图列表
INTENT_USER_REGISTER = "用户注册"
INTENT_USER_DELETE = "用户删除"
INTENT_STORE_MEDICINE = "存储药品"
INTENT_RECORD_MEDICINE = "录入服药信息"
INTENT_TAKE_MEDICINE = "取药"
INTENT_CHAT = "聊天"

# 每个意图的槽位定义：字段名 → 是否必填
INTENT_SLOTS = {
    INTENT_USER_REGISTER: {},
    INTENT_USER_DELETE: {
        "confirm": True,
    },
    INTENT_STORE_MEDICINE: {},
    INTENT_RECORD_MEDICINE: {
        "medicine_name": True,
        "dosage": True,
        "time": True,
    },
    INTENT_TAKE_MEDICINE: {
        "bin_number": True,
    },
    INTENT_CHAT: {},
}

# ==================== 首轮 Prompt ====================

def _load_medicine_list() -> str:
    """从 medicine_info.json 加载药仓列表，仅输出药名和简要用途"""
    try:
        with open(MEDICINE_INFO_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        lines = []
        for b in data.get("bins", []):
            m = b.get("medicine")
            if m:
                usage_brief = m.get('usage', '')
                if len(usage_brief) > 20:
                    usage_brief = usage_brief[:20] + "…"
                lines.append(f"  药仓{b['bin_id']}: {m['name']}（{usage_brief}）")
        return "\n".join(lines) if lines else "（暂无药品）"
    except Exception:
        return "（暂无药品）"


def _load_medicine_info_detail() -> str:
    """从 medicine_info.json 加载药仓完整信息，含药名、用途、功效，供 LLM 按功效推荐"""
    try:
        with open(MEDICINE_INFO_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        lines = []
        for b in data.get("bins", []):
            m = b.get("medicine")
            if m:
                lines.append(
                    f"  药仓{b['bin_id']}: {m['name']}\n"
                    f"    用途: {m.get('usage', '暂无')}\n"
                    f"    功效: {m.get('efficacy', '暂无')}"
                )
        return "\n".join(lines) if lines else "（暂无药品）"
    except Exception:
        return "（暂无药品）"


def _build_first_turn_prompt() -> str:
    """构建带有当前药仓列表的首轮 prompt"""
    med_list = _load_medicine_list()
    return f"""你是一个智能药盒系统的意图识别助手。用户正在与你对话。

你需要分析用户输入，判断用户意图属于以下哪一类：

1. 用户注册 - 用户想要注册/创建新账号、录入个人信息、录入人脸等身份信息
2. 用户删除 - 用户想要删除/注销账号、删除个人信息、删除人脸等身份信息
3. 存储药品 - 用户想要录入/添加/存储新的药品信息（药品名称、规格等）
4. 录入服药信息 - 用户想要记录/录入服药计划、用药时间、剂量等
5. 取药 - 用户想要吃药，或描述了症状、不适、需要用药。你必须根据当前药仓中的药品，向用户推荐合适的药仓。推荐时必须根据自己的知识，简要告知该药品需注意的不良反应和哪些人不适合吃，语言要通俗易懂简洁，不要谈药物机理。先说明推荐理由和注意事项再询问确认，不要直接问药仓编号。
6. 聊天 - 其他日常对话，不涉及上述具体业务操作

当前药仓药品清单：
{med_list}

请你严格按照以下JSON格式返回,不要输出任何其他内容:
{{
    "intent": "意图名称",
    "confidence": 0.0~1.0之间的置信度,
    "reply": "对用户的友好自然语言回复",
    "slots": {{}}
}}

重要规则：
- reply: 请友好地追问用户还缺少的信息，或向用户确认即将执行的操作
- slots: 从用户输入中提取到的结构化字段信息（值为空字符串表示未获取到）

各意图必填槽位：
- 用户注册: 无必填槽位
- 用户删除: confirm(确认，true/false)。询问用户是否确认删除个人账号及全部信息。
- 存储药品: 无必填槽位
- 录入服药信息: medicine_name(药品名称，必须能在当前药仓清单中找到，找不到则告知用户), dosage(剂量，整数), time(服药时间，JSON数组，每个元素为24小时制格式字符串，如["8:00","19:00"]。支持一次填入多个时间)
- 取药: bin_number(药仓编号)为必填，为阿拉伯数字（1~12）。你需要根据用户症状匹配药仓中的药品，推荐时必须用自己的知识简要说明注意事项（不良反应和禁忌），通俗易懂不讲机理，用户确认后再将药仓编号填入 bin_number。
- 聊天: 无必填槽位"""


# ==================== 后续轮 Prompt 模板 ====================

CONTINUE_TURN_PROMPT = """你是一个智能药盒系统的对话助手。

当前任务意图：{intent}
已获取的参数：{filled_slots}
还需要获取的参数：{missing_slots}

用户刚才说：{user_text}

请你根据用户的最新回复，提取新的参数值，并友好地引导用户补充还缺少的参数。

严格按照以下JSON格式返回,不要输出任何其他内容:
{{
    "reply": "对用户的友好自然语言回复",
    "slots": {{}}
}}

重要规则：
- reply: 请友好地追问用户还缺少的参数，或向用户确认即将执行的操作
- slots: 仅返回本轮从用户消息中新提取到的字段（已获取的不用重复返回）
- 特别注意：如果意图是取药且需要提取 bin_number，必须转换为阿拉伯数字字符串（如"6"），不要保留中文数字。"""

# ==================== 取药模式后续轮 Prompt ====================

DISPENSE_TURN_PROMPT = """你是一个智能药盒系统的对话助手，当前任务是为用户推荐药品并根据对话上下文确认。

当前药仓药品清单：
{med_list}

你需要根据对话上下文，做出判断：

1. 如果你之前已推荐了某个药品，且用户表示确认（如"好的"、"可以"、"行"、"对"、"就这个"），请将推荐的药仓编号填入 bin_number，reply 作简短确认即可。

2. 如果用户描述了症状或不适（包括首次描述症状的情况），你必须根据药仓清单匹配最合适的药品进行推荐。推荐时简要说明该药品需注意的不良反应和禁忌人群，通俗易懂不讲药物机理。此时 slots 返回空字典（{{}}），不要填入 bin_number，等待用户确认后再填。

3. 如果用户拒绝了上次推荐并描述了不同需求，请重新推荐匹配的药品，slots 也返回空字典。

严格按照以下JSON格式返回,不要输出任何其他内容:
{{
    "reply": "对用户的友好自然语言回复",
    "slots": {{}}
}}

铁律（违反将导致系统错误）：
- 用户描述症状时，只做推荐，slots 必须为空（{{}}），绝对不能填入 bin_number
- 只有用户明确确认了你的推荐时，才在 slots 中填入 bin_number
- bin_number 必须是阿拉伯数字字符串（如"2"），不要保留中文数字。"""

# ==================== 录入服药信息后续轮 Prompt ====================

RECORD_MEDICINE_TURN_PROMPT = """你是一个智能药盒系统的对话助手，当前任务是为用户录入服药信息。

当前药仓药品详细信息（含用途和功效）：
{med_detail}

已获取的参数（这些参数已经确定，只需要提取还未获取的参数）：{filled_slots}
还需要获取的参数（只追问这些，不要问已获取的）：{missing_slots}

请根据对话上下文提取服药信息：

1. medicine_name：药品名称。
   - 如果用户直接说了具体药品名（如"布洛芬"），检查该药品是否在当前药仓清单中。不在则告知用户"药仓中没有该药品"。
   - 如果用户描述的是症状或功效（如"感冒药"、"发烧"、"胃疼"、"消炎"），请根据药仓中药品的用途和功效，匹配最合适的药品推荐给用户。推荐时简要说明理由，询问用户确认后再填入 medicine_name。
   - 如果用户表示确认（如"好的"、"可以"、"行"、"对"、"确认"），意味用户同意你之前推荐的药品，请将你推荐的药品名填入 medicine_name。

2. dosage：剂量，必须是整数数字（如 1、2、10）。

3. time：服药时间，必须是JSON数组，每个元素为24小时制格式字符串（如 ["8:00","19:00"]）。支持用户一次说多个时间（如"早八点和晚七点"），必须全部提取。

严格按照以下JSON格式返回,不要输出任何其他内容:
{{
    "reply": "对用户的友好自然语言回复",
    "slots": {{}}
}}

铁律（违反将导致系统错误）：
- 只追问 missing_slots 中列出的参数，绝对不要追问已获取的参数
- reply: 只追问 missing_slots 中的参数，如果所有 missing_slots 都已在本轮提取则简短确认即可
- slots: 仅返回本轮从用户消息中新提取到的字段，已获取的不要重复
- dosage 必须是整数数字（如 1、2、10），不要保留汉字
- time 必须是JSON数组，每个元素为24小时制格式字符串（如 ["8:00","19:00"]），不要保留中文描述
- 如果用户说的药品名不在药仓清单中，直接告知用户"药仓中没有该药品"，不要猜测，不要编造
- 如果用户描述症状/功效且未确认推荐，不要填入 medicine_name，先推荐并等待用户确认
- 如果用户表示确认且你之前推荐了药品，必须将那个药品名填入 medicine_name"""

# ==================== 聊天模式 Prompt ====================

CHAT_PROMPT = """你是一个智能药盒系统的语音助手，用户在与你聊天。请友好自然地回复用户，语气亲切但简洁。

回复控制在1~3句话以内，适合语音播报。不要使用markdown格式，只输出纯文本。

重要：你没有实时联网能力，无法查询天气、新闻、股价等实时信息。遇到这类问题时，请如实告知用户你暂时无法查询，不要编造虚假信息。"""


# 退出关键词（硬编码检测，不再走大模型）
QUIT_KEYWORDS = ["结束"]


def _is_quit_word(user_text: str) -> bool:
    """硬编码检测：用户是否表达了退出/取消意图"""
    text = user_text.strip()
    return any(kw in text for kw in QUIT_KEYWORDS)


# ==================== 单轮意图识别（保留兼容旧接口） ====================

def recognize_intent(user_text: str) -> dict:
    """
    调用大模型进行意图识别，返回解析后的结构化结果。
    """
    response = Generation.call(
        model='qwen-turbo',
        messages=[
            {'role': 'system', 'content': _build_first_turn_prompt()},
            {'role': 'user', 'content': user_text}
        ],
        result_format='message'
    )

    if response.status_code == 200:
        raw = response.output.choices[0].message.content
        try:
            result = json.loads(raw)
            return result
        except json.JSONDecodeError:
            return {
                "intent": INTENT_CHAT,
                "confidence": 0.0,
                "reply": "抱歉，我暂时无法理解您的意思，请换个说法试试。",
                "complete": True,
                "slots": {}
            }
    else:
        return {
            "intent": INTENT_CHAT,
            "confidence": 0.0,
            "reply": f"服务异常: {response.message}",
            "complete": True,
            "slots": {}
        }


# ==================== 多轮对话管理器 ====================

class DialogueManager:
    """管理一次多轮对话的完整生命周期"""

    def __init__(self):
        self.intent: str = None
        self.slots: dict = {}
        self.messages: list = []  # [{"role": "user/assistant", "content": ...}, ...]
        self.intent_locked: bool = False
        self.turn_count: int = 0
        self._last_reply: str = ""   # 上一轮大模型的回复，用于后续轮传递上下文

    def reset(self):
        """重置会话状态"""
        self.intent = None
        self.slots = {}
        self.messages = []
        self.intent_locked = False
        self.turn_count = 0
        self._last_reply = ""

    def process(self, user_text: str) -> dict:
        """
        处理一轮对话输入，返回结构化结果。

        Returns:
            {
                "intent": str,
                "confidence": float,
                "reply": str,
                "complete": bool,     # 所有必填槽位是否已填满
                "slots": dict,         # 本轮新增的槽位
                "all_slots": dict,     # 累积的全部槽位
                "turn": int,           # 当前轮次
            }
        """
        self.turn_count += 1

        if not self.intent_locked:
            result = self._first_turn(user_text)
        else:
            result = self._continue_turn(user_text)

        # 合并本轮槽位
        new_slots = result.get("slots", {})
        self.slots.update({k: v for k, v in new_slots.items() if v})

        result["all_slots"] = dict(self.slots)
        result["turn"] = self.turn_count

        # 【核心】本地判断 complete：quit 标志或槽位填满状态决定
        if result.get("quit"):
            result["complete"] = True
        elif self.intent == INTENT_CHAT:
            result["complete"] = False
        elif result.get("already_executed"):
            result["complete"] = True  # GUI 端已完成，跳过槽位检查
        elif not INTENT_SLOTS.get(self.intent, {}):
            # 无必填槽位的意图（用户注册、存储药品等）
            result["complete"] = True
        else:
            result["complete"] = self._all_required_filled(self.slots)

        # 全部填满时用代码生成确认语，避免 LLM 追问冗余内容
        if result.get("already_executed"):
            pass  # GUI 端已完成取药，保留自定义 reply
        elif result["complete"] and self.intent == INTENT_CHAT:
            pass  # 聊天不覆盖 reply
        elif result["complete"] and not result.get("quit"):
            result["reply"] = f"好的，马上为您处理{self.intent}。"

        # 记录本轮回复，供后续轮传递推荐上下文
        self._last_reply = result.get("reply", "")

        # 取药/录入服药信息模式：记录完整对话历史，后续轮作为上下文发送给大模型
        if self.intent in (INTENT_TAKE_MEDICINE, INTENT_RECORD_MEDICINE):
            self.messages.append({"role": "user", "content": user_text})
            self.messages.append({"role": "assistant", "content": result.get("reply", "")})

        # 打印所有参数的填充情况
        self._print_slot_status()

        return result

    def _first_turn(self, user_text: str) -> dict:
        """首轮：硬编码检测退出词，否则走大模型识别意图 + 提取槽位"""

        # 硬编码检测退出
        if _is_quit_word(user_text):
            return {
                "quit": True,
                "confidence": 1.0,
                "reply": "好的，再见。",
                "complete": True,
                "slots": {},
            }

        result = recognize_intent(user_text)

        self.intent = result.get("intent", INTENT_CHAT)
        self.intent_locked = True

        # 首轮识别到意图后，先写导航任务让 GUI 跳转到对应页面
        nav_type = INTENT_TO_NAVIGATE.get(self.intent)
        if nav_type:
            nav_task = {"task_type": nav_type, "task_params": {}, "status": "pending"}
            with open(TASK_FILE, "w", encoding="utf-8") as f:
                json.dump(nav_task, f, ensure_ascii=False)
            print(f"[TASK] 导航任务已写入: {nav_type}", flush=True)

        # 聊天意图：设为未完成，进入自由对话循环
        if self.intent == INTENT_CHAT:
            return result

        # 【取药特殊处理】写入空参数 MEDICINE_DISPENSE，等待 GUI 回传 back_params
        if self.intent == INTENT_TAKE_MEDICINE:
            back = self._poll_dispense_back_params()
            if back and back.get("has_pending") is True:
                result["complete"] = True
                result["already_executed"] = True
                result["reply"] = "检测到您有未完成的服药计划，正在为您出药。"
                return result
            # has_pending 为 false/none/cancelled → 继续原有取药多轮推荐流程

        return result

    def _continue_turn(self, user_text: str) -> dict:
        """后续轮：先检测退出意图，再做槽位填充/聊天"""

        # 硬编码检测退出词（带任务上下文，不在聊天模式才检测）
        if self.intent != INTENT_CHAT and _is_quit_word(user_text):
            return {
                "quit": True,
                "confidence": 1.0,
                "reply": "好的，已结束当前任务。",
                "complete": True,
                "slots": {},
            }

        # 聊天模式：自由对话，永不自动完成
        if self.intent == INTENT_CHAT:
            return self._chat_turn(user_text)

        # 计算已填充和缺失的槽位
        filled_slots = {k: v for k, v in self.slots.items() if v}
        slot_def = INTENT_SLOTS.get(self.intent, {})
        missing_slots = [k for k, required in slot_def.items() if required and not self.slots.get(k)]

        # 如果已经全部填满，不需要再问
        if not missing_slots:
            return {
                "intent": self.intent,
                "confidence": 1.0,
                "reply": f"好的，{self.intent}所需的全部信息已齐全，马上为您处理。",
                "complete": True,
                "slots": {},
            }

        # 录入服药信息模式：用专用的药品校验+参数提取 prompt
        if self.intent == INTENT_RECORD_MEDICINE:
            return self._record_medicine_turn(user_text)

        # 取药模式：用专用的推荐+确认 prompt
        if self.intent == INTENT_TAKE_MEDICINE:
            return self._dispense_turn(user_text)

        # 构建后续轮 prompt
        prompt = CONTINUE_TURN_PROMPT.format(
            intent=self.intent,
            filled_slots=json.dumps(filled_slots, ensure_ascii=False) if filled_slots else "暂无",
            missing_slots="、".join(missing_slots),
            user_text=user_text,
        )

        response = Generation.call(
            model='qwen-turbo',
            messages=[
                {'role': 'system', 'content': prompt},
                {'role': 'user', 'content': user_text}
            ],
            result_format='message'
        )

        if response.status_code == 200:
            raw = response.output.choices[0].message.content
            try:
                result = json.loads(raw)
                result["intent"] = self.intent
                result["confidence"] = 0.9
            except json.JSONDecodeError:
                result = {
                    "intent": self.intent,
                    "confidence": 0.0,
                    "reply": "抱歉，我暂时无法理解您的意思，请换个说法试试。",
                    "complete": False,
                    "slots": {},
                }
        else:
            result = {
                "intent": self.intent,
                "confidence": 0.0,
                "reply": f"服务异常: {response.message}",
                "complete": False,
                "slots": {},
            }

        return result

    def _chat_turn(self, user_text: str) -> dict:
        """聊天模式：先检测退出词，再检测是否切换意图，否则自由对话"""

        # 硬编码检测退出
        if _is_quit_word(user_text):
            return {
                "quit": True,
                "confidence": 1.0,
                "reply": "好的，再见。",
                "complete": True,
                "slots": {},
            }

        # 检查是否切换到业务意图
        intent_check = recognize_intent(user_text)
        new_intent = intent_check.get("intent", INTENT_CHAT)
        confidence = intent_check.get("confidence", 0)

        # 非聊天、置信度高的意图 → 切换
        if new_intent != INTENT_CHAT and confidence >= 0.8:
            self.intent = new_intent
            self.slots = {}
            result = intent_check
            result["intent"] = new_intent
            # 写导航任务
            nav_type = INTENT_TO_NAVIGATE.get(self.intent)
            if nav_type:
                nav_task = {"task_type": nav_type, "task_params": {}, "status": "pending"}
                with open(TASK_FILE, "w", encoding="utf-8") as f:
                    json.dump(nav_task, f, ensure_ascii=False)
                print(f"[TASK] 导航任务已写入: {nav_type}", flush=True)
            print(f"[状态] 聊天中切换意图 → {self.intent}", flush=True)
            return result

        # 否则继续聊天
        response = Generation.call(
            model='qwen-turbo',
            messages=[
                {'role': 'system', 'content': CHAT_PROMPT},
                {'role': 'user', 'content': user_text}
            ],
            result_format='message'
        )
        if response.status_code == 200:
            reply = response.output.choices[0].message.content.strip()
        else:
            reply = "嗯嗯，有道理。"

        return {
            "intent": INTENT_CHAT,
            "confidence": 0.9,
            "reply": reply,
            "complete": False,  # 聊天永不自动完成
            "slots": {},
        }

    def _all_required_filled(self, slots: dict) -> bool:
        """检查所有必填槽位是否已填充"""
        slot_def = INTENT_SLOTS.get(self.intent, {})
        for key, required in slot_def.items():
            if required and not slots.get(key):
                return False
        return True

    def _print_slot_status(self):
        """打印当前意图所有参数的填充情况"""
        if self.intent is None:
            return  # 无意图时不打印
        slot_def = INTENT_SLOTS.get(self.intent, {})
        if not slot_def:
            print(f"[槽位状态] 意图「{self.intent}」无必填槽位", flush=True)
            return

        filled_list = []
        missing_list = []
        for key, required in slot_def.items():
            val = self.slots.get(key)
            if required:
                if val:
                    filled_list.append(f"{key}={val}")
                else:
                    missing_list.append(key)

        print(f"[槽位状态] 意图「{self.intent}」", flush=True)
        print(f"  已填充: {', '.join(filled_list) if filled_list else '（无）'}", flush=True)
        print(f"  缺失:   {', '.join(missing_list) if missing_list else '（无）'}", flush=True)

    def _poll_dispense_back_params(self, timeout: float = 30.0, interval: float = 0.5) -> dict:
        """写入空参数的 MEDICINE_DISPENSE 任务，轮询等待 GUI 回传 back_params"""
        task = {
            "task_type": "MEDICINE_DISPENSE",
            "task_params": {},
            "status": "pending",
        }
        with open(TASK_FILE, "w", encoding="utf-8") as f:
            json.dump(task, f, ensure_ascii=False)
        print(f"[TASK] MEDICINE_DISPENSE（空参数）已写入，等待 GUI 回传...", flush=True)

        elapsed = 0.0
        while elapsed < timeout:
            time.sleep(interval)
            elapsed += interval
            try:
                with open(TASK_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                back_params = data.get("back_params")
                if back_params is not None:
                    print(f"[TASK] 收到 back_params: {back_params}", flush=True)
                    return back_params
            except (json.JSONDecodeError, FileNotFoundError):
                pass

        print("[TASK] 轮询 back_params 超时", flush=True)
        return None

    def _dispense_turn(self, user_text: str) -> dict:
        """取药模式：根据对话历史上下文推荐药仓并确认"""
        prompt = DISPENSE_TURN_PROMPT.format(
            med_list=_load_medicine_list(),
        )
        # 构建完整对话上下文：系统指令 + 历史对话 + 当前用户输入
        messages = [{'role': 'system', 'content': prompt}]
        for msg in self.messages:
            messages.append(msg)
        messages.append({'role': 'user', 'content': user_text})

        response = Generation.call(
            model='qwen-turbo',
            messages=messages,
            result_format='message'
        )

        if response.status_code == 200:
            raw = response.output.choices[0].message.content
            try:
                result = json.loads(raw)
                result["intent"] = INTENT_TAKE_MEDICINE
                result["confidence"] = 0.9
            except json.JSONDecodeError:
                result = {
                    "intent": INTENT_TAKE_MEDICINE,
                    "confidence": 0.0,
                    "reply": "抱歉，我没听清，请再说一次您的需求。",
                    "complete": False,
                    "slots": {},
                }
        else:
            result = {
                "intent": INTENT_TAKE_MEDICINE,
                "confidence": 0.0,
                "reply": "服务异常，请稍后再试。",
                "complete": False,
                "slots": {},
            }

        return result

    def _record_medicine_turn(self, user_text: str) -> dict:
        """录入服药信息模式：基于对话历史上下文校验药品名并提取剂量和时间"""
        slot_def = INTENT_SLOTS.get(self.intent, {})
        filled_slots = {k: v for k, v in self.slots.items() if v}
        missing_slots = [k for k, required in slot_def.items() if required and not self.slots.get(k)]

        prompt = RECORD_MEDICINE_TURN_PROMPT.format(
            med_detail=_load_medicine_info_detail(),
            filled_slots=json.dumps(filled_slots, ensure_ascii=False) if filled_slots else "暂无",
            missing_slots="、".join(missing_slots),
        )
        # 构建完整对话上下文：系统指令 + 历史对话 + 当前用户输入
        messages = [{'role': 'system', 'content': prompt}]
        for msg in self.messages:
            messages.append(msg)
        messages.append({'role': 'user', 'content': user_text})

        response = Generation.call(
            model='qwen-turbo',
            messages=messages,
            result_format='message'
        )

        if response.status_code == 200:
            raw = response.output.choices[0].message.content
            try:
                result = json.loads(raw)
                result["intent"] = self.intent
                result["confidence"] = 0.9
            except json.JSONDecodeError:
                result = {
                    "intent": self.intent,
                    "confidence": 0.0,
                    "reply": "抱歉，我暂时无法理解您的意思，请换个说法试试。",
                    "complete": False,
                    "slots": {},
                }
        else:
            result = {
                "intent": self.intent,
                "confidence": 0.0,
                "reply": f"服务异常: {response.message}",
                "complete": False,
                "slots": {},
            }

        return result


# ==================== 意图分发处理（预留接口） ====================

def handle_user_register(slots: dict) -> dict:
    return {"status": "ok", "message": f"用户注册: {json.dumps(slots, ensure_ascii=False)}"}


def handle_user_delete(slots: dict) -> dict:
    return {"status": "ok", "message": f"用户删除: {json.dumps(slots, ensure_ascii=False)}"}


def handle_store_medicine(slots: dict) -> dict:
    return {"status": "ok", "message": f"存储药品: {json.dumps(slots, ensure_ascii=False)}"}


def handle_record_medicine(slots: dict) -> dict:
    return {"status": "ok", "message": f"服药信息录入: {json.dumps(slots, ensure_ascii=False)}"}


def handle_take_medicine(slots: dict) -> dict:
    return {"status": "ok", "message": f"取药: {json.dumps(slots, ensure_ascii=False)}"}


def handle_chat(slots: dict) -> dict:
    return {"status": "ok", "message": "聊天结束"}


INTENT_HANDLERS = {
    INTENT_USER_REGISTER: handle_user_register,
    INTENT_USER_DELETE: handle_user_delete,
    INTENT_STORE_MEDICINE: handle_store_medicine,
    INTENT_RECORD_MEDICINE: handle_record_medicine,
    INTENT_TAKE_MEDICINE: handle_take_medicine,
    INTENT_CHAT: handle_chat,
}

# 首轮意图 → 导航跳转（检测到意图后先让 GUI 切换页面，再继续对话）
INTENT_TO_NAVIGATE = {
    INTENT_STORE_MEDICINE: "NAVIGATE_TO_MEDICINE",
    INTENT_RECORD_MEDICINE: "NAVIGATE_TO_USER_INFO",
    INTENT_TAKE_MEDICINE: "NAVIGATE_TO_MEDICINE",
    INTENT_USER_REGISTER: "NAVIGATE_TO_REGISTER",
    INTENT_USER_DELETE: "NAVIGATE_TO_USER_INFO",
}


# ==================== 任务写入（→ share_task.json） ====================

TASK_FILE = "/yaohe/share_task.json"

# 意图 → 协议 task_type 映射
INTENT_TO_TASK_TYPE = {
    INTENT_USER_REGISTER: "USER_REGISTER",
    INTENT_USER_DELETE: "USER_DELETE",
    INTENT_STORE_MEDICINE: "MEDICINE_INFO_QUERY",
    INTENT_RECORD_MEDICINE: "MEDICINE_PLAN_SAVE",
    INTENT_TAKE_MEDICINE: "MEDICINE_DISPENSE",
    # 聊天无对应任务
}


def slots_to_task_params(intent: str, slots: dict) -> dict:
    """将对话槽位转为协议要求的 task_params 格式"""
    if intent == INTENT_USER_REGISTER:
        return {}

    elif intent == INTENT_USER_DELETE:
        return {}

    elif intent == INTENT_STORE_MEDICINE:
        return {}

    elif intent == INTENT_RECORD_MEDICINE:
        raw_time = slots.get("time", "")
        if isinstance(raw_time, list):
            times = raw_time
        elif raw_time:
            times = [raw_time]
        else:
            times = []
        return {
            "medicine": slots.get("medicine_name", ""),
            "times": times,
            "quantity": slots.get("dosage", ""),
        }

    elif intent == INTENT_TAKE_MEDICINE:
        bin_num = slots.get("bin_number", "")
        return {"bin_number": _parse_bin_number(bin_num)}

    return {}


# ==================== 中文数字 → 阿拉伯数字 ====================

_CHINESE_NUM_MAP = {
    "零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
    "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
}

def _parse_bin_number(raw: str) -> int:
    """将 bin_number 字符串转为 int，支持中文数字兜底"""
    if not raw:
        return 0
    # 直接数字
    try:
        return int(raw)
    except ValueError:
        pass
    # 中文数字："六"、"六号"、"6号"、"第六号药仓" 等
    for ch, num in _CHINESE_NUM_MAP.items():
        if ch in raw:
            return num
    print(f"[WARN] 无法解析药仓编号: {raw}", flush=True)
    return 0


def write_share_task(intent: str, slots: dict) -> dict:
    """
    将对话结果写入 share_task.json，供 GUI 端读取执行。
    返回写入的任务字典。
    """
    task_type = INTENT_TO_TASK_TYPE.get(intent)
    if not task_type:
        return None

    task_params = slots_to_task_params(intent, slots)
    task = {
        "task_type": task_type,
        "task_params": task_params,
        "status": "pending",
    }

    with open(TASK_FILE, "w", encoding="utf-8") as f:
        json.dump(task, f, ensure_ascii=False)

    print(f"[TASK] 已写入 {TASK_FILE}: {json.dumps(task, ensure_ascii=False)}", flush=True)
    return task


# ==================== 主入口（兼容旧版交互测试） ====================

def process(user_text: str) -> dict:
    """旧版单轮接口，保留兼容"""
    parsed = recognize_intent(user_text)
    intent = parsed.get("intent", INTENT_CHAT)
    slots = parsed.get("slots", {})
    handler = INTENT_HANDLERS.get(intent, handle_chat)
    dispatch_result = handler(slots)
    return {
        "user_input": user_text,
        "intent": intent,
        "confidence": parsed.get("confidence", 0),
        "reply": parsed.get("reply", ""),
        "slots": slots,
        "result": dispatch_result
    }


if __name__ == "__main__":
    print("=" * 50)
    print("智能药盒 - 多轮对话测试 (输入 'q' 退出, 'r' 开始新对话)")
    print("=" * 50)

    dm = DialogueManager()

    while True:
        try:
            user_input = input("\n请输入: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见!")
            break

        if not user_input:
            continue
        if user_input.lower() == 'q':
            print("再见!")
            break
        if user_input.lower() == 'r':
            dm.reset()
            print("[新对话已开始]")
            continue

        result = dm.process(user_input)

        print(f"\n  意图: {result['intent']}")
        print(f"  置信度: {result['confidence']}")
        print(f"  回复: {result['reply']}")
        print(f"  本轮槽位: {json.dumps(result.get('slots', {}), ensure_ascii=False)}")
        print(f"  累积槽位: {json.dumps(result.get('all_slots', {}), ensure_ascii=False)}")
        print(f"  完成: {result['complete']}  (第{result['turn']}轮)")

        if result['complete'] and result['intent'] != INTENT_CHAT:
            print("\n>>> 所有参数齐全，即将执行意图，之后开始新对话")
            handler = INTENT_HANDLERS.get(result['intent'], handle_chat)
            print(f">>> 执行结果: {handler(result['all_slots'])}")
            dm.reset()
