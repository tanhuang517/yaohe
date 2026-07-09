import os
import sys
import cv2
import numpy as np
import pickle
import time
import re
import json
import subprocess
from PIL import Image, ImageDraw, ImageFont
from utils.face_utils import face_alignment
from utils.load_lib import FaceLiveness, FaceEmbedding
from ctypes import c_int, byref

AUDIO_DEVICE = "plughw:1,0"


class GuidedFaceRegistration:
    def __init__(self, model_path="/yaohe/Anti-Face-Recognition/weights/mobilenetv3_small_mcp.bin",
                 custom_name=None):
        """
        初始化带引导的人脸注册系统
        
        Args:
            model_path: TFLite模型路径
            custom_name: 自定义用户名，为None时自动生成
        """
        self.custom_name = custom_name
        # 初始化活体检测
        self.face_liveness = FaceLiveness()

        # 初始化人脸识别引擎
        from utils.load_lib import FaceEmbedding
        self.recognizer = FaceEmbedding(model_path)
        
        # 加载已保存的人脸数据（如果存在）
        self.registered_faces = self.load_registered_faces()
        
        # 理想人脸区域参数（占画面比例）
        self.target_ratio = 0.1  # 人脸占画面面积的理想比例
        self.min_ratio = 0.002   # 最小比例（允许更远的距离）
        self.max_ratio = 0.1    # 最大比例（太大）
        self.center_tolerance = 0.4  # 中心偏移容忍度（0-1）
        
        # 连续满足条件的帧数（用于稳定触发）
        self.ready_frame_count = 0
        self.ready_frame_threshold = 15  # 连续15帧满足条件才保存

    def load_registered_faces(self, filepath="/yaohe/Anti-Face-Recognition/python/registered_faces.pkl"):
        """从文件加载已注册的人脸数据"""
        if os.path.exists(filepath):
            with open(filepath, 'rb') as f:
                return pickle.load(f)
        else:
            return {}
    
    def save_registered_faces(self, filepath="/yaohe/Anti-Face-Recognition/python/registered_faces.pkl"):
        """保存注册的人脸数据到文件"""
        with open(filepath, 'wb') as f:
            pickle.dump(self.registered_faces, f)
        print(f"人脸数据已保存到 {filepath}")

    def evaluate_face_position(self, frame, face):
        """
        评估人脸在画面中的位置是否合适
        
        Returns:
            dict: 包含是否就绪和提示信息
        """
        frame_h, frame_w = frame.shape[:2]
        bbox = face["bbox"]  # [x1, y1, x2, y2]
        
        # 计算人脸中心
        face_center_x = (bbox[0] + bbox[2]) / 2
        face_center_y = (bbox[1] + bbox[3]) / 2
        
        # 计算人脸大小（占画面比例）
        face_width = bbox[2] - bbox[0]
        face_height = bbox[3] - bbox[1]
        face_area_ratio = (face_width * face_height) / (frame_w * frame_h)
        
        # 计算偏离中心距离（归一化到0-1）
        center_offset_x = abs(face_center_x - frame_w/2) / (frame_w/2)
        center_offset_y = abs(face_center_y - frame_h/2) / (frame_h/2)
        
        # 判断条件
        is_centered = (center_offset_x < self.center_tolerance) and (center_offset_y < self.center_tolerance)
        is_size_ok = (face_area_ratio > self.min_ratio) and (face_area_ratio < self.max_ratio)
        is_real = face["is_real"]
        confidence_ok = face["confidence"] > 0.5
        
        # 生成提示信息
        hints = []
        if not is_real:
            hints.append("请使用真实人脸")
        elif not is_centered:
            if center_offset_x > center_offset_y:
                if face_center_x < frame_w/2:
                    hints.append("请向右移动")
                else:
                    hints.append("请向左移动")
            else:
                if face_center_y < frame_h/2:
                    hints.append("请向上移动")
                else:
                    hints.append("请向下移动")
        elif face_area_ratio < self.min_ratio:
            hints.append("请靠近摄像头")
        elif face_area_ratio > self.max_ratio:
            hints.append("请远离摄像头")
        elif not confidence_ok:
            hints.append("请保持稳定")
        
        return {
            'is_ready': is_centered and is_size_ok and is_real and confidence_ok,
            'hints': hints,
            'face_center': (face_center_x, face_center_y),
            'face_ratio': face_area_ratio,
            'is_real': is_real
        }

    def draw_guidance(self, frame, face, evaluation):
        """
        在画面上绘制中文提示信息
        """
        # 将 OpenCV 图像转换为 PIL 图像
        img_pil = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(img_pil)
        
        # 尝试加载中文字体
        font = None
        font_paths = [
            '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
            '/usr/share/fonts/truetype/arphic/ukai.ttc',
            '/usr/share/fonts/truetype/arphic/uming.ttc',
            '/usr/share/fonts/truetype/freefont/FreeSans.ttf',
        ]
        
        for font_path in font_paths:
            if os.path.exists(font_path):
                font = ImageFont.truetype(font_path, 24)
                break
        
        if font is None:
            font = ImageFont.load_default()
        
        # 在画面顶部居中显示提示信息
        frame_w = frame.shape[1]
        bg_padding = 10  # 定义在两个 if 块之前
        
        if evaluation['hints']:
            # 显示第一条提示
            hint_text = evaluation['hints'][0]
            # 获取文字宽度
            bbox = draw.textbbox((0, 0), hint_text, font=font)
            text_width = bbox[2] - bbox[0]
            text_x = (frame_w - text_width) // 2
            text_y = 30
            
            # 绘制半透明背景
            draw.rectangle(
                [text_x - bg_padding, text_y - 20, text_x + text_width + bg_padding, text_y + 10],
                fill=(0, 0, 0, 150)  # 黑色半透明
            )
            # 绘制文字
            draw.text((text_x, text_y - 18), hint_text, font=font, fill=(0, 255, 0))
        
        # 在画面底部显示状态
        if evaluation['is_ready']:
            status_text = "人脸位置正确，正在确认..."
            bbox = draw.textbbox((0, 0), status_text, font=font)
            text_width = bbox[2] - bbox[0]
            text_x = (frame_w - text_width) // 2
            text_y = frame.shape[0] - 30
            
            draw.rectangle(
                [text_x - bg_padding, text_y - 20, text_x + text_width + bg_padding, text_y + 10],
                fill=(0, 0, 0, 150)
            )
            draw.text((text_x, text_y - 18), status_text, font=font, fill=(0, 255, 0))
        
        # 将 PIL 图像转换回 OpenCV 格式
        return cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)

    def save_face_data(self, frame, face):
        """
        保存人脸图片和特征数据
        
        Args:
            frame: 包含人脸的帧
            face: 人脸检测结果
        
        Returns:
            bool: 是否保存成功
        """
        save_dir = "/yaohe/Anti-Face-Recognition/python/pic"
        os.makedirs(save_dir, exist_ok=True)
        
        if self.custom_name:
            name = self.custom_name
        else:
            # 自动生成序号文件名
            existing_files = [f for f in os.listdir(save_dir) if re.match(r'^用户\d+\.jpg$', f)]
            existing_nums = {int(re.search(r'用户(\d+)', f).group(1)) for f in existing_files}
            num = 1
            while num in existing_nums:
                num += 1
            name = f"用户{num}"
        
        # 保存照片
        photo_path = os.path.join(save_dir, f"{name}.jpg")
        cv2.imwrite(photo_path, frame)
        print(f"照片已保存到: {photo_path}")
        
        # 提取人脸特征
        try:
            landmarks = np.array(face["landmarks"], dtype=np.float32)
            embedding = self.recognizer.get_embedding(frame, landmarks)
            
            # 保存到注册人脸字典
            self.registered_faces[name] = [embedding]
            print(f"已注册 {name} 的人脸")
            
            # 保存注册的人脸数据
            self.save_registered_faces()
            
            return True
        except Exception as e:
            print(f"提取人脸特征失败: {e}")
            return False
    
    def run_guided_registration(self, camera_id=0):
        """
        运行带引导的人脸注册流程
        
        Args:
            camera_id: 摄像头设备ID
        """
        print("带引导的人脸注册系统")
        print("将人脸对准画面中央的绿色框")
        print("按 'q' 键或点击停止按钮退出")

        subprocess.Popen(["aplay", "-D", AUDIO_DEVICE, "-q",
                          "/yaohe/Anti-Face-Recognition/python/look_camera.wav"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # 停止标志
        self.stop_flag = False
        
        # 初始化相机
        cap = cv2.VideoCapture(camera_id)
        if not cap.isOpened():
            print("无法打开相机")
            return
        
        # 设置摄像头分辨率
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        # 屏幕分辨率
        screen_width = 1024
        screen_height = 600
        
        # 创建全屏窗口
        cv2.namedWindow('Guided Face Registration', cv2.WND_PROP_FULLSCREEN)
        cv2.setWindowProperty('Guided Face Registration', cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        
        print(f"屏幕分辨率: {screen_width}x{screen_height}")
        
        # 定义停止按钮区域（右上角）
        button_width = 120
        button_height = 40
        button_x = screen_width - button_width - 20
        button_y = 20
        
        # 鼠标点击事件处理函数
        def mouse_callback(event, x, y, flags, param):
            if event == cv2.EVENT_LBUTTONDOWN:
                # 检查是否点击了停止按钮区域
                if button_x <= x <= button_x + button_width and button_y <= y <= button_y + button_height:
                    print("\n用户点击停止按钮")
                    self.stop_flag = True
        
        # 设置鼠标回调
        cv2.setMouseCallback('Guided Face Registration', mouse_callback)
        
        while True:
            ret, frame = cap.read()
            if not ret:
                print("无法读取相机画面")
                break
            
            try:
                # 检测当前帧中的人脸
                detected_faces = self.face_liveness.detect_from_frame(frame)
                
                if detected_faces:
                    # 选择置信度最高的人脸
                    face = max(detected_faces, key=lambda x: x['confidence'])
                    
                    # 评估人脸位置
                    evaluation = self.evaluate_face_position(frame, face)
                    
                    # 更新就绪帧数并在终端显示提示
                    if evaluation['is_ready']:
                        self.ready_frame_count += 1
                        print(f"\r[状态] 人脸位置正确，确认中... {self.ready_frame_count}/{self.ready_frame_threshold}", end='')
                    else:
                        self.ready_frame_count = 0
                        # 在终端显示引导提示
                        if evaluation['hints']:
                            hints_str = " | ".join(evaluation['hints'])
                            print(f"\r[提示] {hints_str}", end='')
                        else:
                            print("\r[提示] 请调整人脸位置", end='')
                    
                    # 保存原始帧（用于后续保存照片）
                    original_frame = frame.copy()
                    
                    # 绘制引导信息（仅用于显示）
                    frame = self.draw_guidance(frame, face, evaluation)
                    
                    # 自动触发保存
                    if self.ready_frame_count >= self.ready_frame_threshold:
                        print("\n人脸位置符合要求，正在保存...")
                        if self.save_face_data(original_frame, face):
                            print("注册成功！")
                        else:
                            print("注册失败，请重试")
                        print("程序将自动退出...")
                        time.sleep(2)  # 短暂停顿，让用户看到结果
                        break  # 保存一张后退出
                
                else:
                    # 未检测到人脸
                    self.ready_frame_count = 0
                    print("\r[提示] 未检测到人脸，请对准摄像头", end='')
            
            except Exception as e:
                print(f"\n[错误] 检测出错: {e}")
            
            # 按原比例居中显示摄像头画面
            frame_h, frame_w = frame.shape[:2]
            
            # 计算缩放比例（保持原比例）
            scale_w = screen_width / frame_w
            scale_h = screen_height / frame_h
            scale = min(scale_w, scale_h)  # 取较小的缩放比例，确保画面能完全显示
            
            # 计算缩放后的尺寸
            new_w = int(frame_w * scale)
            new_h = int(frame_h * scale)
            
            # 缩放画面
            scaled_frame = cv2.resize(frame, (new_w, new_h))
            
            # 创建全屏背景（与UI背景一致的浅青色渐变）
            full_screen = np.zeros((screen_height, screen_width, 3), dtype=np.uint8)
            # UI背景色: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #e0f7fa, stop:1 #b2ebf2)
            # 使用起始色 #e0f7fa (RGB: 224, 247, 250)
            full_screen[:] = (250, 247, 224)  # 注意OpenCV是BGR顺序
            
            # 计算居中位置
            x_offset = (screen_width - new_w) // 2
            y_offset = (screen_height - new_h) // 2
            
            # 将缩放后的画面放置在居中位置
            full_screen[y_offset:y_offset+new_h, x_offset:x_offset+new_w] = scaled_frame
            
            # 绘制停止按钮（红色圆角矩形）
            # 按钮背景
            cv2.rectangle(full_screen, (button_x, button_y), 
                        (button_x + button_width, button_y + button_height), 
                        (0, 0, 255), -1)  # 红色背景
            # 按钮边框
            cv2.rectangle(full_screen, (button_x, button_y), 
                        (button_x + button_width, button_y + button_height), 
                        (255, 255, 255), 2)  # 白色边框
            
            # 使用 PIL 绘制中文按钮文字（OpenCV 默认字体不支持中文）
            full_screen_pil = Image.fromarray(cv2.cvtColor(full_screen, cv2.COLOR_BGR2RGB))
            draw = ImageDraw.Draw(full_screen_pil)
            
            # 尝试加载中文字体
            button_font = None
            font_paths = [
                '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
                '/usr/share/fonts/truetype/arphic/ukai.ttc',
                '/usr/share/fonts/truetype/arphic/uming.ttc',
                '/usr/share/fonts/truetype/freefont/FreeSans.ttf',
            ]
            
            for font_path in font_paths:
                if os.path.exists(font_path):
                    button_font = ImageFont.truetype(font_path, 20)
                    break
            
            if button_font is None:
                button_font = ImageFont.load_default()
            
            # 绘制按钮文字
            button_text = "停止"
            bbox = draw.textbbox((0, 0), button_text, font=button_font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            text_x = button_x + (button_width - text_width) // 2
            text_y = button_y + (button_height - text_height) // 2
            draw.text((text_x, text_y), button_text, font=button_font, fill=(255, 255, 255))
            
            # 转换回 OpenCV 格式
            full_screen = cv2.cvtColor(np.array(full_screen_pil), cv2.COLOR_RGB2BGR)
            
            # 显示全屏画面
            cv2.imshow('Guided Face Registration', full_screen)
            
            # 检查按键
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("\n用户退出")
                break
            
            # 检查停止标志
            if self.stop_flag:
                print("\n用户点击停止按钮")
                break
        
        # 释放资源
        cap.release()
        cv2.destroyAllWindows()

        # 通知GUI注册流程已完成
        # 1) 更新 share_task.json（供外部任务分发使用）
        task_file = "/yaohe/share_task.json"
        if os.path.exists(task_file):
            with open(task_file, 'r', encoding='utf-8') as f:
                task = json.load(f)
            if task.get("task_type") == "USER_REGISTER":
                task["status"] = "done"
                with open(task_file, 'w', encoding='utf-8') as f:
                    json.dump(task, f, ensure_ascii=False)
                print("[注册] 已通知GUI注册完成")
        # 2) 写入独立的注册完成信号文件（供 register_page 监听）
        reg_result_file = "/yaohe/Anti-Face-Recognition/python/register_result.txt"
        with open(reg_result_file, 'w') as f:
            f.write("DONE")
        print("[注册] 已写入注册完成信号")


def main():
    """主函数"""
    custom_name = sys.argv[1] if len(sys.argv) > 1 else None
    face_reg = GuidedFaceRegistration(custom_name=custom_name)
    face_reg.run_guided_registration()


if __name__ == "__main__":
    main()