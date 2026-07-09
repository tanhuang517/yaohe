"""
人脸识别助手 —— 封装「启动识别程序 + 动图加载 + 结果监听」流程，供多处复用。
"""

import os
import sys
import subprocess
from PyQt5.QtCore import QFileSystemWatcher, Qt
from PyQt5.QtWidgets import QDialog, QVBoxLayout, QLabel
from PyQt5.QtGui import QMovie


class FaceRecognitionHelper:
    """人脸识别助手 —— 封装启动、动图、监听，回调解耦"""

    FACE_REC_PATH = "/yaohe/Anti-Face-Recognition/python/face_recognition.py"
    RESULT_FILE = "/yaohe/Anti-Face-Recognition/python/recognition_result.txt"
    GIF_PATH = "/yaohe/Gui/widgets/loading.gif"

    def __init__(self):
        self._watcher = None
        self._dialog = None

        # 回调
        self.on_result = None      # callable(user_id: str)
        self.on_cancelled = None   # callable()
        self.on_error = None       # callable(msg: str)

    def start(self):
        """启动人脸识别：发动图 + 启动脚本 + 监听结果"""
        self._show_loading()

        if not os.path.exists(self.FACE_REC_PATH):
            self._fail(f"人脸识别脚本不存在:\n{self.FACE_REC_PATH}")
            return
        # 使用当前运行的 Python 解释器启动识别脚本，不强制要求指定虚拟环境

        # 清除旧结果
        with open(self.RESULT_FILE, 'w') as f:
            f.write("")

        try:
            # 直接使用当前运行的 Python 解释器启动识别脚本
            subprocess.Popen([sys.executable, self.FACE_REC_PATH])
        except Exception as e:
            self._fail(f"启动人脸识别失败:\n{str(e)}")
            return

        # 监听结果文件
        self._watcher = QFileSystemWatcher()
        self._watcher.fileChanged.connect(self._on_result_changed)
        self._watcher.addPath(self.RESULT_FILE)

    def stop(self):
        """强制停止监听并关闭动图"""
        self._stop_watcher()
        self._hide_loading()

    # ---------- 内部 ----------

    def _show_loading(self):
        self._dialog = QDialog()
        self._dialog.setWindowTitle("请稍候")
        self._dialog.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self._dialog.setModal(True)
        self._dialog.setStyleSheet("QDialog { background-color: #f2fbff; }")

        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignCenter)

        if os.path.exists(self.GIF_PATH):
            label = QLabel()
            label.setAlignment(Qt.AlignCenter)
            movie = QMovie(self.GIF_PATH)
            label.setMovie(movie)
            movie.start()
            layout.addWidget(label)
        else:
            label = QLabel("正在识别身份...")
            label.setAlignment(Qt.AlignCenter)
            label.setStyleSheet("font-size: 20px; color: #333; padding: 20px;")
            layout.addWidget(label)

        self._dialog.setLayout(layout)
        self._dialog.showFullScreen()

    def _hide_loading(self):
        if self._dialog:
            self._dialog.close()
            self._dialog = None

    def _stop_watcher(self):
        if self._watcher and self.RESULT_FILE in self._watcher.files():
            self._watcher.removePath(self.RESULT_FILE)
        self._watcher = None

    def _on_result_changed(self, path=None):
        if not os.path.exists(self.RESULT_FILE):
            return
        try:
            with open(self.RESULT_FILE, 'r', encoding='utf-8') as f:
                user_id = f.read().strip()
        except Exception:
            return

        if not user_id:
            return

        # 收到有效结果
        self._stop_watcher()
        self._hide_loading()

        if user_id == "__CANCELLED__":
            if self.on_cancelled:
                self.on_cancelled()
        else:
            if self.on_result:
                self.on_result(user_id)

    def _fail(self, msg: str):
        self._stop_watcher()
        self._hide_loading()
        if self.on_error:
            self.on_error(msg)
