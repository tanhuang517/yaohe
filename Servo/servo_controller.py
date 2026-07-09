#!/usr/bin/env python3

################################################################################
# Copyright (c) 2024,D-Robotics.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
################################################################################

import sys
import signal
import os
import Hobot.GPIO as GPIO
import time

class ServoController:
    def __init__(self):
        # PWM配置
        self.output_pin = 33
        self.pwm_frequency = 50  # 50Hz，周期20ms
        
        # 舵机控制参数
        self.duty_cycle_forward = 6.5   # 正转占空比
        self.duty_cycle_backward = 8.5  # 反转占空比
        self.duty_cycle_stop = 7.5      # 停止占空比
        
        # 药仓配置
        self.total_bins = 12             # 总药仓数
        self.rotation_times = {
            1: 0.300,
            2: 0.737,
            3: 1.013,
            4: 1.315,
            5: 1.705,
            6: 2.174,
        }  # 旋转n仓的总时间(秒)
        self.default_per_bin = 0.394    # >=7仓时每仓0.394s
        
        # 状态
        self.state_file = "/yaohe/Servo/current_bin.txt"
        self.current_bin = self._load_current_bin()
        self.pwm = None
        
        # GPIO初始化
        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BOARD)
        
    def start(self):
        """启动PWM控制器"""
        self.pwm = GPIO.PWM(self.output_pin, self.pwm_frequency)
        # 先设置占空比再启动，与示例代码保持一致
        self.pwm.ChangeDutyCycle(self.duty_cycle_stop)
        self.pwm.start(self.duty_cycle_stop)
        print(f"舵机控制器启动，当前药仓: {self.current_bin}")
        
    def stop(self):
        """停止PWM输出"""
        if self.pwm:
            self.pwm.ChangeDutyCycle(self.duty_cycle_stop)
            time.sleep(0.1)  # 等待舵机停稳
            self.pwm.stop()
            GPIO.cleanup()
            print("舵机控制器已停止")
        
    def _calculate_rotation(self, target_bin):
        """
        计算旋转方案：最短路径和旋转时间
        
        返回: (direction, rotation_time)
        direction: 1=正转, -1=反转, 0=无需旋转
        rotation_time: 需要旋转的时间(秒)
        """
        if target_bin < 1 or target_bin > self.total_bins:
            raise ValueError(f"目标药仓号必须在1~{self.total_bins}之间")
            
        if target_bin == self.current_bin:
            return (0, 0.0)
        
        # 计算顺时针和逆时针需要旋转的药仓数
        bins_clockwise = (target_bin - self.current_bin) % self.total_bins
        bins_counterclockwise = (self.current_bin - target_bin) % self.total_bins
        
        # 选择最短路径
        if bins_clockwise <= bins_counterclockwise:
            direction = 1  # 正转(顺时针)
            bins_to_rotate = bins_clockwise
        else:
            direction = -1  # 反转(逆时针)
            bins_to_rotate = bins_counterclockwise
            
        # 查表获取总旋转时间
        rotation_time = self.rotation_times.get(bins_to_rotate,
                                               bins_to_rotate * self.default_per_bin)
        
        return (direction, rotation_time)
    
    def _load_current_bin(self):
        """从文件读取上次记录的药仓号"""
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, 'r') as f:
                    content = f.read().strip()
                    bin_num = int(content)
                    if 1 <= bin_num <= self.total_bins:
                        return bin_num
            except (ValueError, IOError):
                pass
        return 1  # 文件不存在或无效时默认从1号仓开始

    def _save_current_bin(self):
        """将当前药仓号写入文件"""
        try:
            with open(self.state_file, 'w') as f:
                f.write(str(self.current_bin))
        except IOError as e:
            print(f"保存药仓状态失败: {e}")

    def rotate_to_bin(self, target_bin):
        """
        旋转到指定药仓
        
        参数:
            target_bin: 目标药仓号(1~total_bins)
        
        返回:
            bool: 是否成功
        """
        if not self.pwm:
            print("错误：舵机控制器未启动")
            return False
            
        try:
            direction, rotation_time = self._calculate_rotation(target_bin)
            
            if direction == 0:
                print(f"已经在目标药仓 {target_bin}")
                return True
                
            # 设置旋转方向
            if direction == 1:
                print(f"正转: 从药仓 {self.current_bin} → {target_bin}")
                self.pwm.ChangeDutyCycle(self.duty_cycle_forward)
            else:
                print(f"反转: 从药仓 {self.current_bin} → {target_bin}")
                self.pwm.ChangeDutyCycle(self.duty_cycle_backward)
            
            # 旋转指定时间
            time.sleep(rotation_time)
            
            # 停止舵机
            self.pwm.ChangeDutyCycle(self.duty_cycle_stop)
            time.sleep(0.1)  # 确保停稳
            
            # 更新当前药仓位置
            self.current_bin = target_bin
            self._save_current_bin()
            print(f"已到达药仓 {self.current_bin}")
            
            return True
            
        except Exception as e:
            print(f"旋转失败: {e}")
            return False
            
    def get_current_bin(self):
        """获取当前药仓号"""
        return self.current_bin
        
    def set_current_bin(self, bin_num):
        """设置当前药仓号(用于校准)"""
        if bin_num >= 1 and bin_num <= self.total_bins:
            self.current_bin = bin_num
            self._save_current_bin()
            print(f"已校准当前药仓为: {self.current_bin}")
            return True
        return False

def signal_handler(signal, frame):
    """信号处理函数"""
    print("\n收到退出信号，正在停止...")
    servo.stop()
    sys.exit(0)

if __name__ == '__main__':
    # 注册信号处理
    signal.signal(signal.SIGINT, signal_handler)
    
    # 创建舵机控制器
    servo = ServoController()
    
    try:
        # 启动舵机
        servo.start()
        
        # 主循环
        while True:
            try:
                target_bin = int(input(f"\n请输入目标药仓号(1~{servo.total_bins}，输入0退出): "))
                if target_bin == 0:
                    break
                servo.rotate_to_bin(target_bin)
            except ValueError:
                print("请输入有效的数字")
                
    finally:
        # 清理资源
        servo.stop()
