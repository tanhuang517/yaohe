from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QLabel, QPushButton, QHBoxLayout,
                             QDesktopWidget, QFrame, QScrollArea, QScroller)
from PyQt5.QtCore import Qt
import json
import os
import sys
from datetime import datetime, timedelta
sys.path.append('/yaohe')
from Servo.servo_controller import ServoController


class MedicineDispenseProgressPage(QWidget):
    """服药进度页面 — 逐一发放药品"""

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.user_id = None
        self.med_list = []           # [{name, quantity, scheduled_time, bin_id}]
        self.current_index = 0       # 当前正在发放的药品索引
        self.servo = None
        self.setStyleSheet("""
            MedicineDispenseProgressPage {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #e0f7fa, stop:1 #b2ebf2);
            }
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollArea QWidget,
            QScrollArea > QWidget,
            QScrollArea > QWidget > QWidget {
                background: transparent;
            }
            QScrollArea QAbstractScrollArea,
            QScrollArea QFrame {
                background: transparent;
                border: none;
            }
            QScrollArea QScrollBar:horizontal {
                background: transparent;
                height: 0px;
            }
        """)
        self.setup_ui()

    def setup_ui(self):
        screen_width = QDesktopWidget().screenGeometry().width()
        screen_height = QDesktopWidget().screenGeometry().height()
        self._sw = screen_width
        self._sh = screen_height

        self.setGeometry(0, 0, screen_width, screen_height)
        self.showFullScreen()

        margin_x = int(screen_width * 0.08)
        margin_y_top = int(screen_height * 0.05)
        margin_y_bottom = int(screen_height * 0.08)

        # 主布局：标题 → 滚动列表 → 提示区 → 按钮
        final_layout = QVBoxLayout()
        final_layout.setContentsMargins(margin_x, margin_y_top, margin_x, margin_y_bottom)
        final_layout.setSpacing(int(screen_height * 0.02))

        # 标题行
        self.title_label = QLabel("常规服药")
        self.title_label.setAlignment(Qt.AlignCenter)
        title_font = int(min(screen_width, screen_height) * 0.06)
        self.title_label.setStyleSheet(f"""
            font-size: {title_font}px;
            font-weight: bold;
            color: #00796b;
            padding: 10px;
        """)
        final_layout.addWidget(self.title_label)

        # 药品列表（滚动区域）—— 固定高度约显示 3 个药品，单指触控滑动
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFixedHeight(int(screen_height * 0.36))
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background: transparent;
            }
        """)
        # 启用触控滑动（像手机一样单指滑动）
        QScroller.grabGesture(self.scroll.viewport(), QScroller.LeftMouseButtonGesture)
        self.scroll.viewport().setStyleSheet("background: transparent;")
        self.list_container = QWidget()
        self.list_container.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setSpacing(int(screen_height * 0.015))
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setAlignment(Qt.AlignTop)
        self.scroll.setWidget(self.list_container)
        final_layout.addWidget(self.scroll)

        # 当前药品提示区
        hint_font = int(min(screen_width, screen_height) * 0.04)
        self.current_med_label = QLabel("")
        self.current_med_label.setAlignment(Qt.AlignCenter)
        self.current_med_label.setStyleSheet(f"""
            font-size: {hint_font}px;
            font-weight: bold;
            color: #00796b;
            padding: 10px;
        """)
        final_layout.addWidget(self.current_med_label)

        self.bin_hint_label = QLabel("")
        self.bin_hint_label.setAlignment(Qt.AlignCenter)
        bin_hint_font = int(min(screen_width, screen_height) * 0.035)
        self.bin_hint_label.setStyleSheet(f"""
            font-size: {bin_hint_font}px;
            color: #555;
        """)
        final_layout.addWidget(self.bin_hint_label)

        # 按钮区
        btn_font = int(min(screen_width, screen_height) * 0.04)
        btn_pad_x = int(screen_width * 0.1)
        btn_pad_y = int(screen_height * 0.03)
        green_btn = f"""
            QPushButton {{
                background-color: #00796b; color: white;
                font-size: {btn_font}px; font-weight: bold;
                padding: {btn_pad_y}px {btn_pad_x}px;
                border-radius: 12px; border: none; min-width: 200px;
            }}
            QPushButton:hover {{ background-color: #004d40; }}
        """
        gray_btn = f"""
            QPushButton {{
                background-color: #9e9e9e; color: white;
                font-size: {btn_font}px; font-weight: bold;
                padding: {btn_pad_y}px {btn_pad_x}px;
                border-radius: 12px; border: none; min-width: 200px;
            }}
            QPushButton:hover {{ background-color: #757575; }}
        """

        self.confirm_btn = QPushButton("已取出，下一项")
        self.confirm_btn.setStyleSheet(green_btn)
        self.confirm_btn.setCursor(Qt.PointingHandCursor)
        self.confirm_btn.clicked.connect(self._on_confirm)

        self.cancel_btn = QPushButton("取  消")
        self.cancel_btn.setStyleSheet(gray_btn)
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.clicked.connect(self._on_cancel)

        # 按钮水平布局
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(int(screen_height * 0.05))
        btn_layout.addStretch()
        btn_layout.addWidget(self.confirm_btn)
        btn_layout.addWidget(self.cancel_btn)
        btn_layout.addStretch()
        
        final_layout.addLayout(btn_layout)
        self.setLayout(final_layout)

    # ======================== 入口：设置用户 & 开始 ========================

    def start_dispense(self, user_id: str):
        """开始服药流程"""
        self.user_id = user_id
        self.current_index = 0

        self.title_label.setText(f"常规服药 - {user_id}")

        # 匹配当前时间的药品
        self.med_list = self._match_medicines(user_id)
        
        # 初始化舵机（无论是否有药品，都尝试初始化）
        try:
            self.servo = ServoController()
            self.servo.start()
        except Exception:
            pass
        
        # 绘制药品列表
        self._build_med_list()
        
        # 如果没有匹配的药品，直接显示完成页面（显示"暂无服药计划"）
        if not self.med_list:
            self._on_all_done(no_plan=True)
            return

        # 开始第一个药品
        self._dispense_current()

    # ======================== 药品匹配 ========================

    def _match_medicines(self, user_id: str) -> list:
        """匹配当前时间（±30min）的服药方案，返回 [{name, quantity, scheduled_time, bin_id}]"""
        plan_path = "/yaohe/medicine_plan.json"
        info_path = "/yaohe/medicine_info.json"

        if not os.path.exists(plan_path) or not os.path.exists(info_path):
            return []

        with open(plan_path, 'r', encoding='utf-8') as f:
            plan_data = json.load(f)
        with open(info_path, 'r', encoding='utf-8') as f:
            info_data = json.load(f)

        # 查找用户服药方案
        user_meds = []
        for u in plan_data.get('users', []):
            if u['user_id'] == user_id:
                user_meds = u.get('medicines', [])
                break

        if not user_meds:
            return []

        # 构建 药名 → bin_id 映射
        name_to_bin = {}
        for b in info_data.get('bins', []):
            med = b.get('medicine')
            if med:
                name_to_bin[med['name']] = b['bin_id']

        now = datetime.now().time()

        result = []
        for med in user_meds:
            for t_str in med.get('time', []):
                try:
                    h, m = map(int, t_str.split(':'))
                    scheduled = datetime.now().replace(hour=h, minute=m, second=0, microsecond=0)
                except Exception:
                    continue

                lower = (scheduled - timedelta(minutes=30)).time()
                upper = (scheduled + timedelta(minutes=30)).time()

                # 跨天边界简化处理（不考虑严格跨天）
                if lower <= now <= upper or (lower > upper and (now >= lower or now <= upper)):
                    bin_id = name_to_bin.get(med['name'])
                    if bin_id:
                        result.append({
                            'name': med['name'],
                            'quantity': med.get('quantity', 1),
                            'scheduled_time': t_str,
                            'bin_id': bin_id,
                        })
                    break   # 一个药品匹配一次即可

        return result

    # ======================== UI 构建 ========================

    def _build_med_list(self):
        """绘制药品列表（初始全部 ⏳）"""
        while self.list_layout.count() > 0:
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        item_height = int(min(self._sw, self._sh) * 0.10)
        for i, med in enumerate(self.med_list):
            label = QLabel(f"⏳  {med['name']}（{med['quantity']}片/次）  {med['scheduled_time']}")
            label.setObjectName(f"med_item_{i}")
            label.setFixedHeight(item_height)
            label.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
            label_font = int(min(self._sw, self._sh) * 0.035)
            label.setStyleSheet(f"""
                font-size: {label_font}px;
                color: #999;
                padding: 0px 15px;
                background-color: rgba(255, 255, 255, 0.8);
                border-radius: 8px;
            """)
            self.list_layout.addWidget(label)

    def _refresh_list_status(self):
        """刷新列表状态：已完成的 ✅，当前的 ▶，待处理的 ⏳"""
        for i in range(len(self.med_list)):
            label = self.list_container.findChild(QLabel, f"med_item_{i}")
            if label is None:
                continue
            med = self.med_list[i]
            prefix = f"⏳  {med['name']}（{med['quantity']}片/次）  {med['scheduled_time']}"
            color = "#999"
            bg_color = "rgba(255, 255, 255, 0.8)"
            if i < self.current_index:
                prefix = f"✅  {med['name']}（{med['quantity']}片/次）  {med['scheduled_time']}"
                color = "#4caf50"
                bg_color = "rgba(76, 175, 80, 0.2)"
            elif i == self.current_index:
                prefix = f"▶  {med['name']}（{med['quantity']}片/次）  {med['scheduled_time']}"
                color = "#00796b"
                bg_color = "rgba(0, 121, 107, 0.3)"
            label.setText(prefix)
            label_font = int(min(self._sw, self._sh) * 0.035)
            label.setStyleSheet(f"""
                font-size: {label_font}px;
                color: {color};
                padding: 0px 15px;
                background-color: {bg_color};
                border-radius: 8px;
            """)

    # ======================== 发放逻辑 ========================

    def _dispense_current(self):
        """发放当前药品：旋转舵机 + 提示用户"""
        if self.current_index >= len(self.med_list):
            self._on_all_done()
            return

        med = self.med_list[self.current_index]
        self._refresh_list_status()

        # 驱动舵机
        try:
            if self.servo:
                self.servo.rotate_to_bin(med['bin_id'])
        except Exception:
            self.go_back()
            return

        # 显示提示
        self.current_med_label.setText(f"请取出：{med['name']}")
        self.bin_hint_label.setText(f"药仓号：{med['bin_id']}    数量：{med['quantity']} 片/次")
        self.confirm_btn.setVisible(True)
        self.cancel_btn.setText("取  消")

    def _on_confirm(self):
        """用户确认取出，进入下一个药品"""
        self.current_index += 1
        if self.current_index >= len(self.med_list):
            self._on_all_done()
        else:
            self._dispense_current()

    def _on_cancel(self):
        """取消服药（不清理 pending，超时后由定时器处理）"""
        self._cleanup()
        self.go_back()

    def _on_all_done(self, no_plan=False):
        """全部发放完成"""
        self._refresh_list_status()
        self.current_med_label.setText("")
        if no_plan:
            self.bin_hint_label.setText("暂无服药计划")
        else:
            self.bin_hint_label.setText("本次服药已全部完成")
            self._clear_pending()
        self.confirm_btn.setVisible(False)
        self.cancel_btn.setText("返  回")
        try:
            self.cancel_btn.clicked.disconnect()
        except Exception:
            pass
        self.cancel_btn.clicked.connect(self.go_back)

        if self.servo:
            try:
                self.servo.stop()
            except Exception:
                pass

    def _clear_pending(self):
        """服药完成：清除用户的 pending 标记，记录已完成时段"""
        plan_path = "/yaohe/medicine_plan.json"
        if not os.path.exists(plan_path):
            return
        with open(plan_path, 'r', encoding='utf-8') as f:
            plan = json.load(f)
        for u in plan.get('users', []):
            if u.get('user_id') == self.user_id:
                u['pending'] = False
                # 记录今天已完成的时段（key: medicine_name|scheduled_time）
                today_str = datetime.now().strftime("%Y-%m-%d")
                if u.get('done_date') != today_str:
                    u['done_date'] = today_str
                    u['done_today'] = []
                for med in self.med_list:
                    key = f"{med['name']}|{med['scheduled_time']}"
                    if key not in u['done_today']:
                        u['done_today'].append(key)
                break
        with open(plan_path, 'w', encoding='utf-8') as f:
            json.dump(plan, f, ensure_ascii=False, indent=4)

    # ======================== 清理 & 返回 ========================

    def _cleanup(self):
        """停止舵机"""
        if self.servo:
            try:
                self.servo.stop()
            except Exception:
                pass
            self.servo = None

    def go_back(self):
        self._cleanup()
        self.main_window.switch_to_dispense_menu()

    def showEvent(self, event):
        super().showEvent(event)
