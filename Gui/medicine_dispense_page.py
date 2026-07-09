from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QLabel, QPushButton,
                             QMessageBox, QDesktopWidget)
from PyQt5.QtCore import Qt

from face_recognition_helper import FaceRecognitionHelper


class MedicineDispensePage(QWidget):
    """服药页面（常规服药）"""

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self._dispense_mode = None
        self._face_helper = None

        self.setStyleSheet("""
            MedicineDispensePage {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #e0f7fa, stop:1 #b2ebf2);
            }
        """)
        self.setup_ui()

    def setup_ui(self):
        screen_width = QDesktopWidget().screenGeometry().width()
        screen_height = QDesktopWidget().screenGeometry().height()

        self.setGeometry(0, 0, screen_width, screen_height)

        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        margin_x = int(screen_width * 0.08)
        margin_y_top = int(screen_height * 0.05)
        margin_y_bottom = int(screen_height * 0.12)
        main_layout.setContentsMargins(margin_x, margin_y_top, margin_x, margin_y_bottom)
        main_layout.setSpacing(int(screen_height * 0.03))

        title_font_size = int(min(screen_width, screen_height) * 0.06)
        title_label = QLabel("服药")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet(f"""
            font-size: {title_font_size}px;
            font-weight: bold;
            color: #00796b;
            padding: 10px;
        """)
        main_layout.addWidget(title_label)

        main_layout.addSpacing(int(screen_height * 0.05))

        button_font_size = int(min(screen_width, screen_height) * 0.04)
        button_padding_x = int(screen_width * 0.1)
        button_padding_y = int(screen_height * 0.03)

        button_style = f"""
            QPushButton {{
                background-color: #00796b;
                color: white;
                font-size: {button_font_size}px;
                font-weight: bold;
                padding: {button_padding_y}px {button_padding_x}px;
                border-radius: 12px;
                border: none;
                min-width: 200px;
            }}
            QPushButton:hover {{
                background-color: #004d40;
            }}
            QPushButton:pressed {{
                background-color: #00695c;
            }}
            QPushButton#back_btn {{
                background-color: #9e9e9e;
            }}
            QPushButton#back_btn:hover {{
                background-color: #757575;
            }}
        """

        self.regular_btn = QPushButton("常规服药")
        self.regular_btn.setStyleSheet(button_style)
        self.regular_btn.setCursor(Qt.PointingHandCursor)
        self.regular_btn.clicked.connect(lambda: self._start_recognition('regular'))
        main_layout.addWidget(self.regular_btn)

        main_layout.addStretch()

        # 左上角浮动按钮组
        home_btn = QPushButton("⌂", self)
        home_btn.setGeometry(20, 15, 42, 42)
        home_btn.setStyleSheet("""
            QPushButton {
                background-color: rgba(0, 121, 107, 0.4);
                color: white;
                font-size: 22px;
                font-weight: bold;
                border-radius: 21px;
                border: none;
                padding: 0px 0px 3px 0px;
            }
            QPushButton:hover {
                background-color: rgba(0, 77, 64, 0.6);
            }
        """)
        home_btn.setCursor(Qt.PointingHandCursor)
        home_btn.clicked.connect(self.go_home)
        home_btn.raise_()

        back_btn = QPushButton("←", self)
        back_btn.setGeometry(70, 15, 42, 42)
        back_btn.setStyleSheet("""
            QPushButton {
                background-color: rgba(158, 158, 158, 0.4);
                color: white;
                font-size: 22px;
                font-weight: bold;
                border-radius: 21px;
                border: none;
                padding: 0px 0px 2px 0px;
            }
            QPushButton:hover {
                background-color: rgba(117, 117, 117, 0.6);
            }
        """)
        back_btn.setCursor(Qt.PointingHandCursor)
        back_btn.clicked.connect(self.go_back)
        back_btn.raise_()

    def _start_recognition(self, mode):
        """启动人脸识别"""
        self._dispense_mode = mode
        self._face_helper = FaceRecognitionHelper()
        self._face_helper.on_result = self._on_user_recognized
        self._face_helper.on_error = lambda msg: QMessageBox.critical(self, "错误", msg)
        self._face_helper.start()

    def _on_user_recognized(self, user_id: str):
        """识别成功后跳转服药进度"""
        if self._dispense_mode == 'regular':
            self.main_window.switch_to_dispense_progress(user_id)

    def go_home(self):
        """返回主界面"""
        if self._face_helper:
            self._face_helper.stop()
            self._face_helper = None
        self.main_window.switch_to_main()

    def go_back(self):
        """返回主页面"""
        if self._face_helper:
            self._face_helper.stop()
            self._face_helper = None
        self.main_window.switch_to_main()
