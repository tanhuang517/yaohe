# Smart Pill Box Robot

An intelligent medication management robot integrating voice dialogue, face recognition, autonomous navigation, and automatic pill dispensing.

## Modules

### 1. Voice Interaction (`voice/`)
- **Wake word detection**: Based on Horizon Robotics audio SDK, subscribes to ROS2 `/audio_smart` topic. Triggers on wake word and launches dialogue state machine.
- **ASR**: Subscribes to `/audio_asr` topic for real-time speech-to-text via ROS2.
- **TTS**: iFlytek WebSocket API for text-to-speech synthesis with HMAC-SHA256 authentication.
- **Dialogue**: Qwen-Turbo LLM (via DashScope API) for intent recognition across 6 categories: user registration, user deletion, medicine storage, medication scheduling, pill dispensing, and casual chat. Supports multi-turn slot filling.
- **State Machine**: Orchestrates LISTENING → THINKING → SPEAKING → EXECUTING → QUIT lifecycle.

### 2. Face Recognition (`Anti-Face-Recognition/`)
- **Models**: YOLOv8n-Face (detection), Anti-Face (liveness), MobileNetV3-Small (512-dim embedding via BPU).
- **Registration**: Camera-based guided registration with real-time position feedback. Extracts and stores face embeddings in `registered_faces.pkl` after 15 consecutive valid frames.
- **Recognition**: Real-time anti-spoofing detection. Requires 15 consecutive frames matching a registered user (cosine similarity > 0.70) to confirm identity.

### 3. GUI (`Gui/`)
- PyQt-based touchscreen interface for user registration, medicine management, medication plan scheduling, and pill dispensing progress display.
- Communicates with voice and face modules via `share_task.json`.

### 4. OCR (`PaddleOCR_V5/`)
- PP-OCRv5 mobile models for medicine label text detection and recognition.
- Deployed on Horizon BPU for on-device inference.

### 5. Servo Control (`Servo/`)
- Controls servo motors for precise pill dispensing from 12 medicine bins.
- Tracks current bin position via `current_bin.txt`.

### 6. Navigation (`navigation/`)
- ROS2 Nav2 stack with Cartographer SLAM for autonomous indoor navigation.
- EKF-based odometry fusion with 2D LIDAR.

### 7. WeChat Mini Program (`Wechat_miniAPP/`)
- Mobile companion app via MQTT for remote monitoring, medication reminders, and device control.
- CloudBase backend with cloud functions.

## System Architecture

```
Voice Wake-up → ASR → LLM Intent → Task JSON → GUI → Servo/Hardware
Face Recognition → User Identity ──────────────────────┘
OCR → Medicine Info ───────────────────────────────────┘
Navigation → Autonomous Movement ──────────────────────┘
```

## Startup

```bash
bash run.sh
```
