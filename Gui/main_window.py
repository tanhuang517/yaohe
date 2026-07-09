from PyQt5.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QLabel, QPushButton, QMessageBox, QStackedWidget, QDesktopWidget
from PyQt5.QtCore import Qt, QTimer
import json
import os
from datetime import datetime, timedelta
from register_page import RegisterPage
from user_info_page import UserInfoWindow
from name_input_dialog import NameInputPage
from medicine_page import MedicinePage
from medicine_plan_page import MedicinePlanPage
from medicine_dispense_page import MedicineDispensePage
from medicine_dispense_progress_page import MedicineDispenseProgressPage
from task_dispatcher import TaskDispatcher


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("智能药盒")
        
        screen = QDesktopWidget().screenGeometry()
        screen_width = screen.width()
        screen_height = screen.height()
        self.setGeometry(0, 0, screen_width, screen_height)
        self.showFullScreen()
        
        self.setStyleSheet("""
            QMainWindow {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #e0f7fa, stop:1 #b2ebf2);
            }
        """)

        self.stacked_widget = QStackedWidget()
        self.setCentralWidget(self.stacked_widget)

        self.main_page = self.create_main_page()
        self.register_page = RegisterPage(self)
        self.name_input_page = NameInputPage()
        self.user_info_page = UserInfoWindow(self)
        self.medicine_page = MedicinePage(self)
        self.medicine_plan_page = MedicinePlanPage(self)
        self.medicine_dispense_page = MedicineDispensePage(self)
        self.medicine_dispense_progress_page = MedicineDispenseProgressPage(self)
        
        self.stacked_widget.addWidget(self.main_page)
        self.stacked_widget.addWidget(self.register_page)
        self.stacked_widget.addWidget(self.name_input_page)
        self.stacked_widget.addWidget(self.user_info_page)
        self.stacked_widget.addWidget(self.medicine_page)
        self.stacked_widget.addWidget(self.medicine_plan_page)
        self.stacked_widget.addWidget(self.medicine_dispense_page)
        self.stacked_widget.addWidget(self.medicine_dispense_progress_page)

        # 姓名输入页面信号
        self.name_input_page.confirmed.connect(self._on_name_confirmed)
        self.name_input_page.cancelled.connect(self._on_name_cancelled)

        self.task_dispatcher = TaskDispatcher(self)
        self.task_dispatcher.start()

        # 后台服药计划扫描定时器（每30秒）
        self._scheduler_timer = QTimer()
        self._scheduler_timer.timeout.connect(self._scheduler_tick)
        self._scheduler_timer.start(30000)

    def create_main_page(self):
        page = QWidget()
        main_layout = QVBoxLayout()
        page.setLayout(main_layout)
        
        screen_width = QDesktopWidget().screenGeometry().width()
        screen_height = QDesktopWidget().screenGeometry().height()
        
        margin_x = int(screen_width * 0.05)
        margin_y = int(screen_height * 0.05)
        main_layout.setContentsMargins(margin_x, margin_y, margin_x, margin_y)
        main_layout.setSpacing(int(screen_height * 0.03))

        title_label = QLabel("智能药盒系统")
        title_label.setAlignment(Qt.AlignCenter)
        
        title_font_size = int(min(screen_width, screen_height) * 0.08)
        title_label.setStyleSheet(f"""
            font-size: {title_font_size}px; 
            font-weight: bold;
            color: #00796b;
            padding: 10px;
        """)
        main_layout.addWidget(title_label)

        subtitle = QLabel("您的健康管家，定时提醒，科学用药")
        subtitle.setAlignment(Qt.AlignCenter)
        
        subtitle_font_size = int(min(screen_width, screen_height) * 0.035)
        subtitle.setStyleSheet(f"""
            font-size: {subtitle_font_size}px;
            color: #555;
            padding: 5px;
        """)
        main_layout.addWidget(subtitle)

        main_layout.addSpacing(int(screen_height * 0.05))

        button_font_size = int(min(screen_width, screen_height) * 0.04)
        button_padding_x = int(screen_width * 0.08)
        button_padding_y = int(screen_height * 0.025)
        
        button_style = f"""
            QPushButton {{
                background-color: #00796b;
                color: white;
                font-size: {button_font_size}px;
                font-weight: bold;
                padding: {button_padding_y}px {button_padding_x}px;
                border-radius: 12px;
                border: none;
            }}
            QPushButton:hover {{
                background-color: #004d40;
            }}
            QPushButton:pressed {{
                background-color: #00695c;
            }}
            QPushButton#exit_btn {{
                background-color: #d32f2f;
            }}
            QPushButton#exit_btn:hover {{
                background-color: #b71c1c;
            }}
        """

        self.register_btn = QPushButton("用户注册")
        self.register_btn.setStyleSheet(button_style)
        self.register_btn.setCursor(Qt.PointingHandCursor)
        self.register_btn.clicked.connect(self.switch_to_register)
        main_layout.addWidget(self.register_btn)

        self.medicine_btn = QPushButton("药品管理")
        self.medicine_btn.setStyleSheet(button_style)
        self.medicine_btn.setCursor(Qt.PointingHandCursor)
        self.medicine_btn.clicked.connect(self.open_medicine_management)
        main_layout.addWidget(self.medicine_btn)

        self.dispense_btn = QPushButton("服药")
        self.dispense_btn.setStyleSheet(button_style)
        self.dispense_btn.setCursor(Qt.PointingHandCursor)
        self.dispense_btn.clicked.connect(self.switch_to_dispense)
        main_layout.addWidget(self.dispense_btn)

        main_layout.addStretch()

        self.exit_btn = QPushButton("退出系统")
        self.exit_btn.setObjectName("exit_btn")
        self.exit_btn.setStyleSheet(button_style)
        self.exit_btn.setCursor(Qt.PointingHandCursor)
        self.exit_btn.clicked.connect(self.exit_application)
        main_layout.addWidget(self.exit_btn)

        footer_font_size = int(min(screen_width, screen_height) * 0.025)
        footer = QLabel("© 2026 智能药盒系统")
        footer.setAlignment(Qt.AlignCenter)
        footer.setStyleSheet(f"font-size: {footer_font_size}px; color: #888; padding: 10px;")
        main_layout.addWidget(footer)

        return page

    def switch_to_register(self):
        self.stacked_widget.setCurrentWidget(self.register_page)

    def switch_to_name_input(self):
        """切换到姓名输入页面"""
        self.name_input_page.reset_inputs()
        self.stacked_widget.setCurrentWidget(self.name_input_page)

    def _on_name_confirmed(self, name):
        """姓名输入确认 → 切换到注册页并启动摄像头"""
        self.switch_to_register()
        self.register_page.launch_face_capture(name)

    def _on_name_cancelled(self):
        """姓名输入取消 → 返回注册页"""
        self.switch_to_register()

    def switch_to_main(self):
        self.stacked_widget.setCurrentWidget(self.main_page)

    def switch_to_user_info(self):
        self.stacked_widget.setCurrentWidget(self.user_info_page)
    
    def open_medicine_plan(self, user_name):
        """打开服药方案页面（带用户参数）"""
        self.medicine_plan_page.set_user(user_name)
        self.switch_to_medicine_plan()
    
    def switch_to_medicine_plan(self):
        """切换到服药方案页面"""
        self.stacked_widget.setCurrentWidget(self.medicine_plan_page)

    def open_medicine_management(self):
        self.stacked_widget.setCurrentWidget(self.medicine_page)

    def switch_to_medicine(self):
        """切换回药品管理页面"""
        self.stacked_widget.setCurrentWidget(self.medicine_page)

    def switch_to_dispense(self):
        """切换到服药页面"""
        self.stacked_widget.setCurrentWidget(self.medicine_dispense_page)

    def switch_to_dispense_menu(self):
        """从进度页返回服药菜单页"""
        self.stacked_widget.setCurrentWidget(self.medicine_dispense_page)

    def switch_to_dispense_progress(self, user_id: str):
        """切换到服药进度页面"""
        self.medicine_dispense_progress_page.start_dispense(user_id)
        self.stacked_widget.setCurrentWidget(self.medicine_dispense_progress_page)

    def exit_application(self):
        reply = QMessageBox.question(self, '确认退出', '确定要退出智能药盒系统吗？',
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.close()

    def _scheduler_tick(self):
        """后台定时器：扫描服药计划，维护 pending 标记，记录未服药日志"""
        plan_path = "/yaohe/medicine_plan.json"
        miss_path = "/yaohe/miss.log"

        if not os.path.exists(plan_path):
            return

        with open(plan_path, 'r', encoding='utf-8') as f:
            plan = json.load(f)

        now = datetime.now()
        today_str = now.strftime("%Y-%m-%d")
        changed = False

        for user in plan.get('users', []):
            user_id = user.get('user_id', '')
            has_window = False
            past_slots = []  # [(medicine_name, scheduled_time), ...]

            # 今天的已完成列表（key: medicine_name|scheduled_time）
            done_today = set()
            if user.get('done_date') == today_str:
                done_today = set(user.get('done_today', []))

            for med in user.get('medicines', []):
                med_name = med.get('name', '')
                for t_str in med.get('time', []):
                    try:
                        h, m = map(int, t_str.split(':'))
                        scheduled = now.replace(hour=h, minute=m, second=0, microsecond=0)
                    except Exception:
                        continue

                    # 今天已完成 → 跳过
                    slot_key = f"{med_name}|{t_str}"
                    if slot_key in done_today:
                        continue

                    window_start = scheduled - timedelta(minutes=30)
                    window_end = scheduled + timedelta(minutes=30)

                    if window_start <= now <= window_end:
                        has_window = True
                    elif now > window_end:
                        past_slots.append((med_name, t_str))

            if has_window and not user.get('pending', False):
                user['pending'] = True
                changed = True
            elif not has_window and user.get('pending', False):
                user['pending'] = False
                changed = True
                # 追加未服药日志（纯文本，一行一条，去重）
                self._log_misses(miss_path, user_id, past_slots, today_str, now)

        # 写回 plan
        if changed:
            with open(plan_path, 'w', encoding='utf-8') as f:
                json.dump(plan, f, ensure_ascii=False, indent=4)

    def _log_misses(self, miss_path, user_id, past_slots, today_str, now):
        """追加未服药日志，自动按今天去重"""

        # 读取今天已有的日志行，用于去重
        existing = set()
        if os.path.exists(miss_path):
            with open(miss_path, 'r', encoding='utf-8') as f:
                for line in f:
                    if today_str in line:
                        existing.add(line.strip())

        with open(miss_path, 'a', encoding='utf-8') as f:
            for med_name, t_str in past_slots:
                new_line = (
                    f"{now.strftime('%Y-%m-%d %H:%M:%S')} [MISS] "
                    f"{user_id} | {med_name} | 计划{t_str} | 超时未服药"
                )
                if new_line not in existing:
                    f.write(new_line + "\n")
