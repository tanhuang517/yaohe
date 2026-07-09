import json
import os
from PyQt5.QtCore import QFileSystemWatcher, QTimer

from face_recognition_helper import FaceRecognitionHelper


class TaskDispatcher:
    """监听 shared_task.json，分发任务给 MainWindow 执行"""

    def __init__(self, main_window):
        self.main_window = main_window
        self.task_file = "/yaohe/share_task.json"
        self._last_status = None
        self._delete_task = None
        self._plan_save_task = None

        self.watcher = QFileSystemWatcher()
        self.watcher.fileChanged.connect(self._on_file_changed)

        self.timer = QTimer()
        self.timer.setSingleShot(True)
        self.timer.setInterval(300)
        self.timer.timeout.connect(self._process)

    def start(self):
        if not os.path.exists(self.task_file):
            with open(self.task_file, 'w') as f:
                json.dump({}, f)
        self.watcher.addPath(self.task_file)

    def _on_file_changed(self, path):
        self.timer.start()

    def _process(self):
        task = self._read_task()
        if not task:
            return

        status = task.get("status")
        if status != "pending":
            self._last_status = status
            return

        task_type = task.get("task_type", "")

        if task_type == "NAVIGATE_TO_MAIN":
            self.main_window.switch_to_main()
            self._mark_done(task)

        elif task_type == "NAVIGATE_TO_REGISTER":
            self.main_window.switch_to_register()
            self._mark_done(task)

        elif task_type == "NAVIGATE_TO_USER_INFO":
            self.main_window.switch_to_user_info()
            self._mark_done(task)

        elif task_type == "NAVIGATE_TO_MEDICINE":
            self.main_window.switch_to_medicine()
            self._mark_done(task)

        elif task_type == "NAVIGATE_TO_MEDICINE_PLAN":
            self.main_window.switch_to_medicine_plan()
            self._mark_done(task)

        elif task_type == "USER_REGISTER":
            self.main_window.switch_to_register()
            QTimer.singleShot(500, self.main_window.register_page.open_face_capture)

        elif task_type == "USER_DELETE":
            self.main_window.switch_to_user_info()
            self._start_delete_recognition(task)

        elif task_type == "MEDICINE_DISPENSE":
            bin_number = task.get("task_params", {}).get("bin_number", 0)
            if bin_number:
                QTimer.singleShot(300, lambda b=bin_number: self.main_window.medicine_page.request_dispense_medicine(b))
                self._mark_done(task)
            else:
                self._start_pending_check(task)

        elif task_type == "MEDICINE_INFO_QUERY":
            self.main_window.switch_to_medicine()
            QTimer.singleShot(500, self.main_window.medicine_page.on_add_medicine)
            self._mark_done(task)

        elif task_type == "MEDICINE_PLAN_SAVE":
            self._start_plan_save_recognition(task)

        elif task_type == "CHECK_PENDING_MEDICINES":
            self._start_pending_check(task)

    def _start_pending_check(self, task):
        """人脸识别 → 检查该用户是否有未服药的服药方案 → 回传 back_params"""
        self._pending_check_task = task
        self._pending_check_helper = FaceRecognitionHelper()

        def on_result(user_id: str):
            try:
                back = self._check_user_pending(user_id)
                if self._pending_check_task:
                    self._mark_done(self._pending_check_task, back_params=back)
                    self._pending_check_task = None
                if back.get("has_pending"):
                    self.main_window.switch_to_dispense_progress(user_id)
            except Exception as e:
                print(f"[ERROR] 检查待服药方案失败: {e}", flush=True)
                if self._pending_check_task:
                    self._mark_done(self._pending_check_task,
                                    back_params={"has_pending": False, "error": str(e)})
                    self._pending_check_task = None
            finally:
                self._pending_check_helper = None

        def on_cancelled():
            if self._pending_check_task:
                self._mark_done(self._pending_check_task,
                                back_params={"user_id": "cancelled", "has_pending": False})
                self._pending_check_task = None
            self._pending_check_helper = None

        self._pending_check_helper.on_result = on_result
        self._pending_check_helper.on_cancelled = on_cancelled
        self._pending_check_helper.start()

    def _check_user_pending(self, user_id: str) -> dict:
        """检查用户是否有未服药的服药方案，返回 back_params 字典"""
        plan_path = "/yaohe/medicine_plan.json"
        if not os.path.exists(plan_path):
            return {"has_pending": False, "user_id": user_id}

        with open(plan_path, 'r', encoding='utf-8') as f:
            plan = json.load(f)

        for user in plan.get('users', []):
            if user.get('user_id') == user_id:
                return {
                    "user_id": user_id,
                    "has_pending": user.get('pending', False),
                }

        # 用户不存在
        return {"has_pending": False, "user_id": "none"}

    def _start_delete_recognition(self, task):
        """用人脸识别确认要删除的用户"""
        self._delete_task = task
        self._delete_helper = FaceRecognitionHelper()

        def on_result(user_id: str):
            try:
                image_path = f"/yaohe/Anti-Face-Recognition/python/pic/{user_id}.jpg"
                self.main_window.user_info_page.delete_user(user_id, image_path)
            except Exception as e:
                print(f"[ERROR] 删除用户失败: {e}", flush=True)
            finally:
                if self._delete_task:
                    self._mark_done(self._delete_task)
                    self._delete_task = None
                self._delete_helper = None

        def on_cancelled():
            if self._delete_task:
                self._mark_done(self._delete_task)
                self._delete_task = None
            self._delete_helper = None

        self._delete_helper.on_result = on_result
        self._delete_helper.on_cancelled = on_cancelled
        self._delete_helper.start()

    def _start_plan_save_recognition(self, task):
        """人脸识别确认用户后，将服药方案存到该用户下"""
        self._plan_save_task = task
        self._plan_save_helper = FaceRecognitionHelper()

        def on_result(user_id: str):
            try:
                params = self._plan_save_task.get("task_params", {})
                medicine_name = params.get("medicine", "")
                times = params.get("times", [])
                quantity = params.get("quantity", 1)
                self._save_medicine_plan(user_id, medicine_name, times, quantity)
            except Exception as e:
                print(f"[ERROR] 保存服药方案失败: {e}", flush=True)
            finally:
                if self._plan_save_task:
                    self._mark_done(self._plan_save_task)
                    self._plan_save_task = None
                self._plan_save_helper = None

        def on_cancelled():
            if self._plan_save_task:
                self._mark_done(self._plan_save_task)
                self._plan_save_task = None
            self._plan_save_helper = None

        self._plan_save_helper.on_result = on_result
        self._plan_save_helper.on_cancelled = on_cancelled
        self._plan_save_helper.start()

    def _save_medicine_plan(self, user_id: str, medicine_name: str,
                            times: list, quantity: int):
        """将服药方案写入 medicine_plan.json"""
        plan_path = "/yaohe/medicine_plan.json"

        if os.path.exists(plan_path):
            with open(plan_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        else:
            data = {'users': []}

        new_medicine = {
            'name': medicine_name,
            'time': times,
            'quantity': quantity,
        }

        user_found = False
        for user in data.get('users', []):
            if user['user_id'] == user_id:
                user_found = True
                medicines = user.get('medicines', [])
                # 检查是否已有同名药品，有则更新
                replaced = False
                for i, med in enumerate(medicines):
                    if med.get('name') == medicine_name:
                        medicines[i] = new_medicine
                        replaced = True
                        break
                if not replaced:
                    medicines.append(new_medicine)
                user['medicines'] = medicines
                break

        if not user_found:
            data['users'].append({
                'user_id': user_id,
                'medicines': [new_medicine],
            })

        with open(plan_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)

        print(f"[INFO] 已为用户 {user_id} 保存服药方案: {medicine_name} "
              f"{times} x{quantity}", flush=True)

    def _read_task(self):
        if not os.path.exists(self.task_file):
            return None
        try:
            with open(self.task_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return None

    def _mark_done(self, task, back_params=None):
        task["status"] = "done"
        if back_params is not None:
            task["back_params"] = back_params
        with open(self.task_file, 'w', encoding='utf-8') as f:
            json.dump(task, f, ensure_ascii=False)
