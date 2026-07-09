from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QLabel, QPushButton, QHBoxLayout,
                             QMessageBox, QDesktopWidget, QScrollArea, QFrame, QScroller)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
import os
import json


class UserCard(QWidget):
    """可折叠的用户卡片"""
    
    def __init__(self, name, image_path):
        super().__init__()
        self.name = name
        self.image_path = image_path
        self.is_expanded = False
        self.detail_widget = None
        self.parent_ref = None
        self.setup_ui()
    
    def set_parent(self, parent_ref):
        """设置父组件引用"""
        self.parent_ref = parent_ref
    
    def setup_ui(self):
        # 主布局
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        self.setLayout(main_layout)
        
        # 主卡片容器
        self.card = QFrame()
        self.card.setObjectName("userCard")
        self.update_card_style(False)
        
        card_layout = QVBoxLayout()
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)
        self.card.setLayout(card_layout)
        
        # 头部（不可点击）
        self.header = QWidget()
        self.header.setObjectName("cardHeader")
        self.header.setStyleSheet("""
            QWidget#cardHeader {
                background-color: white;
                border-top-left-radius: 10px;
                border-top-right-radius: 10px;
            }
        """)
        
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(15, 12, 15, 12)
        self.header.setLayout(header_layout)
        
        # 用户照片（可点击）
        if os.path.exists(self.image_path):
            pixmap = QPixmap(self.image_path)
            scaled_pixmap = pixmap.scaled(120, 120, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            photo_label = QLabel()
            photo_label.setPixmap(scaled_pixmap)
        else:
            photo_label = QLabel("无图片")
            photo_label.setStyleSheet("color: #888; font-size: 14px;")
        photo_label.setFixedSize(120, 120)
        photo_label.setStyleSheet("""
            QLabel {
                background-color: white;
            }
        """)
        photo_label.setCursor(Qt.PointingHandCursor)
        # 照片点击事件
        photo_label.mousePressEvent = lambda e: self.toggle()
        header_layout.addWidget(photo_label)
        
        # 用户姓名
        name_label = QLabel(self.name)
        name_label.setStyleSheet("""
            font-size: 22px;
            font-weight: bold;
            color: #333;
            background-color: transparent;
        """)
        header_layout.addWidget(name_label)
        
        header_layout.addStretch()
        
        # 删除按钮（放大尺寸）
        delete_btn = QPushButton("删除")
        delete_btn.setStyleSheet("""
            QPushButton {
                background-color: #e53935;
                color: white;
                font-size: 18px;
                font-weight: bold;
                padding: 10px 30px;
                border-radius: 8px;
                border: none;
                margin-left: 10px;
            }
            QPushButton:hover {
                background-color: #c62828;
            }
        """)
        delete_btn.setCursor(Qt.PointingHandCursor)
        delete_btn.clicked.connect(lambda: self.request_delete())
        header_layout.addWidget(delete_btn)
        
        card_layout.addWidget(self.header)
        
        # 将卡片添加到主布局
        main_layout.addWidget(self.card)
    
    def update_card_style(self, is_expanded):
        """更新卡片样式"""
        if is_expanded:
            self.card.setStyleSheet("""
                QFrame#userCard {
                    background-color: white;
                    border-top-left-radius: 10px;
                    border-top-right-radius: 10px;
                    border-bottom-left-radius: 0px;
                    border-bottom-right-radius: 0px;
                }
            """)
        else:
            self.card.setStyleSheet("""
                QFrame#userCard {
                    background-color: white;
                    border-radius: 10px;
                }
            """)
    
    def toggle(self):
        """切换展开/收起"""
        if self.is_expanded:
            self.collapse()
        else:
            self.expand()
    
    def expand(self):
        """展开服药方案详情"""
        self.is_expanded = True
        self.update_card_style(True)
        
        # 更新头部样式
        self.header.setStyleSheet("""
            QWidget#cardHeader {
                background-color: white;
            }
            QWidget#cardHeader:hover {
                background-color: #f5f5f5;
            }
        """)
        
        # 创建详情区域
        self.detail_widget = QWidget()
        self.detail_widget.setStyleSheet("""
            QWidget {
                background-color: #f8f9fa;
                border-bottom-left-radius: 10px;
                border-bottom-right-radius: 10px;
            }
        """)
        
        detail_layout = QVBoxLayout()
        detail_layout.setContentsMargins(20, 15, 20, 15)
        self.detail_widget.setLayout(detail_layout)
        
        # 获取服药方案
        plan = self.load_medicine_plan()
        
        if plan:
            # 标题
            title_label = QLabel("服药方案")
            title_label.setStyleSheet("""
                font-size: 18px;
                font-weight: bold;
                color: #00796b;
                margin-bottom: 10px;
            """)
            detail_layout.addWidget(title_label)
            
            # 药品列表
            for i, medicine in enumerate(plan):
                med_widget = QWidget()
                med_widget.setStyleSheet("""
                    QWidget {
                        background-color: #ffffff;
                        border-radius: 6px;
                        padding: 5px;
                    }
                """)
                med_layout = QHBoxLayout()
                med_layout.setContentsMargins(10, 5, 10, 5)
                med_widget.setLayout(med_layout)
                
                # 药品信息区域
                info_widget = QWidget()
                info_layout = QVBoxLayout()
                info_widget.setLayout(info_layout)
                
                # 药品名称
                med_name = QLabel(f"药品：{medicine['name']}")
                med_name.setStyleSheet("""
                    font-size: 16px;
                    font-weight: bold;
                    color: #333;
                """)
                info_layout.addWidget(med_name)
                
                # 服药时间
                time_str = '、'.join(medicine['time'])
                time_label = QLabel(f"服药时间：{time_str}")
                time_label.setStyleSheet("""
                    font-size: 14px;
                    color: #666;
                    padding-left: 10px;
                """)
                info_layout.addWidget(time_label)
                
                # 服药数量
                qty_label = QLabel(f"服药数量：{medicine['quantity']} 片/次")
                qty_label.setStyleSheet("""
                    font-size: 14px;
                    color: #666;
                    padding-left: 10px;
                """)
                info_layout.addWidget(qty_label)
                
                med_layout.addWidget(info_widget)
                med_layout.addStretch()
                
                # 删除按钮
                del_btn = QPushButton("删除")
                del_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #e53935;
                        color: white;
                        font-size: 14px;
                        font-weight: bold;
                        padding: 6px 18px;
                        border-radius: 6px;
                        border: none;
                    }
                    QPushButton:hover {
                        background-color: #c62828;
                    }
                """)
                del_btn.setCursor(Qt.PointingHandCursor)
                del_btn.clicked.connect(self.create_remove_handler(i))
                med_layout.addWidget(del_btn)
                
                detail_layout.addWidget(med_widget)
        
        # 新建服药方案按钮（右下角）
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        new_plan_btn = QPushButton("新建服药方案")
        new_plan_btn.setStyleSheet("""
            QPushButton {
                background-color: #00796b;
                color: white;
                font-size: 16px;
                font-weight: bold;
                padding: 10px 25px;
                border-radius: 8px;
                border: none;
                margin-top: 15px;
            }
            QPushButton:hover {
                background-color: #004d40;
            }
        """)
        new_plan_btn.setCursor(Qt.PointingHandCursor)
        new_plan_btn.clicked.connect(self.goto_medicine_plan)
        btn_layout.addWidget(new_plan_btn)
        
        detail_layout.addLayout(btn_layout)
        
        # 添加到卡片
        self.card.layout().addWidget(self.detail_widget)
    
    def collapse(self):
        """收起详情"""
        self.is_expanded = False
        self.update_card_style(False)
        
        # 恢复头部样式
        self.header.setStyleSheet("""
            QWidget#cardHeader {
                background-color: white;
                border-top-left-radius: 10px;
                border-top-right-radius: 10px;
            }
            QWidget#cardHeader:hover {
                background-color: #f5f5f5;
            }
        """)
        
        if self.detail_widget:
            self.card.layout().removeWidget(self.detail_widget)
            self.detail_widget.deleteLater()
            self.detail_widget = None
    
    def load_medicine_plan(self):
        """加载用户的服药方案"""
        json_path = "/yaohe/medicine_plan.json"
        
        if not os.path.exists(json_path):
            return None
        
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            for user in data.get('users', []):
                if user['user_id'] == self.name:
                    return user.get('medicines', [])
        except Exception as e:
            print(f"加载服药方案失败: {e}")
        
        return None
    
    def create_remove_handler(self, index):
        """创建删除药品的处理器（解决闭包问题）"""
        def handler():
            self.remove_medicine(index)
        return handler
    
    def remove_medicine(self, index):
        """从服药方案中删除指定药品"""
        json_path = "/yaohe/medicine_plan.json"
        
        if not os.path.exists(json_path):
            return
        
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 找到当前用户并删除指定药品
            for user in data.get('users', []):
                if user['user_id'] == self.name:
                    medicines = user.get('medicines', [])
                    if 0 <= index < len(medicines):
                        removed_med = medicines.pop(index)
                        # 保存更新
                        with open(json_path, 'w', encoding='utf-8') as f:
                            json.dump(data, f, ensure_ascii=False, indent=4)
                        # 重新展开显示更新后的方案
                        self.collapse()
                        self.expand()
                        return
        
        except Exception as e:
            print(f"删除药品失败: {e}")
    
    def request_delete(self):
        """请求删除用户"""
        if self.parent_ref:
            self.parent_ref.delete_user(self.name, self.image_path)
    
    def goto_medicine_plan(self):
        """跳转到服药方案页面"""
        if self.parent_ref:
            self.parent_ref.goto_medicine_plan(self.name)


class UserInfoWindow(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.pic_dir = "/yaohe/Anti-Face-Recognition/python/pic/"
        self.user_cards = []  # 存储用户卡片组件
        self.setStyleSheet("""
            UserInfoWindow {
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
        """)
        self.setup_ui()

    def setup_ui(self):
        screen_width = QDesktopWidget().screenGeometry().width()
        screen_height = QDesktopWidget().screenGeometry().height()

        self.setGeometry(0, 0, screen_width, screen_height)

        main_layout = QVBoxLayout()
        self.setLayout(main_layout)
        main_layout.setContentsMargins(50, 10, 50, 20)

        title_label = QLabel("已录入用户信息")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setMaximumHeight(40)
        title_label.setStyleSheet("""
            font-size: 28px;
            font-weight: bold;
            color: #00796b;
            padding: 5px;
        """)
        main_layout.addWidget(title_label)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background: transparent;
            }
        """)
        self.scroll.setMaximumHeight(int(screen_height * 0.75))
        
        # 触控滑动（手机式惯性滚动）
        QScroller.grabGesture(self.scroll, QScroller.LeftMouseButtonGesture)

        self.container = QWidget()
        self.container_layout = QVBoxLayout()
        self.container.setLayout(self.container_layout)

        self.load_user_list()

        self.scroll.setWidget(self.container)
        main_layout.addWidget(self.scroll)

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

    def load_user_list(self):
        """加载用户列表到滚动区域"""
        # 清空现有内容
        while self.container_layout.count() > 0:
            item = self.container_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # 清空存储的卡片组件
        self.user_cards.clear()

        if os.path.exists(self.pic_dir):
            files = os.listdir(self.pic_dir)
            jpg_files = [f for f in files if f.lower().endswith('.jpg')]
        else:
            jpg_files = []

        if not jpg_files:
            no_user_label = QLabel("暂无录入用户")
            no_user_label.setAlignment(Qt.AlignCenter)
            no_user_label.setStyleSheet("""
                font-size: 24px;
                color: #888;
                padding: 50px;
            """)
            self.container_layout.addWidget(no_user_label)
        else:
            for filename in jpg_files:
                name = filename.replace('.jpg', '').replace('.JPG', '')
                image_path = os.path.join(self.pic_dir, filename)
                
                # 创建可折叠的用户卡片
                user_card = UserCard(name, image_path)
                user_card.set_parent(self)
                self.user_cards.append(user_card)
                self.container_layout.addWidget(user_card)

        self.container_layout.addStretch()

    def delete_user(self, name, image_path):
        if os.path.exists(image_path):
            os.remove(image_path)

        pkl_path = "/yaohe/Anti-Face-Recognition/python/registered_faces.pkl"
        if os.path.exists(pkl_path):
            import pickle
            with open(pkl_path, 'rb') as f:
                faces = pickle.load(f)
            if name in faces:
                del faces[name]
                with open(pkl_path, 'wb') as f:
                    pickle.dump(faces, f)

        # 删除服药方案数据
        plan_path = "/yaohe/medicine_plan.json"
        if os.path.exists(plan_path):
            with open(plan_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            users = data.get('users', [])
            data['users'] = [u for u in users if u.get('user_id') != name]
            with open(plan_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=4)

        # 刷新用户列表
        self.load_user_list()

    def goto_medicine_plan(self, user_name):
        """跳转到服药方案页面"""
        self.main_window.open_medicine_plan(user_name)

    def go_home(self):
        """返回主界面"""
        self.main_window.switch_to_main()

    def go_back(self):
        self.main_window.switch_to_register()
    
    def showEvent(self, event):
        """页面显示时自动刷新用户列表"""
        self.load_user_list()
        super().showEvent(event)
