#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
唤醒词监听节点
检测到唤醒词后启动 state_machine.py 进行完整的多轮对话流程。
再次检测到唤醒词会中断当前对话并开始新对话。

用法: python3 wakeup_listener.py
"""

import subprocess
import sys

import rclpy
from rclpy.node import Node
from audio_msg.msg import SmartAudioData, SmartAudioFrameType, AudioEventType

VAD_RECORDER = "/yaohe/voice/vad_recorder.py"
STATE_MACHINE = "/yaohe/voice/state_machine.py"
HELLO_WAV = "/yaohe/voice/hello.wav"
AUDIO_DEVICE = "plughw:1,0"


class WakeupListener(Node):
    def __init__(self):
        super().__init__("wakeup_listener")

        self.sub = self.create_subscription(
            SmartAudioData, "/audio_smart", self._on_smart_audio, 10)

        self._procs = []  # 子进程列表

        self.get_logger().info("唤醒监听节点已启动，等待唤醒词...")

    def _on_smart_audio(self, msg: SmartAudioData):
        frame_type = msg.frame_type.value
        event_val = msg.event_type.value

        if frame_type == SmartAudioFrameType.SMART_AUDIO_TYPE_EVENT:
            if event_val in (AudioEventType.EVENT_WKPNORMAL,
                             AudioEventType.EVENT_WKPONESHOT):
                self.get_logger().warn(">>> 检测到唤醒词 <<<")
                self._on_wakeup()
            elif event_val == AudioEventType.EVENT_VADBEGIN:
                pass
            elif event_val == AudioEventType.EVENT_VADEND:
                pass

        if frame_type == SmartAudioFrameType.SMART_AUDIO_TYPE_CMD_WORD:
            self.get_logger().info(f"识别到命令词: {msg.cmd_word}")
            self._on_command(msg.cmd_word)

    # ========== 业务逻辑 ==========

    def _on_wakeup(self):
        """唤醒后播报应答音，启动对话状态机子进程"""
        # 用 USB 声卡播放唤醒应答音
        self._play(HELLO_WAV)

        # 干掉上一次的子进程（如果有）
        for p in self._procs:
            if p.poll() is None:  # 仍在运行
                self.get_logger().info("终止上一次对话...")
                p.kill()
                p.wait()
        self._procs.clear()

        # 启动状态机进行完整对话
        self.get_logger().info("启动对话状态机...")
        self._procs.append(subprocess.Popen(
            [sys.executable, STATE_MACHINE]))

    def _on_command(self, cmd_word: str):
        print(f"[自定义逻辑] 命令词={cmd_word}")

    @staticmethod
    def _play(wav_path: str):
        """用 USB 声卡后台播放 WAV 文件"""
        try:
            result = subprocess.run(
                ["aplay", "-D", AUDIO_DEVICE, "-q", wav_path],
                capture_output=True,
                timeout=5,
            )
            if result.returncode != 0:
                err = result.stderr.decode().strip()
                print(f"[WakeupListener] aplay 失败 code={result.returncode}: {err}", flush=True)
        except FileNotFoundError:
            print(f"[WakeupListener] aplay 未找到，无法播放: {wav_path}", flush=True)
        except subprocess.TimeoutExpired:
            print(f"[WakeupListener] aplay 超时: {wav_path}", flush=True)
        except Exception as e:
            print(f"[WakeupListener] 播放异常 ({wav_path}): {e}", flush=True)


def main():
    rclpy.init()
    node = WakeupListener()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
