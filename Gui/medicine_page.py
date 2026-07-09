from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QLabel, QPushButton, QHBoxLayout,
                             QMessageBox, QDesktopWidget, QScrollArea, QFrame,
                             QScroller, QSizePolicy, QDialog)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QMovie
import json
import os
import sys
import subprocess
sys.path.append('/yaohe')
from Servo.servo_controller import ServoController


class MedicineItem(QWidget):
    """可折叠的药品条目"""
    
    def __init__(self, bin_id, medicine_info, parent_layout, index, parent_page):
        super().__init__()
        self.bin_id = bin_id
        self.medicine_info = medicine_info
        self.parent_layout = parent_layout
        self.index = index
        self.parent_page = parent_page
        self.is_expanded = False
        self.detail_widget = None
        self.setup_ui()
    
    def setup_ui(self):
        # 主卡片容器
        self.card = QFrame()
        self.card.setStyleSheet("""
            QFrame {
                background-color: white;
                border-radius: 12px;
            }
        """)
        
        card_layout = QVBoxLayout()
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)
        self.card.setLayout(card_layout)
        
        # 头部（不可点击）
        self.header = QWidget()
        self.header.setStyleSheet("""
            QWidget {
                background-color: white;
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
            }
        """)
        
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(15, 12, 15, 12)
        self.header.setLayout(header_layout)
        
        # 药仓号标签（可点击）
        bin_label = QLabel(f"药仓 {self.bin_id}")
        bin_label.setStyleSheet("""
            font-size: 16px;
            font-weight: bold;
            color: white;
            padding: 6px 14px;
            background-color: #00796b;
            border-radius: 6px;
        """)
        bin_label.setCursor(Qt.PointingHandCursor)
        # 药仓标签点击事件
        bin_label.mousePressEvent = lambda e: self.toggle()
        header_layout.addWidget(bin_label)
        
        # 药名标签
        name_label = QLabel(self.medicine_info.get('name', '未知'))
        name_label.setWordWrap(True)
        name_label.setStyleSheet("""
            font-size: 20px;
            font-weight: bold;
            color: #333;
        """)
        header_layout.addWidget(name_label)
        
        header_layout.addStretch()
        
        # 展开/收起箭头
        self.arrow_label = QLabel("▶")
        self.arrow_label.setStyleSheet("""
            font-size: 16px;
            color: #666;
        """)
        header_layout.addWidget(self.arrow_label)
        
        card_layout.addWidget(self.header)
        
        # 将卡片添加到父布局
        self.parent_layout.insertWidget(self.index, self.card)
    
    def toggle(self):
        """切换展开/收起状态"""
        if self.is_expanded:
            self.collapse()
        else:
            self.expand()
    
    def expand(self):
        """展开详情"""
        self.is_expanded = True
        self.arrow_label.setText("▼")
        
        # 创建详情区域
        self.detail_widget = QWidget()
        self.detail_widget.setStyleSheet("""
            QWidget {
                background-color: #f8f9fa;
                border-bottom-left-radius: 12px;
                border-bottom-right-radius: 12px;
            }
        """)
        
        detail_layout = QVBoxLayout()
        detail_layout.setContentsMargins(20, 15, 20, 15)
        self.detail_widget.setLayout(detail_layout)
        
        # 添加详情内容
        self.add_detail_row(detail_layout, "药名", self.medicine_info.get('name', '未设置'))
        self.add_detail_row(detail_layout, "用法", self.medicine_info.get('usage', '未设置'))
        self.add_detail_row(detail_layout, "疗效", self.medicine_info.get('efficacy', '未设置'))
        self.add_detail_row(detail_layout, "副作用", self.medicine_info.get('side_effects', '未设置'))
        self.add_detail_row(detail_layout, "禁忌", self.medicine_info.get('contraindications', '未设置'))
        
        # 添加取药和删除按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        # 取药按钮
        dispense_btn = QPushButton("取药")
        dispense_btn.setStyleSheet("""
            QPushButton {
                background-color: #00796b;
                color: white;
                font-size: 16px;
                font-weight: bold;
                padding: 10px 30px;
                border-radius: 8px;
                border: none;
            }
            QPushButton:hover {
                background-color: #004d40;
            }
        """)
        dispense_btn.setCursor(Qt.PointingHandCursor)
        dispense_btn.clicked.connect(lambda: self.request_dispense())
        btn_layout.addWidget(dispense_btn)
        
        btn_layout.addSpacing(20)
        
        delete_btn = QPushButton("删除")
        delete_btn.setStyleSheet("""
            QPushButton {
                background-color: #e53935;
                color: white;
                font-size: 16px;
                font-weight: bold;
                padding: 10px 30px;
                border-radius: 8px;
                border: none;
            }
            QPushButton:hover {
                background-color: #c62828;
            }
        """)
        delete_btn.setCursor(Qt.PointingHandCursor)
        delete_btn.clicked.connect(lambda: self.request_delete())
        btn_layout.addWidget(delete_btn)
        
        detail_layout.addLayout(btn_layout)
        
        # 在卡片中添加详情
        self.card.layout().addWidget(self.detail_widget)
    
    def collapse(self):
        """收起详情"""
        self.is_expanded = False
        self.arrow_label.setText("▶")
        
        if self.detail_widget:
            self.card.layout().removeWidget(self.detail_widget)
            self.detail_widget.deleteLater()
            self.detail_widget = None
    
    def add_detail_row(self, layout, label_text, value_text):
        """添加详情行"""
        row_widget = QWidget()
        row_layout = QHBoxLayout()
        row_layout.setContentsMargins(0, 5, 0, 5)
        row_widget.setLayout(row_layout)
        
        label = QLabel(f"{label_text}：")
        label.setStyleSheet("""
            font-size: 16px;
            font-weight: bold;
            color: #00796b;
            min-width: 80px;
        """)
        
        value = QLabel(value_text)
        value.setWordWrap(True)
        value.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        value.setStyleSheet("""
            font-size: 16px;
            color: #333;
        """)
        
        row_layout.addWidget(label)
        row_layout.addWidget(value)
        
        layout.addWidget(row_widget)
    
    def request_delete(self):
        """请求删除药品"""
        self.parent_page.request_delete_medicine(self.bin_id)
    
    def request_dispense(self):
        """请求取药"""
        self.parent_page.request_dispense_medicine(self.bin_id)


class MedicinePage(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.medicine_items = []  # 存储药品条目组件
        self.servo_controller = None  # 按需创建
        
        self.setStyleSheet("""
            MedicinePage {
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

        margin_x = int(screen_width * 0.08)
        margin_y_top = int(screen_height * 0.05)
        margin_y_bottom = int(screen_height * 0.12)
        main_layout.setContentsMargins(margin_x, margin_y_top, margin_x, margin_y_bottom)
        main_layout.setSpacing(int(screen_height * 0.03))

        # 标题
        title_font_size = int(min(screen_width, screen_height) * 0.06)
        title_label = QLabel("药品管理")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet(f"""
            font-size: {title_font_size}px;
            font-weight: bold;
            color: #00796b;
            padding: 10px;
        """)
        main_layout.addWidget(title_label)

        main_layout.addSpacing(int(screen_height * 0.03))

        # 药品列表区域
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
                background: transparent;
            }
        """)

        # 触控滑动（手机式惯性滚动，仅纵向）
        QScroller.grabGesture(self.scroll_area, QScroller.LeftMouseButtonGesture)

        self.scroll_widget = QWidget()
        self.scroll_layout = QVBoxLayout()
        self.scroll_widget.setLayout(self.scroll_layout)
        self.scroll_layout.setSpacing(int(screen_height * 0.02))

        self.load_medicine_list()

        self.scroll_layout.addStretch()
        self.scroll_area.setWidget(self.scroll_widget)
        main_layout.addWidget(self.scroll_area)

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

        # 右上角浮动加号按钮（添加药物）
        btn_size = 56
        title_height = title_font_size + 20  # font + padding
        btn_y = margin_y_top + title_height // 2 - btn_size // 2
        add_btn = QPushButton("+", self)
        add_btn.setGeometry(screen_width - btn_size - 20, btn_y, btn_size, btn_size)
        add_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: #00796b;
                color: white;
                font-size: {int(btn_size * 0.55)}px;
                font-weight: bold;
                border-radius: {btn_size // 2}px;
                border: none;
                padding: 0px 0px 0px 0px;
            }}
            QPushButton:hover {{
                background-color: #004d40;
            }}
        """)
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self.on_add_medicine)
        add_btn.raise_()

    def load_medicines(self):
        """从JSON文件加载药品信息"""
        json_path = "/yaohe/medicine_info.json"
        medicines = []

        if not os.path.exists(json_path):
            return medicines

        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            for bin_info in data.get('bins', []):
                if bin_info.get('medicine'):
                    medicines.append({
                        'bin_id': bin_info['bin_id'],
                        'medicine': bin_info['medicine']
                    })
        except Exception as e:
            print(f"加载药品信息失败: {e}")

        return medicines

    def load_medicine_list(self):
        """加载药品列表到滚动区域"""
        screen_width = QDesktopWidget().screenGeometry().width()
        screen_height = QDesktopWidget().screenGeometry().height()

        # 清空现有内容
        while self.scroll_layout.count() > 0:
            item = self.scroll_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # 清空存储的条目组件
        self.medicine_items.clear()

        # 加载药品数据
        medicines = self.load_medicines()

        if medicines:
            for i, med in enumerate(medicines):
                # 创建可折叠的药品条目
                med_item = MedicineItem(
                    bin_id=med['bin_id'],
                    medicine_info=med['medicine'],
                    parent_layout=self.scroll_layout,
                    index=i,
                    parent_page=self
                )
                self.medicine_items.append(med_item)
        else:
            no_data_label = QLabel("暂无药品信息")
            no_data_label.setAlignment(Qt.AlignCenter)
            no_data_font_size = int(min(screen_width, screen_height) * 0.035)
            no_data_label.setStyleSheet(f"""
                font-size: {no_data_font_size}px;
                color: #888;
                padding: 20px;
            """)
            self.scroll_layout.addWidget(no_data_label)

        # 添加伸缩空间
        self.scroll_layout.addStretch()

    def request_delete_medicine(self, bin_id):
        """处理删除药品请求"""
        json_path = "/yaohe/medicine_info.json"

        if not os.path.exists(json_path):
            QMessageBox.critical(self, "错误", "药品信息文件不存在")
            return

        try:
            # 读取现有数据
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 查找对应药仓
            target_bin = None
            for bin_info in data.get('bins', []):
                if bin_info['bin_id'] == bin_id:
                    target_bin = bin_info
                    break

            if not target_bin:
                QMessageBox.critical(self, "错误", f"未找到药仓 {bin_id}")
                return

            if not target_bin.get('medicine'):
                QMessageBox.information(self, "提示", f"药仓 {bin_id} 中没有药品")
                return

            medicine_name = target_bin['medicine']['name']

            # 确认删除
            reply = QMessageBox.question(self, '确认删除',
                                        f'确定要删除药仓 {bin_id} 中的药品 "{medicine_name}" 吗？',
                                        QMessageBox.Yes | QMessageBox.No,
                                        QMessageBox.No)

            if reply == QMessageBox.Yes:
                # 初始化并启动舵机（按需）
                try:
                    self.servo_controller = ServoController()
                    self.servo_controller.start()
                except Exception as e:
                    QMessageBox.critical(self, "错误", f"舵机初始化失败: {e}")
                    return
                
                # 驱动舵机旋转到目标药仓
                try:
                    self.servo_controller.rotate_to_bin(bin_id)
                except Exception as e:
                    print(f"舵机旋转失败: {e}")
                
                # 停止舵机
                try:
                    self.servo_controller.stop()
                    self.servo_controller = None
                except Exception:
                    pass
                
                # 删除药品信息
                target_bin['medicine'] = None

                # 保存回文件
                with open(json_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=4)

                # 同步删除所有用户服药方案中的对应药品
                self._remove_from_plans(medicine_name)

                QMessageBox.information(self, '提示', f'已成功删除药品 "{medicine_name}"')

                # 刷新药品列表
                self.load_medicine_list()

        except Exception as e:
            QMessageBox.critical(self, "错误", f"删除失败: {str(e)}")

    def _remove_from_plans(self, medicine_name):
        """从所有用户的服药方案中删除指定药品"""
        plan_path = "/yaohe/medicine_plan.json"
        if not os.path.exists(plan_path):
            return

        try:
            with open(plan_path, 'r', encoding='utf-8') as f:
                plan_data = json.load(f)

            removed_count = 0
            for user in plan_data.get('users', []):
                medicines = user.get('medicines', [])
                before = len(medicines)
                user['medicines'] = [m for m in medicines if m.get('name') != medicine_name]
                removed_count += before - len(user['medicines'])

            if removed_count > 0:
                with open(plan_path, 'w', encoding='utf-8') as f:
                    json.dump(plan_data, f, ensure_ascii=False, indent=4)
                print(f"已从 {removed_count} 个服药方案中删除药品 \"{medicine_name}\"")
        except Exception as e:
            print(f"同步删除服药方案失败: {e}")

    def request_dispense_medicine(self, bin_id):
        """处理取药请求，驱动舵机转到指定药仓"""
        try:
            self.servo_controller = ServoController()
            self.servo_controller.start()
            self.servo_controller.rotate_to_bin(bin_id)
        except Exception as e:
            print(f"取药失败: {e}")
        finally:
            if self.servo_controller:
                try:
                    self.servo_controller.stop()
                    self.servo_controller = None
                except Exception:
                    pass

    def on_add_medicine(self):
        """点击加号按钮：调用 OCR 程序拍照识别药品并入库"""
        json_path = "/yaohe/medicine_info.json"
        if not os.path.exists(json_path):
            return

        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            full_count = 0
            total_count = len(data.get('bins', []))
            target_bin = None
            for bin_item in data.get('bins', []):
                if bin_item.get('medicine') is not None:
                    full_count += 1
                elif target_bin is None:
                    target_bin = bin_item['bin_id']

            if full_count >= total_count:
                return
        except Exception:
            return

        # 控制舵机将目标空药仓转出来
        if target_bin is not None:
            try:
                servo = ServoController()
                servo.start()
                servo.rotate_to_bin(target_bin)
                servo.stop()
            except Exception as e:
                print(f"[舵机] 旋转药仓失败: {e}", flush=True)

        # 调用 OCR 程序
        ocr_script = "/yaohe/PaddleOCR_V5/single_shot_entry.py"
        try:
            result = subprocess.run(
                [sys.executable, ocr_script],
                capture_output=True, text=True, timeout=120,
                cwd="/yaohe/PaddleOCR_V5"
            )

            print(f"[OCR] 输出:\n{result.stdout}", flush=True)
            if result.stderr:
                print(f"[OCR] 错误:\n{result.stderr}", flush=True)

            if result.returncode == 0:
                self._show_correct_animation()
                self.load_medicine_list()
        except subprocess.TimeoutExpired:
            pass
        except Exception as e:
            print(f"[ERROR] 调用识别程序失败: {e}", flush=True)

    def _show_correct_animation(self):
        """播放录入成功动画"""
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
        self.main_window.switch_to_main()
