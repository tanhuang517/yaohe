#!/bin/bash
export DISPLAY=:0
export XAUTHORITY=/var/run/lightdm/root/:0
export QT_QPA_PLATFORM=xcb

# 1. 启动 MQTT 文件监听（微信小程序通信）
python3 /yaohe/mqtt_file_watcher.py &

# 2. 启动地平线音频（唤醒词 + ASR）
ros2 launch hobot_audio hobot_audio.launch.py &

# 3. 启动唤醒词监听
cd /yaohe/voice
python3 wakeup_listener.py &

# 4. 启动 GUI
cd /yaohe/Gui
python3 main.py
