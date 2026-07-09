import json
import time
import os
import hashlib
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import paho.mqtt.client as mqtt

MQTT_BROKER = 'a411351f.ala.cn-hangzhou.emqxsl.cn'
MQTT_PORT = 8883
MQTT_USERNAME = 'root'
MQTT_PASSWORD = 'root'
MQTT_TOPIC = '/yaohe/users/update'
MQTT_MISS_TOPIC = '/yaohe/miss/update'
MQTT_MEDICINE_TOPIC = '/yaohe/medicine/update'
MQTT_PLAN_ADD_TOPIC = '/yaohe/plan/add'

FILE_PATH = '/yaohe/medicine_plan.json'
MISS_LOG_PATH = '/yaohe/miss.log'
MEDICINE_INFO_PATH = '/yaohe/medicine_info.json'

client = None
last_file_hash = None
last_miss_hash = None
last_medicine_hash = None


def calculate_file_hash(filepath):
    try:
        with open(filepath, 'rb') as f:
            content = f.read()
            return hashlib.md5(content).hexdigest()
    except Exception as e:
        print(f"计算文件哈希失败: {e}")
        return None


def read_file_data(filepath):
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"读取文件失败: {e}")
        return None


def parse_miss_log(filepath):
    """解析 miss.log 并返回结构化数据"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        records = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            parts = line.split(' | ')
            if len(parts) >= 4:
                time_part = parts[0].split(' [MISS] ')
                if len(time_part) == 2:
                    timestamp = time_part[0].strip()
                    user = time_part[1].strip()
                    medicine = parts[1].strip()
                    plan_time = parts[2].replace('计划', '').strip()
                    reason = parts[3].strip()
                    records.append({
                        'timestamp': timestamp,
                        'user': user,
                        'medicine': medicine,
                        'plan_time': plan_time,
                        'reason': reason
                    })

        return {'miss_records': records, 'count': len(records)}
    except Exception as e:
        print(f"解析 miss.log 失败: {e}")
        return None


def send_miss_data(data):
    """发送遗漏服药数据到 MQTT"""
    global client
    if client and client.is_connected():
        try:
            payload = json.dumps(data, ensure_ascii=False)
            result = client.publish(MQTT_MISS_TOPIC, payload, qos=1, retain=True)
            result.wait_for_publish()
            print(f"遗漏数据发送成功 (共 {data.get('count', 0)} 条): {payload[:100]}...")
            return True
        except Exception as e:
            print(f"发送遗漏数据失败: {e}")
            return False
    else:
        print("MQTT客户端未连接")
        return False


def send_mqtt_data(data):
    global client
    if client and client.is_connected():
        try:
            payload = json.dumps(data, ensure_ascii=False)
            result = client.publish(MQTT_TOPIC, payload, qos=1, retain=True)
            result.wait_for_publish()
            print(f"服药计划数据发送成功: {payload[:100]}...")
            return True
        except Exception as e:
            print(f"发送数据失败: {e}")
            return False
    else:
        print("MQTT客户端未连接")
        return False


def send_medicine_data(data):
    """发送药品库存数据到 MQTT"""
    global client
    if client and client.is_connected():
        try:
            payload = json.dumps(data, ensure_ascii=False)
            result = client.publish(MQTT_MEDICINE_TOPIC, payload, qos=1, retain=True)
            result.wait_for_publish()
            print(f"药品库存数据发送成功: {payload[:100]}...")
            return True
        except Exception as e:
            print(f"发送药品库存数据失败: {e}")
            return False
    else:
        print("MQTT客户端未连接")
        return False


def on_mqtt_connect(client, userdata, flags, reason_code, properties):
    print(f"MQTT连接成功，返回码: {reason_code}")
    # 订阅小程序发来的添加服药计划请求
    client.subscribe(MQTT_PLAN_ADD_TOPIC, qos=1)
    print(f"已订阅主题: {MQTT_PLAN_ADD_TOPIC}")


def on_mqtt_disconnect(client, userdata, flags, reason_code, properties):
    print(f"MQTT断开连接，返回码: {reason_code}")
    if reason_code.value != 0:
        print("自动重连中...")


def on_mqtt_message(client, userdata, msg):
    """处理从小程序收到的服药计划请求（添加/删除）"""
    try:
        payload_str = msg.payload.decode('utf-8')
        print(f"收到MQTT消息 [{msg.topic}]: {payload_str[:200]}...")
        
        if msg.topic == MQTT_PLAN_ADD_TOPIC:
            request = json.loads(payload_str)
            action = request.get('action', 'add')
            if action == 'delete':
                handle_plan_delete(payload_str)
            else:
                handle_plan_add(payload_str)
    except Exception as e:
        print(f"处理MQTT消息失败: {e}")


def handle_plan_add(payload_str):
    """处理小程序发来的添加服药计划请求，写入 medicine_plan.json"""
    try:
        request = json.loads(payload_str)
        user_id = request.get('user_id', '').strip()
        medicine_name = request.get('medicine_name', '').strip()
        times = request.get('times', [])
        quantity = request.get('quantity', 1)

        if not user_id or not medicine_name or not times:
            print(f"无效的服药计划请求: user_id={user_id}, medicine={medicine_name}, times={times}")
            return

        # 验证时间格式（只允许整点，如 08:00, 14:00）
        valid_times = []
        for t in times:
            t = t.strip()
            if len(t) == 5 and t[2] == ':' and t[3:] == '00':
                hour = int(t[:2])
                if 0 <= hour <= 23:
                    valid_times.append(t)
        
        if not valid_times:
            print(f"无效的服药时间: {times}，只接受整点格式如 08:00")
            return

        # 读取现有的服药计划
        plan = read_file_data(FILE_PATH)
        if not plan:
            plan = {"users": []}

        users = plan.get('users', [])

        # 查找用户
        user_found = None
        for u in users:
            if u['user_id'] == user_id:
                user_found = u
                break

        if user_found is None:
            # 创建新用户
            user_found = {
                "user_id": user_id,
                "medicines": [],
                "pending": False
            }
            users.append(user_found)

        # 初始化 medicines 字段
        if 'medicines' not in user_found:
            user_found['medicines'] = []

        # 查找该用户是否已有此药品
        med_found = None
        for m in user_found['medicines']:
            if m['name'] == medicine_name:
                med_found = m
                break

        if med_found is None:
            # 新增药品
            user_found['medicines'].append({
                "name": medicine_name,
                "time": valid_times,
                "quantity": quantity
            })
        else:
            # 更新已有药品：合并时间并去重
            existing_times = set(med_found.get('time', []))
            for t in valid_times:
                existing_times.add(t)
            med_found['time'] = sorted(list(existing_times))
            med_found['quantity'] = quantity

        # 保存到文件
        with open(FILE_PATH, 'w', encoding='utf-8') as f:
            json.dump(plan, f, ensure_ascii=False, indent=4)

        print(f"已添加服药计划: 用户={user_id}, 药品={medicine_name}, 时间={valid_times}, 数量={quantity}")

    except json.JSONDecodeError as e:
        print(f"解析服药计划请求JSON失败: {e}")
    except Exception as e:
        print(f"处理服药计划失败: {e}")


def handle_plan_delete(payload_str):
    """处理小程序发来的删除服药计划请求"""
    try:
        request = json.loads(payload_str)
        user_id = request.get('user_id', '').strip()
        medicine_name = request.get('medicine_name', '').strip()

        if not user_id or not medicine_name:
            print(f"无效的删除请求: user_id={user_id}, medicine={medicine_name}")
            return

        plan = read_file_data(FILE_PATH)
        if not plan:
            print("服药计划文件不存在或为空")
            return

        users = plan.get('users', [])
        user_found = None
        for u in users:
            if u['user_id'] == user_id:
                user_found = u
                break

        if user_found is None:
            print(f"未找到用户: {user_id}")
            return

        medicines = user_found.get('medicines', [])
        original_count = len(medicines)
        user_found['medicines'] = [m for m in medicines if m['name'] != medicine_name]

        if len(user_found['medicines']) == original_count:
            print(f"用户 {user_id} 未找到药品: {medicine_name}")
            return

        # 如果用户所有药品都被删除，也删除该用户
        if len(user_found['medicines']) == 0:
            plan['users'] = [u for u in users if u['user_id'] != user_id]
            print(f"用户 {user_id} 所有药品已删除，移除该用户")

        with open(FILE_PATH, 'w', encoding='utf-8') as f:
            json.dump(plan, f, ensure_ascii=False, indent=4)

        print(f"已删除服药计划: 用户={user_id}, 药品={medicine_name}")

    except json.JSONDecodeError as e:
        print(f"解析删除请求JSON失败: {e}")
    except Exception as e:
        print(f"处理删除请求失败: {e}")


class FileChangeHandler(FileSystemEventHandler):
    def on_modified(self, event):
        global last_file_hash, last_miss_hash, last_medicine_hash
        
        if event.src_path == FILE_PATH:
            print(f"检测到服药计划文件变化: {event.src_path}")
            
            new_hash = calculate_file_hash(FILE_PATH)
            if new_hash and new_hash != last_file_hash:
                last_file_hash = new_hash
                data = read_file_data(FILE_PATH)
                if data:
                    send_mqtt_data(data)

        elif event.src_path == MISS_LOG_PATH:
            print(f"检测到遗漏日志变化: {event.src_path}")
            
            new_hash = calculate_file_hash(MISS_LOG_PATH)
            if new_hash and new_hash != last_miss_hash:
                last_miss_hash = new_hash
                data = parse_miss_log(MISS_LOG_PATH)
                if data:
                    send_miss_data(data)

        elif event.src_path == MEDICINE_INFO_PATH:
            print(f"检测到药品库存文件变化: {event.src_path}")
            
            new_hash = calculate_file_hash(MEDICINE_INFO_PATH)
            if new_hash and new_hash != last_medicine_hash:
                last_medicine_hash = new_hash
                data = read_file_data(MEDICINE_INFO_PATH)
                if data:
                    send_medicine_data(data)
    
    def on_created(self, event):
        global last_miss_hash, last_medicine_hash
        if event.src_path == FILE_PATH:
            print(f"文件创建: {event.src_path}")
            data = read_file_data(FILE_PATH)
            if data:
                send_mqtt_data(data)
        elif event.src_path == MISS_LOG_PATH:
            print(f"遗漏日志创建: {event.src_path}")
            last_miss_hash = calculate_file_hash(MISS_LOG_PATH)
            data = parse_miss_log(MISS_LOG_PATH)
            if data:
                send_miss_data(data)
        elif event.src_path == MEDICINE_INFO_PATH:
            print(f"药品库存文件创建: {event.src_path}")
            last_medicine_hash = calculate_file_hash(MEDICINE_INFO_PATH)
            data = read_file_data(MEDICINE_INFO_PATH)
            if data:
                send_medicine_data(data)


def main():
    global client, last_file_hash, last_miss_hash, last_medicine_hash
    
    client = mqtt.Client(
        client_id=f'file_watcher_{int(time.time())}',
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2
    )
    client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
    client.tls_set()
    client.on_connect = on_mqtt_connect
    client.on_disconnect = on_mqtt_disconnect
    client.on_message = on_mqtt_message
    
    try:
        client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
    except Exception as e:
        print(f"连接MQTT失败: {e}")
        return
    
    client.loop_start()
    
    time.sleep(2)
    
    # 初始化发送服药计划数据
    if os.path.exists(FILE_PATH):
        last_file_hash = calculate_file_hash(FILE_PATH)
        data = read_file_data(FILE_PATH)
        if data:
            print("初始化发送服药计划数据...")
            send_mqtt_data(data)
        else:
            print("文件内容为空或无效")
    else:
        print(f"文件不存在: {FILE_PATH}")

    # 初始化发送遗漏服药数据
    if os.path.exists(MISS_LOG_PATH):
        last_miss_hash = calculate_file_hash(MISS_LOG_PATH)
        data = parse_miss_log(MISS_LOG_PATH)
        if data:
            print(f"初始化发送遗漏服药数据 (共 {data.get('count', 0)} 条)...")
            send_miss_data(data)
        else:
            print("遗漏日志为空或无效")
    else:
        print(f"遗漏日志不存在: {MISS_LOG_PATH}")

    # 初始化发送药品库存数据
    if os.path.exists(MEDICINE_INFO_PATH):
        last_medicine_hash = calculate_file_hash(MEDICINE_INFO_PATH)
        data = read_file_data(MEDICINE_INFO_PATH)
        if data:
            print("初始化发送药品库存数据...")
            send_medicine_data(data)
        else:
            print("药品库存为空或无效")
    else:
        print(f"药品库存文件不存在: {MEDICINE_INFO_PATH}")
    
    event_handler = FileChangeHandler()
    observer = Observer()
    # 监听整个 /yaohe 目录（因为三个文件都在此目录或其子目录下）
    watch_dir = os.path.dirname(FILE_PATH)
    observer.schedule(event_handler, watch_dir, recursive=False)
    observer.start()
    
    print(f"开始监听文件变化: {FILE_PATH}")
    print(f"开始监听遗漏日志: {MISS_LOG_PATH}")
    print(f"开始监听药品库存: {MEDICINE_INFO_PATH}")
    print(f"监听MQTT主题(接收): {MQTT_PLAN_ADD_TOPIC}")
    print("按 Ctrl+C 退出")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n退出中...")
        observer.stop()
        client.disconnect()
        client.loop_stop()
    
    observer.join()


if __name__ == '__main__':
    main()
