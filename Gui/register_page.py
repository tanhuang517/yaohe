from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QLabel, QPushButton, QHBoxLayout,
                             QMessageBox, QGroupBox, QDesktopWidget, QScrollArea, QFileDialog, QDialog)
from PyQt5.QtCore import Qt, QTimer, QFileSystemWatcher
from PyQt5.QtGui import QPixmap, QMovie
from user_info_page import UserInfoWindow
import subprocess
import os
import sys


class RegisterPage(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.setStyleSheet("""
            RegisterPage {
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
        title_label = QLabel("用户注册")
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

        self.register_btn = QPushButton("录入信息")
        self.register_btn.setStyleSheet(button_style)
        self.register_btn.setCursor(Qt.PointingHandCursor)
        self.register_btn.clicked.connect(self.open_face_capture)
        main_layout.addWidget(self.register_btn)

        self.view_btn = QPushButton("用户信息")
        self.view_btn.setStyleSheet(button_style)
        self.view_btn.setCursor(Qt.PointingHandCursor)
        self.view_btn.clicked.connect(self.show_user_info)
        main_layout.addWidget(self.view_btn)

        main_layout.addStretch()

        # 左上角浮动按钮组：Home（回主界面）+ 返回（回注册页）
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

    def open_face_capture(self):
        """跳转到姓名输入子页面"""
        self.main_window.switch_to_name_input()

    def launch_face_capture(self, username):
        """启动人脸注册脚本（由 main_window 在姓名确认后调用）"""
        face_reg_path = "/yaohe/Anti-Face-Recognition/python/face_register_guided.py"
        if not os.path.exists(face_reg_path):
            QMessageBox.critical(self, "错误", f"人脸注册脚本不存在:\n{face_reg_path}")
            return


        try:
            subprocess.Popen([sys.executable, face_reg_path, username])
        except Exception as e:
            QMessageBox.critical(self, "错误", f"启动失败:\n{str(e)}")
            return

        # 显示加载动图
        self._show_loading_dialog()

    def _show_loading_dialog(self):
        """显示加载动图对话框，监听注册完成信号自动关闭"""
        gif_path = "/yaohe/Gui/widgets/loading.gif"

        self.loading_dialog = QDialog(self)
        self.loading_dialog.setWindowTitle("请稍候")
        self.loading_dialog.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.loading_dialog.setModal(True)
        self.loading_dialog.setStyleSheet("""
            QDialog {
                background-color: #f2fbff;
            }
        """)

        dialog_layout = QVBoxLayout()
        dialog_layout.setAlignment(Qt.AlignCenter)

        if os.path.exists(gif_path):
            loading_label = QLabel()
            loading_label.setAlignment(Qt.AlignCenter)
            movie = QMovie(gif_path)
            loading_label.setMovie(movie)
            movie.start()
            dialog_layout.addWidget(loading_label)
        else:
            loading_label = QLabel("正在启动摄像头...")
            loading_label.setAlignment(Qt.AlignCenter)
            loading_label.setStyleSheet("font-size: 20px; color: white; padding: 20px;")
            dialog_layout.addWidget(loading_label)

        self.loading_dialog.setLayout(dialog_layout)
        self.loading_dialog.showFullScreen()

        # 监听独立信号文件，注册完成时子进程写入 "DONE"
        reg_result_file = "/yaohe/Anti-Face-Recognition/python/register_result.txt"
        with open(reg_result_file, 'w') as f:
            f.write("")  # 清空旧内容
        self._reg_watcher = QFileSystemWatcher()
        self._reg_watcher.fileChanged.connect(self._on_reg_done)
        self._reg_watcher.addPath(reg_result_file)

        # 兜底：30 秒超时自动关闭
        QTimer.singleShot(30000, self._hide_loading_dialog)

    def _on_reg_done(self, path=None):
        """监听 register_result.txt 变化，注册完成则关闭动画"""
        reg_result_file = "/yaohe/Anti-Face-Recognition/python/register_result.txt"
        if not os.path.exists(reg_result_file):
            return
        try:
            with open(reg_result_file, 'r') as f:
                content = f.read().strip()
        except Exception:
            return
        if content == "DONE":
            self._hide_loading_dialog()

    def _hide_loading_dialog(self):
        """隐藏加载动图对话框并清理监听器"""
        self._stop_reg_watcher()
        if hasattr(self, 'loading_dialog') and self.loading_dialog:
            self.loading_dialog.close()
            self.loading_dialog = None

    def _stop_reg_watcher(self):
        if hasattr(self, '_reg_watcher') and self._reg_watcher:
            reg_result_file = "/yaohe/Anti-Face-Recognition/python/register_result.txt"
            if reg_result_file in self._reg_watcher.files():
                self._reg_watcher.removePath(reg_result_file)
            self._reg_watcher = None

    def show_user_info(self):
        self.main_window.switch_to_user_info()

    def go_home(self):
        """返回主界面"""
        self.main_window.switch_to_main()

    def go_back(self):
        self.main_window.switch_to_main()
