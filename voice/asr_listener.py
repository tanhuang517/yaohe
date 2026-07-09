#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ASR 监听节点
启动后监听 /audio_asr，收到第一句非空结果后打印并退出
由 wakeup_listener.py 在唤醒后启动
用法: python3 asr_listener.py
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class ASRListener(Node):
    def __init__(self):
        super().__init__("asr_listener")

        self.sub_asr = self.create_subscription(
            String, "/audio_asr", self._on_asr, 10)

        self._done = False
        self.get_logger().info("ASR 节点已启动，等待语音...")

    def _on_asr(self, msg: String):
        text = msg.data.strip()
        if text:
            with open("/yaohe/voice/asr_result.txt", "w", encoding="utf-8") as f:
                f.write(text)
            print(text, flush=True)
            self._done = True

    @property
    def done(self):
        return self._done


def main():
    rclpy.init()
    node = ASRListener()
    executor = rclpy.executors.SingleThreadedExecutor()
    executor.add_node(node)
    try:
        while rclpy.ok() and not node.done:
            executor.spin_once(timeout_sec=0.1)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
