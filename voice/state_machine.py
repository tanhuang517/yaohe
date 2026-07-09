#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
语音对话状态机
负责串联 ASR监听 → 意图识别 → TTS 的完整多轮对话流程。

模块间通信方式：
  ┌─────────────────────────────────────────────────────────┐
  │  wakeup_listener.py (ROS2, 常驻)                        │
  │    │  检测到唤醒词                                       │
  │    │  ① subprocess.Popen 启动 state_machine.py           │
  │    ▼                                                    │
  │  state_machine.py (本文件, 非ROS)                        │
  │    │                                                    │
  │    ├─► LISTENING:  ② subprocess 启动 asr_listener (ROS2) │
  │    │               ③ 等待其退出, 从 asr_result.txt 读文字│
  │    │                                                    │
  │    ├─► THINKING:   ④ import smart_dialogue.py            │
  │    │                 DialogueManager.process(文字)        │
  │    │                 得到 intent/reply/complete/slots     │
  │    │                                                    │
  │    ├─► SPEAKING:   ⑤ import tts.py 的 synthesize()       │
  │    │               ⑥ subprocess aplay 播放 output.wav    │
  │    │                                                    │
  │    ├─► 循环 LISTENING→THINKING→SPEAKING                  │
  │    │     直到 complete == True                           │
  │    │                                                    │
  │    └─► EXECUTING:  ⑦ 调用 smart_dialogue.py 的 handler   │
  │                     执行实际业务 → 退出                  │
  └─────────────────────────────────────────────────────────┘

用法：
  直接由 wakeup_listener.py 启动:
    subprocess.Popen([sys.executable, "/yaohe/voice/state_machine.py"])
"""

import os
import sys
import time
import subprocess
import traceback

# 路径常量
ASR_LISTENER = "/yaohe/voice/asr_listener.py"
ASR_RESULT_FILE = "/yaohe/voice/asr_result.txt"
OUTPUT_WAV = "/yaohe/voice/output.wav"
BYE_WAV = "/yaohe/voice/bye.wav"
AUDIO_DEVICE = "plughw:1,0"

# 超时配置（秒）
ASR_LISTEN_TIMEOUT = 15    # 等待 asr_listener 的最长时间
CHAT_SILENCE_TIMEOUT = 5   # 聊天模式无声音退出时间
MAX_RETRY_LISTEN = 2       # 听不清时的最大重试次数


# ==================== 状态枚举 ====================

class State:
    LISTENING = "LISTENING"     # 启动 ASR 监听，等待语音识别结果
    THINKING = "THINKING"       # 大模型分析意图 / 槽位填充
    SPEAKING = "SPEAKING"       # TTS 播报回复
    EXECUTING = "EXECUTING"     # 执行最终业务
    QUIT = "QUIT"               # 退出


# ==================== 子模块封装 ====================

def do_listen(timeout: float = None) -> str:
    """
    启动 asr_listener 子进程，等待其获取一句话的 ASR 结果。
    返回识别文字，返回 "" 表示超时或失败。
    """
    if timeout is None:
        timeout = ASR_LISTEN_TIMEOUT
    # 清理旧的结果文件，避免读到上一轮的内容
    if os.path.exists(ASR_RESULT_FILE):
        os.remove(ASR_RESULT_FILE)

    print("[STATE] 启动 ASR 监听...", flush=True)
    proc = subprocess.Popen(
        [sys.executable, ASR_LISTENER],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        print("[STATE] ASR 监听超时，强制终止", flush=True)
        proc.kill()
        proc.wait()
        return ""

    # 等待文件落盘
    time.sleep(0.3)

    # 读取结果
    if os.path.exists(ASR_RESULT_FILE):
        with open(ASR_RESULT_FILE, "r", encoding="utf-8") as f:
            text = f.read().strip()
        if text:
            print(f"[STATE] ASR 结果: {text}", flush=True)
            return text
        else:
            print("[STATE] ASR 结果为空", flush=True)
            return ""
    else:
        print("[STATE] 未找到 ASR 结果文件", flush=True)
        return ""


def do_think(dialogue_manager, user_text: str) -> dict:
    """
    调用大模型进行意图分析 / 槽位填充。
    返回 DialogueManager.process() 的结果字典。
    """
    result = dialogue_manager.process(user_text)
    print(f"[STATE] 意图: {result.get('intent', '(退出)')}, "
          f"complete={result['complete']}, "
          f"第{result['turn']}轮", flush=True)
    return result


def do_tts(text: str) -> bool:
    """
    合成语音并用 USB 声卡播放。返回是否成功。
    """
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from tts import synthesize as tts_synthesize

    try:
        wav_path = tts_synthesize(text, OUTPUT_WAV)
        print(f"[STATE] TTS 合成完成: {wav_path}", flush=True)
    except Exception as e:
        print(f"[STATE] TTS 合成失败: {e}", flush=True)
        return False

    # 用 USB 声卡 (card 2) 播放
    try:
        subprocess.run(
            ["aplay", "-D", AUDIO_DEVICE, "-q", wav_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print("[STATE] 播放完毕", flush=True)
        return True
    except FileNotFoundError:
        print("[STATE] 未找到 aplay，请手动播放", flush=True)
        return False
    except Exception as e:
        print(f"[STATE] 播放异常: {e}", flush=True)
        return False


def do_execute(intent: str, slots: dict):
    """执行意图对应的业务操作"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import smart_dialogue

    handler = smart_dialogue.INTENT_HANDLERS.get(intent)
    if handler:
        result = handler(slots)
        print(f"[STATE] 执行完成: {result}", flush=True)
        return result
    else:
        print(f"[STATE] 未知意图: {intent}", flush=True)
        return None


# ==================== 状态机主循环 ====================

class DialogueStateMachine:
    """语音对话状态机，管理一次完整的多轮对话"""

    def __init__(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from smart_dialogue import DialogueManager

        self.dm = DialogueManager()
        self.state = State.LISTENING
        self.consecutive_errors = 0         # 连续听不清次数

    def run(self):
        """运行状态机直到退出"""
        print("\n[STATE] ====== 对话状态机启动 ======", flush=True)

        while self.state not in (State.QUIT,):
            try:
                if self.state == State.LISTENING:
                    self._handle_listening()
                elif self.state == State.THINKING:
                    self._handle_thinking()
                elif self.state == State.SPEAKING:
                    self._handle_speaking()
                elif self.state == State.EXECUTING:
                    self._handle_executing()
            except KeyboardInterrupt:
                print("\n[STATE] 用户中断", flush=True)
                break
            except Exception as e:
                print(f"[STATE] 未预期的异常: {e}", flush=True)
                traceback.print_exc()
                break

        # 播放结束音效
        self._play_bye()

        print("[STATE] ====== 对话状态机退出 ======\n", flush=True)

    # ---------- 各状态处理 ----------

    def _play_bye(self):
        """播放结束音效"""
        try:
            subprocess.run(
                ["aplay", "-D", AUDIO_DEVICE, "-q", BYE_WAV],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
            )
        except Exception:
            pass

    def _handle_listening(self):
        """LISTENING 状态：启动 asr_listener 获取一句话的识别结果"""
        # 聊天模式用更短的超时
        is_chat = getattr(self.dm, "intent", None) == "聊天"
        listen_timeout = CHAT_SILENCE_TIMEOUT if is_chat else None
        user_text = do_listen(listen_timeout)

        if not user_text:
            if is_chat:
                # 聊天模式：超时无声音 → 友好退出
                do_tts("有需要再叫我哦，再见")
                self.state = State.QUIT
                return

            # 没识别到有效文字
            self.consecutive_errors += 1
            if self.consecutive_errors >= MAX_RETRY_LISTEN:
                do_tts("还是没听清，请稍后再试")
                self.state = State.QUIT
            else:
                do_tts("没听清，请再说一遍")
                self.state = State.LISTENING
            return

        # 成功识别，重置错误计数
        self.consecutive_errors = 0

        # 暂存识别文本，交给 THINKING（大模型判断意图）
        self._current_user_text = user_text
        self.state = State.THINKING

    def _handle_thinking(self):
        """THINKING 状态：大模型分析"""
        result = do_think(self.dm, self._current_user_text)

        # 保存大模型的回复文本
        self._current_reply = result.get("reply", "")
        self._current_result = result

        if result.get("quit"):
            # 用户说了退出关键词，直接退出
            print(f"[STATE] 检测到退出关键词", flush=True)
            self.state = State.QUIT
        elif result.get("complete", False):
            self.state = State.EXECUTING
        else:
            self.state = State.SPEAKING

    def _handle_speaking(self):
        """SPEAKING 状态：TTS 播报"""
        do_tts(self._current_reply)
        # 播报完回到 LISTENING，等用户下一句
        self.state = State.LISTENING

    def _handle_executing(self):
        """EXECUTING 状态：执行业务 + 写任务文件 + 播报结果 + 退出"""
        intent = self._current_result.get("intent", "")
        slots = self._current_result.get("all_slots", {})

        # 先播报确认语（大模型已生成）
        if self._current_reply:
            do_tts(self._current_reply)

        # 如果取药已在首轮由 GUI 完成（has_pending=true），跳过写任务
        if self._current_result.get("already_executed"):
            print("[STATE] 取药已在 GUI 端完成，跳过写任务", flush=True)
            self.state = State.QUIT
            return

        # 写任务文件供 GUI 端读取
        if intent and intent != "聊天":
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from smart_dialogue import write_share_task
            write_share_task(intent, slots)
            do_execute(intent, slots)

        self.state = State.QUIT


# ==================== 入口 ====================

def main():
    machine = DialogueStateMachine()
    machine.run()


if __name__ == "__main__":
    main()
