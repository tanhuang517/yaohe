from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QLabel, QPushButton, QDesktopWidget,
                             QComboBox, QLineEdit, QHBoxLayout, QCheckBox,
                             QScrollArea, QFrame, QScroller, QDialog)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QMovie
import json
import os

class MedicinePlanPage(QWidget):
    """服药方案页面"""
    
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.current_user = None
        self.medicine_info = []
        self.selected_times = []
        self.setObjectName("MedicinePlanPage")
        self.load_medicine_info()
        self.setup_ui()
    
    def load_medicine_info(self):
        """加载药品信息"""
        json_path = "/yaohe/medicine_info.json"
        if os.path.exists(json_path):
            try:
                with open(json_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for bin_item in data.get('bins', []):
                        medicine = bin_item.get('medicine')
                        if medicine:
                            self.medicine_info.append(medicine['name'])
            except Exception as e:
                print(f"加载药品信息失败: {e}")
    
    def set_user(self, user_name):
        """设置当前用户"""
        self.current_user = user_name
        self.load_user_plan()
    
    def load_user_plan(self):
        """加载用户当前的服药方案"""
        if not self.current_user:
            return
        
        json_path = "/yaohe/medicine_plan.json"
        if not os.path.exists(json_path):
            return
        
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            for user in data.get('users', []):
                if user['user_id'] == self.current_user:
                    # 显示已有的服药方案
                    medicines = user.get('medicines', [])
                    if medicines:
                        # 选择第一个药品并加载其设置
                        first_med = medicines[0]
                        for i, med in enumerate(self.medicine_info):
                            if med['name'] == first_med['name']:
                                self.medicine_combo.setCurrentIndex(i)
                                self.qty_input.setCurrentText(str(first_med['quantity']))
                                
                                # 设置时间
                                for cb in self.time_checkboxes:
                                    cb.setChecked(cb.text() in first_med['time'])
                                break
        except Exception as e:
            print(f"加载用户服药方案失败: {e}")
    
    def setup_ui(self):
        screen_width = QDesktopWidget().screenGeometry().width()
        screen_height = QDesktopWidget().screenGeometry().height()

        self.setGeometry(0, 0, screen_width, screen_height)
        self.setStyleSheet("""
            #MedicinePlanPage {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #e0f7fa, stop:1 #b2ebf2);
            }
        """)

        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        margin_x = int(screen_width * 0.08)
        margin_y_top = int(screen_height * 0.01)
        margin_y_bottom = int(screen_height * 0.02)
        main_layout.setContentsMargins(margin_x, margin_y_top, margin_x, margin_y_bottom)
        main_layout.setSpacing(int(screen_height * 0.01))

        # 标题
        title_font_size = int(min(screen_width, screen_height) * 0.05)
        title = QLabel("服药方案")
        title.setAlignment(Qt.AlignCenter)
        title.setFixedHeight(int(screen_height * 0.08))
        title.setStyleSheet(f"""
            font-size: {title_font_size}px;
            font-weight: bold;
            color: #00796b;
            padding: 5px;
        """)
        main_layout.addWidget(title)

        main_layout.addSpacing(int(screen_height * 0.0025))

        # 内容区域
        content_frame = QFrame()
        content_frame.setObjectName("contentFrame")
        content_frame.setMaximumHeight(int(screen_height * 0.5))
        content_frame.setStyleSheet("""
            #contentFrame {
                background-color: white;
                border-radius: 15px;
                padding: 12px;
            }
        """)
        content_layout = QVBoxLayout()
        content_layout.setSpacing(8)
        content_layout.setContentsMargins(10, 10, 10, 10)
        content_frame.setLayout(content_layout)

        # 药品选择
        medicine_layout = QHBoxLayout()
        medicine_label = QLabel("选择药品：")
        medicine_label.setStyleSheet("font-size: 20px; font-weight: bold; color: #333;")
        medicine_label.setFixedWidth(180)
        medicine_layout.addWidget(medicine_label)
        
        self.medicine_combo = QComboBox()
        self.medicine_combo.setStyleSheet("""
            QComboBox {
                font-size: 20px;
                padding: 10px 15px;
                border: 2px solid #00796b;
                border-radius: 8px;
                min-width: 200px;
            }
            QComboBox::drop-down {
                border: none;
            }
        """)
        for medicine in self.medicine_info:
            self.medicine_combo.addItem(medicine)
        self.medicine_combo.currentIndexChanged.connect(self.on_medicine_changed)
        medicine_layout.addWidget(self.medicine_combo)
        medicine_layout.addStretch()
        content_layout.addLayout(medicine_layout)

        # 服药时间选择
        time_layout = QHBoxLayout()
        time_label = QLabel("服药时间：")
        time_label.setStyleSheet("font-size: 20px; font-weight: bold; color: #333;")
        time_label.setFixedWidth(180)
        time_layout.addWidget(time_label)
        
        # 时间选项
        self.time_options = [
            "06:00", "07:00", "08:00", "09:00", "10:00", "11:00",
            "12:00", "13:00", "14:00", "15:00", "16:00", "17:00",
            "18:00", "19:00", "20:00", "21:00", "22:00", "23:00"
        ]
        
        self.time_checkboxes = []
        time_grid_layout = QHBoxLayout()
        time_grid_layout.setSpacing(12)
        
        for time in self.time_options:
            checkbox = QCheckBox(time)
            checkbox.setStyleSheet("""
                QCheckBox {
                    font-size: 18px;
                    color: #333;
                    spacing: 10px;
                }
                QCheckBox::indicator {
                    width: 24px;
                    height: 24px;
                }
            """)
            checkbox.stateChanged.connect(self.on_time_changed)
            self.time_checkboxes.append(checkbox)
            time_grid_layout.addWidget(checkbox)
        
        time_scroll = QScrollArea()
        time_scroll.setWidgetResizable(True)
        time_scroll.setMaximumHeight(60)
        time_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        time_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        time_scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background: transparent;
            }
        """)
        QScroller.grabGesture(time_scroll.viewport(), QScroller.LeftMouseButtonGesture)
        time_widget = QWidget()
        time_widget.setLayout(time_grid_layout)
        time_scroll.setWidget(time_widget)
        time_layout.addWidget(time_scroll)
        content_layout.addLayout(time_layout)

        # 服药数量
        qty_layout = QHBoxLayout()
        qty_label = QLabel("服药数量（片/次）：")
        qty_label.setStyleSheet("font-size: 20px; font-weight: bold; color: #333;")
        qty_label.setFixedWidth(180)
        qty_layout.addWidget(qty_label)
        
        self.qty_input = QComboBox()
        self.qty_input.addItems([str(i) for i in range(1, 11)])  # 1-10片
        self.qty_input.setStyleSheet("""
            QComboBox {
                font-size: 20px;
                padding: 10px 15px;
                border: 2px solid #00796b;
                border-radius: 8px;
                min-width: 100px;
            }
            QComboBox::drop-down {
                border: none;
            }
        """)
        qty_layout.addWidget(self.qty_input)
        qty_layout.addStretch()
        content_layout.addLayout(qty_layout)

        main_layout.addWidget(content_frame)

        main_layout.addSpacing(int(screen_height * 0.02))

        # 按钮区域
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(20)

        # 保存按钮 — 占据一整行
        button_font_size = int(min(screen_width, screen_height) * 0.04)
        button_padding_x = int(screen_width * 0.08)
        button_padding_y = int(screen_height * 0.025)

        save_btn = QPushButton("保存方案")
        save_btn.setStyleSheet(f"""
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
        """)
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.clicked.connect(self.save_plan)
        btn_layout.addWidget(save_btn)

        main_layout.addLayout(btn_layout)

        # 左上角浮动按钮组：Home（回主界面）+ 返回（回用户信息页）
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

        if self.medicine_info:
            self.on_medicine_changed(0)
    
    def on_medicine_changed(self, index):
        """药品选择变化"""
        if index >= 0 and index < len(self.medicine_info):
            pass
    
    def on_time_changed(self, state):
        """时间选择变化时更新选中列表"""
        self.selected_times = [cb.text() for cb in self.time_checkboxes if cb.isChecked()]
    
    def save_plan(self):
        """保存服药方案"""
        if not self.current_user:
            return
        
        medicine_name = self.medicine_combo.currentText()
        if not medicine_name:
            return
        
        if not self.selected_times:
            return
        
        quantity = self.qty_input.currentText()
        if not quantity.isdigit() or int(quantity) <= 0:
            return
        
        # 构建药品信息
        new_medicine = {
            'name': medicine_name,
            'time': self.selected_times,
            'quantity': int(quantity)
        }
        
        # 保存到 JSON 文件
        json_path = "/yaohe/medicine_plan.json"
        
        if os.path.exists(json_path):
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        else:
            data = {'users': []}
        
        # 查找用户并添加/更新药品
        user_found = False
        for user in data['users']:
            if user['user_id'] == self.current_user:
                user_found = True
                # 检查是否已存在同名药品
                existing_index = None
                for i, med in enumerate(user.get('medicines', [])):
                    if med['name'] == medicine_name:
                        existing_index = i
                        break
                
                if existing_index is not None:
                    # 更新现有药品
                    user['medicines'][existing_index] = new_medicine
                else:
                    # 添加新药
                    user.setdefault('medicines', []).append(new_medicine)
                break
        
        if not user_found:
            # 创建新用户
            data['users'].append({
                'user_id': self.current_user,
                'medicines': [new_medicine]
            })
        
        # 保存文件
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        
        # 播放成功动图 2 秒
        self._show_success_gif()
    
    def _show_success_gif(self):
        """显示保存成功动图，2 秒后自动关闭"""
        gif_path = "/yaohe/Gui/widgets/correct.gif"
        if not os.path.exists(gif_path):
            return
        
        dialog = QDialog(self.main_window)
        dialog.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        dialog.setModal(True)
        dialog.setStyleSheet("background: white;")
        
        dialog_layout = QVBoxLayout()
        dialog_layout.setContentsMargins(0, 0, 0, 0)
        dialog_layout.setAlignment(Qt.AlignCenter)
        
        gif_label = QLabel()
        gif_label.setAlignment(Qt.AlignCenter)
        movie = QMovie(gif_path)
        gif_label.setMovie(movie)
        movie.start()
        dialog_layout.addWidget(gif_label)
        
        dialog.setLayout(dialog_layout)
        dialog.showFullScreen()
        
        QTimer.singleShot(1000, dialog.close)
    
    def go_home(self):
        """返回主界面"""
        self.main_window.switch_to_main()

    def go_back(self):
        """返回用户信息页面"""
        self.main_window.switch_to_user_info()
