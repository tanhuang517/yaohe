#!/usr/bin/env python3
"""
舵机转速控制示例
仅支持持续旋转控制：正转 / 反转 / 停止
"""

import sys
import signal
import Hobot.GPIO as GPIO
import time

# ==================== 配置 ====================
OUTPUT_PIN = 33
PWM_FREQUENCY = 50  # 50Hz，周期 20ms

# 占空比（对应不同转速，可按实际舵机特性调整）
DUTY_STOP = 7.5       # 停止
DUTY_FORWARD = 6.5    # 正转
DUTY_BACKWARD = 8.5   # 反转


class ServoSpeedController:
    """仅控制舵机转速（方向+速度），不做定位"""

    def __init__(self, pin=OUTPUT_PIN, frequency=PWM_FREQUENCY):
        self.pin = pin
        self.frequency = frequency
        self.pwm = None
        self._running = False

        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BOARD)

    def start(self):
        """启动 PWM"""
        GPIO.cleanup()  # 释放可能被占用的通道
        GPIO.setmode(GPIO.BOARD)
        GPIO.setwarnings(False)
        self.pwm = GPIO.PWM(self.pin, self.frequency)
        self.pwm.ChangeDutyCycle(DUTY_STOP)
        self.pwm.start(DUTY_STOP)
        self._running = True
        print(f"[舵机] 启动, 频率={self.frequency}Hz, 当前=停止")

    def set_duty(self, duty: float):
        """设置占空比，控制转速/方向"""
        if not self._running:
            print("[舵机] 未启动，请先调用 start()")
            return
        self.pwm.ChangeDutyCycle(duty)
        print(f"[舵机] 占空比 → {duty}%")

    def forward(self, duty=None):
        """正转"""
        self.set_duty(duty if duty is not None else DUTY_FORWARD)

    def backward(self, duty=None):
        """反转"""
        self.set_duty(duty if duty is not None else DUTY_BACKWARD)

    def stop(self):
        """停止"""
        self.set_duty(DUTY_STOP)

    def rotate(self, duty: float, duration: float):
        """以指定占空比旋转一段时间后停止"""
        self.set_duty(duty)
        time.sleep(duration)
        self.stop()

    def shutdown(self):
        """关闭 PWM，释放 GPIO"""
        if self.pwm:
            self.pwm.stop()
        GPIO.cleanup()
        self._running = False
        print("[舵机] 已关闭")


# ==================== 主程序 ====================

def signal_handler(sig, frame):
    print("\n[退出] 收到终止信号")
    raise SystemExit


if __name__ == '__main__':
    signal.signal(signal.SIGINT, signal_handler)

    servo = ServoSpeedController()

    try:
        servo.start()

        print("\n可用命令:")
        print("  f       — 正转")
        print("  b       — 反转")
        print("  s       — 停止")
        print("  d<数值>  — 设置占空比（如 d7.0）")
        print("  r<数值>  — 旋转指定秒数后停止（如 r2.0）")
        print("  q       — 退出")
        print("-" * 40)

        while True:
            cmd = input("> ").strip().lower()
            if not cmd:
                continue

            if cmd == 'q':
                break
            elif cmd == 'f':
                servo.forward()
            elif cmd == 'b':
                servo.backward()
            elif cmd == 's':
                servo.stop()
            elif cmd.startswith('d'):
                try:
                    duty = float(cmd[1:])
                    servo.set_duty(duty)
                except ValueError:
                    print("格式: d<数字>  例如 d7.0")
            elif cmd.startswith('r'):
                try:
                    sec = float(cmd[1:])
                    print(f"正转 {sec} 秒...")
                    servo.rotate(DUTY_FORWARD, sec)
                except ValueError:
                    print("格式: r<秒数>  例如 r2.0")
            else:
                print("未知命令")

    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        servo.shutdown()
