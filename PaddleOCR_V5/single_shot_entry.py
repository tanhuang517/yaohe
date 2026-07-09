"""
流式识别入库模式
摄像头持续采集 → 每帧 OCR 推理 → 连续 N 帧结果一致即判定稳定 → AI 修正药名 → 查询药品信息 → 入库
超时自动退出。
完全的独立程序，不依赖 main_qwen.py。
"""
import sys
import os
import time
import json
import subprocess
import numpy as np
import cv2
import pyclipper
import bpu_infer_lib
import collections
from collections import deque
from PIL import Image, ImageDraw, ImageFont

import dashscope
dashscope.api_key = "sk-ab96b9fb76484cab8dab70b7f90e4d58"

sys.path.insert(0, '/yaohe/Servo')
from servo_controller import ServoController

# ==================== 配置 ====================
DET_MODEL_PATH = '/yaohe/PaddleOCR_V5/model/PP-OCRv5_mobile_det-deploy_640x640_nv12.bin'
REC_MODEL_PATH = '/yaohe/PaddleOCR_V5/model/PP-OCRv5_mobile_rec-deploy_48x320_rgb.bin'
OUTPUT_FOLDER = 'output'
CAMERA_ID = 0
STABILITY_FRAMES = 5        # 连续多少帧结果一致即判定稳定
TIMEOUT_SECONDS = 15        # 最长等待时间（秒）
DETECT_EVERY_N = 1          # 每 N 帧检测一次，1=每帧都检测
TEMP_IMG_PATH = '/tmp/stream_ocr.jpg'  # 检测模型临时文件路径
AUDIO_DEVICE = "plughw:1,0"

# OCR 字符集 —— 从 charset.txt 加载
def _load_alphabet(charset_path=None):
    if charset_path is None:
        charset_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'charset.txt')
    with open(charset_path, 'r', encoding='utf-8') as f:
        chars = [line.rstrip('\n') for line in f if line.rstrip('\n')]
    return ''.join(chars)

ALPHABET = _load_alphabet()


# ==================== DetectionModel ====================

class DetectionModel:
    def __init__(self, model_path, threshold=0.5, ratio_prime=2.7, input_size=(640, 640)):
        self.model = bpu_infer_lib.Infer(False)
        if not self.model.load_model(model_path):
            raise RuntimeError(f"Failed to load model from '{model_path}'.")
        self.threshold = threshold
        self.ratio_prime = ratio_prime
        self.input_size = input_size

    def predict(self, img, img_path, min_area=500):
        img_shape = img.shape[:2]
        self.model.read_img_to_nv12(img_path, 0)
        self.model.forward()
        preds = self.model.get_infer_res_np_float32(0).reshape(1, *self.input_size)
        preds = np.where(preds > self.threshold, 255, 0).astype(np.uint8).squeeze()
        preds = cv2.resize(preds, (img_shape[1], img_shape[0]))
        contours, _ = cv2.findContours(preds, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        dilated_polys = self._dilate_contours(contours)
        boxes_list = self._get_bounding_boxes(dilated_polys, min_area)
        return dilated_polys, boxes_list

    def _dilate_contours(self, contours):
        dilated_polys = []
        for poly in contours:
            poly = poly[:, 0, :]
            arc_length = cv2.arcLength(poly, True)
            if arc_length == 0:
                continue
            D_prime = (cv2.contourArea(poly) * self.ratio_prime / arc_length)
            pco = pyclipper.PyclipperOffset()
            pco.AddPath(poly, pyclipper.JT_ROUND, pyclipper.ET_CLOSEDPOLYGON)
            dilated_poly = np.array(pco.Execute(D_prime))
            if dilated_poly.size == 0 or dilated_poly.dtype != np.int_ or len(dilated_poly) != 1:
                continue
            dilated_polys.append(dilated_poly)
        return dilated_polys

    def _get_bounding_boxes(self, dilated_polys, min_area):
        boxes_list = []
        for cnt in dilated_polys:
            if cv2.contourArea(cnt) < min_area:
                continue
            rect = cv2.minAreaRect(cnt)
            box = cv2.boxPoints(rect).astype(np.int_)
            boxes_list.append(box)
        return boxes_list


# ==================== strLabelConverter ====================

class strLabelConverter:
    def __init__(self, alphabet, ignore_case=False):
        self._ignore_case = ignore_case
        if self._ignore_case:
            alphabet = alphabet.lower()
        self.alphabet = alphabet + '-'
        self.dict = {}
        for i, char in enumerate(alphabet):
            self.dict[char] = i + 1

    def encode(self, text):
        if isinstance(text, str):
            text = [
                self.dict[char.lower() if self._ignore_case else char]
                for char in text
            ]
            length = [len(text)]
        elif isinstance(text, collections.Iterable):
            length = [len(s) for s in text]
            text = ''.join(text)
            text, _ = self.encode(text)
        return np.array(text, dtype=np.int32), np.array(length, dtype=np.int32)

    def decode(self, t, length, raw=False):
        if len(length) == 1:
            length = length[0]
            assert len(t) == length, f"text with length: {len(t)} does not match declared length: {length}"
            if raw:
                return ''.join([self.alphabet[i - 1] for i in t])
            else:
                char_list = []
                for i in range(length):
                    if t[i] != 0 and (not (i > 0 and t[i - 1] == t[i])):
                        char_list.append(self.alphabet[t[i] - 1])
                return ''.join(char_list)
        else:
            assert len(t) == length.sum(), f"texts with length: {len(t)} do not match declared length: {length.sum()}"
            texts = []
            index = 0
            for i in range(length.size):
                l = length[i]
                texts.append(
                    self.decode(
                        t[index:index + l], np.array([l]), raw=raw))
                index += l
            return texts


# ==================== rec_model ====================

class rec_model:
    def __init__(self, model_path, converter, input_size=(48, 320), output_size=(40, 18385)):
        self.model = bpu_infer_lib.Infer(False)
        if not self.model.load_model(model_path):
            raise RuntimeError(f"Failed to load model from '{model_path}'.")
        self.converter = converter
        self.output_size = output_size
        self.input_size = input_size

    def predict_float(self, img):
        image_resized = cv2.resize(img, dsize=(self.input_size[1], self.input_size[0]))
        image_resized = (image_resized / 255.0).astype(np.float32)
        input_image = np.zeros((image_resized.shape[0], image_resized.shape[1], 3), dtype=np.float32)
        input_image[:image_resized.shape[0], :image_resized.shape[1], :] = image_resized
        input_image = image_resized[:, :, [2, 1, 0]]  # bgr->rgb
        input_image = input_image[None].transpose(0, 3, 1, 2)  # NHWC -> NCHW
        self.model.read_numpy_arr_float32(input_image, 0)
        self.model.forward(more=True)
        preds = self.model.get_infer_res_np_float32(0).reshape(1, *self.output_size)
        print("shape:", preds.shape)
        preds = np.transpose(preds, (1, 0, 2))
        preds = np.argmax(preds, axis=2)
        preds = preds.transpose(1, 0).reshape(-1)
        preds_size = np.array([preds.size], dtype=np.int32)
        raw_pred = self.converter.decode(np.array(preds), np.array(preds_size), raw=True)
        sim_pred = self.converter.decode(np.array(preds), np.array(preds_size), raw=False)
        return raw_pred, sim_pred


# ==================== 工具函数 ====================

def crop_and_rotate_image(img, box):
    """使用边界框坐标裁剪图像并旋转摆正"""
    rect = cv2.minAreaRect(box)
    box = cv2.boxPoints(rect).astype(np.intp)
    width = int(rect[1][0])
    height = int(rect[1][1])
    angle = rect[2]
    src_pts = box.astype("float32")
    dst_pts = np.array([[0, height - 1],
                        [0, 0],
                        [width - 1, 0],
                        [width - 1, height - 1]],
                       dtype="float32")
    M = cv2.getPerspectiveTransform(src_pts, dst_pts)
    warped = cv2.warpPerspective(img, M, (width, height))
    if angle >= 45:
        rotated = cv2.rotate(warped, cv2.ROTATE_90_CLOCKWISE)
    else:
        rotated = warped
    print("width:", rotated.shape[1], "height:", rotated.shape[0])
    return rotated


def draw_text_on_image(img, texts, boxes, font_scale=0.7, color=(0, 0, 0), font_thickness=3):
    """根据边界框在白色图像上绘制识别的文本"""
    img_pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(img_pil)
    try:
        font_paths = ['PaddleOCR_V5/font/OPPOSans M.ttf']
        font = None
        for font_path in font_paths:
            try:
                font_size = int(font_scale * 40)
                font = ImageFont.truetype(font_path, font_size)
                break
            except Exception:
                continue
        if font is None:
            font = ImageFont.load_default()
    except Exception:
        font = ImageFont.load_default()
    for text, box in zip(texts, boxes):
        center_x = int((box[0][0] + box[2][0]) / 2)
        center_y = int((box[0][1] + box[2][1]) / 2)
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        text_x = center_x - text_width // 2
        text_y = center_y - text_height // 2
        draw.text((text_x, text_y), text, font=font, fill=color)
    img = cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
    return img


def find_largest_box(boxes_list):
    """从边界框列表中找到面积最大的框"""
    if not boxes_list:
        return None
    max_area = 0
    largest_box = None
    for box in boxes_list:
        x, y, w, h = cv2.boundingRect(box)
        area = w * h
        if area > max_area:
            max_area = area
            largest_box = box
    print(f"共检测到 {len(boxes_list)} 个文字区域，最大区域面积: {max_area}")
    return largest_box


def save_medicine_to_json(medicine_name, medicine_info, json_path='/yaohe/medicine_info.json'):
    """保存药名和药的信息到JSON文件"""
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        for bin_item in data['bins']:
            if bin_item['medicine'] is None:
                medicine_data = {
                    "name": medicine_name,
                    "usage": medicine_info.get("usage", "未提供"),
                    "efficacy": medicine_info.get("efficacy", "未提供"),
                    "side_effects": medicine_info.get("side_effects", "未提供"),
                    "contraindications": medicine_info.get("contraindications", "未提供")
                }
                bin_item['medicine'] = medicine_data
                with open(json_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=4)
                print(f"已保存到 bin_id {bin_item['bin_id']}: {medicine_name}")
                print(f"  用法: {medicine_data['usage']}")
                print(f"  疗效: {medicine_data['efficacy']}")
                print(f"  副作用: {medicine_data['side_effects']}")
                print(f"  禁忌: {medicine_data['contraindications']}")
                return bin_item['bin_id']
        print("警告：所有药箱格子都已存满")
        return None
    except Exception as e:
        print(f"保存药信息失败: {e}")
        return None


def correct_medicine_name(ocr_text):
    """使用AI修正OCR识别的药名"""
    from dashscope import Generation
    response = Generation.call(
        model='qwen-turbo',
        messages=[
            {
                'role': 'system',
                'content': '你是一个药品名称识别专家。你的任务是修正OCR识别可能出错的药名。请根据输入的文本，判断它是否是一个正确的药品名称。如果是正确的药名，直接返回；如果可能是OCR识别错误，请返回最可能的正确药品名称。只返回药名本身，不要有任何其他解释或说明。'
            },
            {
                'role': 'user',
                'content': f'OCR识别到的文本是："{ocr_text}"。请判断这是否是正确的药名，如果是错误请修正。只返回药名，不要其他内容。'
            }
        ],
        result_format='message'
    )
    if response.status_code == 200:
        corrected_name = response.output.choices[0].message.content.strip()
        corrected_name = corrected_name.replace('"', '').replace("'", '').strip()
        if corrected_name != ocr_text:
            print(f"药名已修正: '{ocr_text}' -> '{corrected_name}'")
        else:
            print(f"药名识别正确: '{corrected_name}'")
        return corrected_name
    else:
        print(f"AI修正失败，使用原始识别结果: '{ocr_text}'")
        return ocr_text


def ask_medical_question(question):
    """医疗问答函数，返回结构化的药品信息"""
    from dashscope import Generation
    response = Generation.call(
        model='qwen-turbo',
        messages=[
            {
                'role': 'system',
                'content': '你是专业的医疗健康助手，回答需要准确、安全。请以JSON格式返回，包含以下字段：usage(用法), efficacy(疗效), side_effects(副作用), contraindications(禁忌)。每个字段用简洁的中文描述。'
            },
            {
                'role': 'user',
                'content': f'请告诉我关于"{question}"的详细信息。'
            }
        ],
        result_format='message'
    )
    if response.status_code == 200:
        content = response.output.choices[0].message.content
        try:
            return json.loads(content)
        except Exception:
            return {"description": content}
    else:
        return {"description": f"错误: {response.message}"}


# ==================== 主流程 ====================

converter = strLabelConverter(ALPHABET)


def _single_frame_ocr(frame, detection_model, recognition_model):
    """对单帧图像执行检测+识别，返回 (ocr_text, largest_box) 或 (None, None)"""
    cv2.imwrite(TEMP_IMG_PATH, frame)
    try:
        _, boxes_list = detection_model.predict(frame, TEMP_IMG_PATH)
    except Exception as e:
        print(f"检测出错: {e}")
        return None, None

    if not boxes_list:
        return None, None

    largest_box = find_largest_box(boxes_list)
    if largest_box is None:
        return None, None

    cropped_img = crop_and_rotate_image(frame, largest_box)
    _, sim_pred = recognition_model.predict_float(cropped_img)
    if not sim_pred or not sim_pred.strip():
        return None, None

    return sim_pred, largest_box


def run(camera_id=CAMERA_ID, stability_frames=STABILITY_FRAMES,
        timeout=TIMEOUT_SECONDS, detect_every_n=DETECT_EVERY_N):
    """流式识别入库主流程。退出码: 0=成功, 1=失败"""
    print(f"[流式识别] 摄像头 {camera_id}，稳定帧数 {stability_frames}，超时 {timeout}s，检测间隔 {detect_every_n}")

    subprocess.Popen(["aplay", "-D", AUDIO_DEVICE, "-q",
                      "/yaohe/PaddleOCR_V5/aim_medicine.wav"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    cap = cv2.VideoCapture(camera_id)
    if not cap.isOpened():
        print("[ERROR] 无法打开摄像头")
        return 1

    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    os.makedirs('data', exist_ok=True)

    print("[初始] 加载模型...")
    detection_model = DetectionModel(DET_MODEL_PATH)
    recognition_model = rec_model(REC_MODEL_PATH, converter)
    print("[初始] 模型加载完成")

    # 摄像头预热
    for _ in range(5):
        cap.read()
        time.sleep(0.1)

    # 流式识别主循环
    result_buffer = deque(maxlen=stability_frames)
    start_time = time.time()
    frame_count = 0
    stable_text = None
    stable_box = None

    print("\n[流式] 开始持续识别，请将药品对准摄像头...")

    while time.time() - start_time < timeout:
        ret, frame = cap.read()
        if not ret:
            print("[WARN] 读取摄像头画面失败")
            time.sleep(0.05)
            continue

        frame_count += 1

        # 跳帧控制
        if frame_count % detect_every_n != 0:
            continue

        # 单帧检测+识别
        ocr_text, largest_box = _single_frame_ocr(frame, detection_model, recognition_model)

        if ocr_text is None:
            # 本帧未检测到文字，重置缓冲区
            tag = "重置" if len(result_buffer) > 0 else "等待"
            print(f"  帧#{frame_count}: 未检测到文字 [{tag}]")
            result_buffer.clear()
            stable_box = None
            continue

        print(f"  帧#{frame_count}: OCR='{ocr_text}' 缓冲区={list(result_buffer)}")

        result_buffer.append(ocr_text)
        stable_box = largest_box

        # 稳定性判定
        if len(result_buffer) == stability_frames and all(
                r == result_buffer[0] for r in result_buffer):
            stable_text = result_buffer[0]
            print(f"\n[稳定] 连续 {stability_frames} 帧识别为 '{stable_text}'，确认成功")
            break

    if stable_text is None:
        elapsed = time.time() - start_time
        print(f"[FAIL] 超时 ({elapsed:.1f}s)，未识别到稳定药品名称")
        cap.release()
        return 1

    # ---- 以下为后处理：AI修正 + 查询 + 入库 ----
    print(f"\n[后处理] OCR稳定结果: '{stable_text}'")

    corrected_name = correct_medicine_name(stable_text)
    medicine_info = ask_medical_question(corrected_name)
    print(f"药品信息: {json.dumps(medicine_info, ensure_ascii=False)}")

    bin_id = save_medicine_to_json(corrected_name, medicine_info)
    if bin_id is None:
        print("[ERROR] 药仓已满，无法入库")
        cap.release()
        return 1

    # 旋转到对应药仓
    print(f"[舵机] 旋转到药仓 {bin_id}...")
    servo = ServoController()
    servo.start()
    servo.rotate_to_bin(bin_id)
    servo.stop()
    print(f"[舵机] 药仓 {bin_id} 已就位")

    # 保存稳定帧的抓拍
    timestamp = time.strftime('%Y%m%d_%H%M%S')
    raw_path = f'data/stream_ocr_{timestamp}.jpg'
    cv2.imwrite(raw_path, frame)
    print(f"稳定帧已保存: {raw_path}")

    result_img = np.ones(frame.shape, dtype=np.uint8) * 255
    result_img = draw_text_on_image(result_img, [corrected_name], [stable_box],
                                    font_scale=5, color=(0, 0, 255), font_thickness=5)
    cv2.imwrite(f'{OUTPUT_FOLDER}/stream_ocr_result.jpg', result_img)

    print(f"[SUCCESS] 已保存 {corrected_name} 到药仓 {bin_id}")
    cap.release()
    return 0


if __name__ == '__main__':
    sys.exit(run())
