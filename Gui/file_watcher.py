from PyQt5.QtCore import QFileSystemWatcher, QTimer
import os

class FileWatcher:
    """
    文件监听器类，用于监听指定文件的变化
    
    特性：
    - 使用 QFileSystemWatcher 监听文件系统变化
    - 支持延迟处理，避免重复触发
    - 提供成功/失败回调机制
    """
    
    def __init__(self, file_path, success_callback=None, failure_callback=None):
        """
        初始化文件监听器
        
        Args:
            file_path: 要监听的文件路径
            success_callback: 成功时的回调函数
            failure_callback: 失败时的回调函数
        """
        self.file_path = file_path
        self.success_callback = success_callback
        self.failure_callback = failure_callback
        
        # 初始化文件系统监听器
        self.file_watcher = QFileSystemWatcher()
        self.file_watcher.fileChanged.connect(self.on_file_changed)
        
        # 延迟定时器，避免重复触发
        self.change_timer = QTimer()
        self.change_timer.setSingleShot(True)
        self.change_timer.setInterval(500)  # 500ms延迟
        self.change_timer.timeout.connect(self.process_file_change)
    
    def start_watching(self):
        """开始监听文件"""
        if os.path.exists(self.file_path):
            # 如果文件已存在，先移除再添加以确保监听生效
            if self.file_path in self.file_watcher.files():
                self.file_watcher.removePath(self.file_path)
            self.file_watcher.addPath(self.file_path)
            print(f"[FileWatcher] 开始监听文件: {self.file_path}")
        else:
            # 如果文件不存在，创建空文件
            with open(self.file_path, 'w') as f:
                pass
            self.file_watcher.addPath(self.file_path)
            print(f"[FileWatcher] 创建并开始监听文件: {self.file_path}")
    
    def stop_watching(self):
        """停止监听文件"""
        if self.file_path in self.file_watcher.files():
            self.file_watcher.removePath(self.file_path)
            print(f"[FileWatcher] 停止监听文件: {self.file_path}")
    
    def on_file_changed(self, path):
        """文件变化时触发，使用定时器避免重复触发"""
        print(f"[FileWatcher] 检测到文件变化: {path}")
        self.change_timer.start()
    
    def process_file_change(self):
        """处理文件变化，读取内容并调用回调"""
        if not os.path.exists(self.file_path):
            return
        
        try:
            with open(self.file_path, 'r') as f:
                content = f.read().strip()
            
            if content == "success":
                print(f"[FileWatcher] 检测到成功状态")
                if self.success_callback:
                    self.success_callback()
                self.stop_watching()
            elif content == "failure":
                print(f"[FileWatcher] 检测到失败状态")
                if self.failure_callback:
                    self.failure_callback()
                self.stop_watching()
        except Exception as e:
            print(f"[FileWatcher] 读取文件失败: {e}")
    
    def set_callbacks(self, success_callback=None, failure_callback=None):
        """设置回调函数"""
        self.success_callback = success_callback
        self.failure_callback = failure_callback