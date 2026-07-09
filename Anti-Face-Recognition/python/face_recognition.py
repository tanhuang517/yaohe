import os
import sys
import cv2
import numpy as np
import pickle
import time
import subprocess
from PIL import Image, ImageDraw, ImageFont

# 导入现有模块
from utils.load_lib import FaceLiveness, FaceEmbedding

AUDIO_DEVICE = "plughw:1,0"


def load_registered_faces(filepath="registered_faces.pkl"):
    """从文件加载已注册的人脸数据"""
    if os.path.exists(filepath):
        try:
            with open(filepath, 'rb') as f:
                data = pickle.load(f)
            print(f"[INFO] 已加载 {len(data)} 个注册人脸: {list(data.keys())}")
            return data
        except Exception as e:
            print(f"[WARNING] 加载人脸数据失败: {e}")
            return {}
    else:
        print("[WARNING] 未找到已注册人脸数据库文件")
        print("[提示] 请先使用 face_register.py 注册人脸")
        return {}


def compute_similarity(feat1: np.ndarray, feat2) -> float:
    """计算两个人脸特征之间的相似度"""
    # 如果 feat2 是列表，转换为 numpy 数组
    if isinstance(feat2, list):
        feat2 = np.array(feat2)

    feat1 = feat1.ravel()
    feat2 = feat2.ravel()

    # 余弦相似度
    similarity = np.dot(feat1, feat2) / (np.linalg.norm(feat1) * np.linalg.norm(feat2))
    return float(similarity)


class GuidedFaceRecognition:
    def __init__(self):
        self.face_liveness = FaceLiveness()

        model_path = "/yaohe/Anti-Face-Recognition/weights/mobilenetv3_small_mcp.bin"
        self.recognizer = FaceEmbedding(model_path)

        pkl_path = "/yaohe/Anti-Face-Recognition/python/registered_faces.pkl"
        self.registered_faces = load_registered_faces(pkl_path)

        self.similarity_threshold = 0.70
        self.match_required_frames = 15
        self.consecutive_match_count = 0
        self.last_matched_name = None

    def draw_text_on_frame(self, frame, text, y_pos, color=(0, 255, 0)):
        """在画面居中绘制中文文字"""
        img_pil = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(img_pil)

        font = None
        font_paths = [
            '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
            '/usr/share/fonts/truetype/arphic/ukai.ttc',
            '/usr/share/fonts/truetype/arphic/uming.ttc',
            '/usr/share/fonts/truetype/freefont/FreeSans.ttf',
        ]
        for fp in font_paths:
            if os.path.exists(fp):
                font = ImageFont.truetype(fp, 24)
                break
        if font is None:
            font = ImageFont.load_default()

        frame_w = frame.shape[1]
        bbox = draw.textbbox((0, 0), text, font=font)
        text_w = bbox[2] - bbox[0]
        text_x = (frame_w - text_w) // 2

        draw.rectangle(
            [text_x - 10, y_pos - 20, text_x + text_w + 10, y_pos + 10],
            fill=(0, 0, 0, 150)
        )
        draw.text((text_x, y_pos - 18), text, font=font, fill=color)
        return cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)

    def write_result(self, user_id):
        """将识别结果写入文件"""
        result_path = "/yaohe/Anti-Face-Recognition/python/recognition_result.txt"
        with open(result_path, 'w', encoding='utf-8') as f:
            f.write(user_id)

    def write_cancelled(self):
        """用户主动取消，写入特殊标记"""
        result_path = "/yaohe/Anti-Face-Recognition/python/recognition_result.txt"
        with open(result_path, 'w', encoding='utf-8') as f:
            f.write("__CANCELLED__")

    def run_guided_recognition(self, camera_id=0):
        print("人脸识别系统")
        print("请正对摄像头...")
        print("按 'q' 键或点击停止按钮退出")

        subprocess.Popen(["aplay", "-D", AUDIO_DEVICE, "-q",
                          "/yaohe/Anti-Face-Recognition/python/look_camera.wav"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        self.stop_flag = False
        self.recognized_user = None

        cap = cv2.VideoCapture(camera_id)
        if not cap.isOpened():
            print("无法打开相机")
            return

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        screen_width = 1024
        screen_height = 600

        cv2.namedWindow('Face Recognition', cv2.WND_PROP_FULLSCREEN)
        cv2.setWindowProperty('Face Recognition', cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)

        print(f"屏幕分辨率: {screen_width}x{screen_height}")

        button_width = 120
        button_height = 40
        button_x = screen_width - button_width - 20
        button_y = 20

        def mouse_callback(event, x, y, flags, param):
            if event == cv2.EVENT_LBUTTONDOWN:
                if button_x <= x <= button_x + button_width and button_y <= y <= button_y + button_height:
                    print("\n用户点击停止按钮")
                    self.stop_flag = True

        cv2.setMouseCallback('Face Recognition', mouse_callback)

        # 预热摄像头
        for _ in range(5):
            cap.read()

        while True:
            ret, frame = cap.read()
            if not ret:
                print("无法读取相机画面")
                break

            frame = cv2.flip(frame, 1)

            try:
                detected_faces = self.face_liveness.detect_from_frame(frame)
            except Exception as e:
                print(f"\r[错误] 检测出错: {e}", end='')
                self.consecutive_match_count = 0
                continue

            if detected_faces:
                # 选置信度最高的真人脸
                real_faces = [f for f in detected_faces if f['is_real']]
                if real_faces:
                    face = max(real_faces, key=lambda x: x['confidence'])

                    if face['confidence'] >= 0.5:
                        try:
                            landmarks = np.array(face['landmarks'], dtype=np.float32)
                            embedding = self.recognizer.get_embedding(frame, landmarks)

                            best_name = None
                            best_sim = 0.0
                            for name, reg_emb in self.registered_faces.items():
                                sim = compute_similarity(embedding, reg_emb)
                                if sim > best_sim:
                                    best_sim = sim
                                    best_name = name

                            if best_name and best_sim > self.similarity_threshold:
                                if best_name == self.last_matched_name:
                                    self.consecutive_match_count += 1
                                else:
                                    self.last_matched_name = best_name
                                    self.consecutive_match_count = 1

                                status = f"已识别: {best_name} ({self.consecutive_match_count}/{self.match_required_frames})"
                                print(f"\r[状态] {status}", end='')
                                frame = self.draw_text_on_frame(frame, status, 30)

                                if self.consecutive_match_count >= self.match_required_frames:
                                    print(f"\n识别成功: {best_name}")
                                    self.recognized_user = best_name
                                    self.write_result(best_name)

                                    # 显示成功提示
                                    frame = self.draw_text_on_frame(
                                        frame, f"识别成功: {best_name}", 30, (0, 255, 0))
                            else:
                                self.consecutive_match_count = 0
                                self.last_matched_name = None
                                print(f"\r[状态] 未匹配到注册用户", end='')
                                frame = self.draw_text_on_frame(
                                    frame, "未匹配到注册用户", 30, (0, 0, 255))
                        except Exception:
                            self.consecutive_match_count = 0
                            self.last_matched_name = None
                    else:
                        self.consecutive_match_count = 0
                else:
                    self.consecutive_match_count = 0
                    print(f"\r[状态] 请使用真实人脸", end='')
                    frame = self.draw_text_on_frame(frame, "请使用真实人脸", 30, (0, 0, 255))
            else:
                self.consecutive_match_count = 0
                print(f"\r[状态] 未检测到人脸", end='')
                frame = self.draw_text_on_frame(frame, "未检测到人脸", 30, (0, 255, 255))

            # 缩放并居中显示
            frame_h, frame_w = frame.shape[:2]
            scale_w = screen_width / frame_w
            scale_h = screen_height / frame_h
            scale = min(scale_w, scale_h)
            new_w = int(frame_w * scale)
            new_h = int(frame_h * scale)

            scaled_frame = cv2.resize(frame, (new_w, new_h))
            full_screen = np.zeros((screen_height, screen_width, 3), dtype=np.uint8)
            full_screen[:] = (250, 247, 224)

            x_offset = (screen_width - new_w) // 2
            y_offset = (screen_height - new_h) // 2
            full_screen[y_offset:y_offset+new_h, x_offset:x_offset+new_w] = scaled_frame

            # 停止按钮
            cv2.rectangle(full_screen, (button_x, button_y),
                         (button_x + button_width, button_y + button_height),
                         (0, 0, 255), -1)
            cv2.rectangle(full_screen, (button_x, button_y),
                         (button_x + button_width, button_y + button_height),
                         (255, 255, 255), 2)

            # 按钮文字
            full_screen_pil = Image.fromarray(cv2.cvtColor(full_screen, cv2.COLOR_BGR2RGB))
            draw = ImageDraw.Draw(full_screen_pil)
            font = None
            for fp in ['/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
                        '/usr/share/fonts/truetype/arphic/ukai.ttc',
                        '/usr/share/fonts/truetype/freefont/FreeSans.ttf']:
                if os.path.exists(fp):
                    font = ImageFont.truetype(fp, 20)
                    break
            if font is None:
                font = ImageFont.load_default()

            text = "停止"
            bbox = draw.textbbox((0, 0), text, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            tx = button_x + (button_width - tw) // 2
            ty = button_y + (button_height - th) // 2
            draw.text((tx, ty), text, font=font, fill=(255, 255, 255))
            full_screen = cv2.cvtColor(np.array(full_screen_pil), cv2.COLOR_RGB2BGR)

            cv2.imshow('Face Recognition', full_screen)

            if self.recognized_user:
                time.sleep(1.5)
                break

            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("\n用户退出")
                self.write_cancelled()
                break

            if self.stop_flag:
                print("\n用户点击停止按钮")
                self.write_cancelled()
                break

        cap.release()
        cv2.destroyAllWindows()


def main():
    face_rec = GuidedFaceRecognition()
    face_rec.run_guided_recognition()


if __name__ == "__main__":
    main()
