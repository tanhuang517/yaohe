const mqtt = require('./utils/mqtt.min.js');
const Storage = require('./utils/storage.js');

App({
  globalData: {
    client: null,
    mqttReadyCallbacks: [],
    medicineData: null,
    userData: null,
    missData: null,
    dataUpdateCallbacks: [],
    userDataUpdateCallbacks: [],
    missDataUpdateCallbacks: [],
    medicineDataUpdateCallbacks: []
  },

  normalizeBins(bins, totalBins) {
    totalBins = totalBins || 12;
    const result = [];
    for (let i = 1; i <= totalBins; i++) {
      const existing = bins.find(b => b.bin_id === i);
      if (existing) {
        result.push(existing);
      } else {
        result.push({ bin_id: i, medicine: null });
      }
    }
    return result;
  },

  /**
   * 从小程序发布添加服药计划请求到 MQTT
   */
  publishPlanAdd(user_id, medicine_name, times, quantity) {
    const client = this.globalData.client;
    if (!client || !client.connected) {
      console.error('MQTT未连接，无法发送服药计划');
      wx.showToast({ title: '连接未就绪', icon: 'none' });
      return false;
    }
    
    const payload = JSON.stringify({
      action: 'add',
      user_id: user_id,
      medicine_name: medicine_name,
      times: times,
      quantity: quantity
    });

    client.publish('/yaohe/plan/add', payload, { qos: 1 }, (err) => {
      if (err) {
        console.error('发送服药计划失败:', err);
      } else {
        console.log('服药计划已发送:', payload);
      }
    });
    
    return true;
  },

  /**
   * 从小程序发布删除服药计划请求到 MQTT
   */
  publishPlanDelete(user_id, medicine_name) {
    const client = this.globalData.client;
    if (!client || !client.connected) {
      console.error('MQTT未连接，无法删除服药计划');
      wx.showToast({ title: '连接未就绪', icon: 'none' });
      return false;
    }

    const payload = JSON.stringify({
      action: 'delete',
      user_id: user_id,
      medicine_name: medicine_name
    });

    client.publish('/yaohe/plan/add', payload, { qos: 1 }, (err) => {
      if (err) {
        console.error('发送删除请求失败:', err);
      } else {
        console.log('删除请求已发送:', payload);
      }
    });

    return true;
  },

  onLaunch() {
    this.loadStoredData();
    
    const client = mqtt.connect('wxs://a411351f.ala.cn-hangzhou.emqxsl.cn:8084/mqtt', {
      username: 'root',
      password: 'root',
      clientId: 'wechat_client_' + Date.now() + '_' + Math.floor(Math.random() * 1000),
      reconnectPeriod: 1000,
      connectTimeout: 30 * 1000
    });

    this.globalData.client = client;

    client.on('connect', () => {
      console.log('MQTT connected');

      this.globalData.mqttReadyCallbacks.forEach(cb => cb(client));
      this.globalData.mqttReadyCallbacks = [];

      client.subscribe('/wechat_ros/mqtt');
      client.subscribe('/yaohe/medicine/update');
      client.subscribe('/yaohe/users/update');
      client.subscribe('/yaohe/miss/update');
    });

    client.on('error', (err) => {
      console.error('MQTT error:', err);
    });

    client.on('message', (topic, message) => {
      const msgStr = message.toString();
      console.log('收到消息:', topic, msgStr.substring(0, 100) + '...');

      if (topic === '/yaohe/medicine/update') {
        this.handleMedicineUpdate(msgStr);
      } else if (topic === '/yaohe/users/update') {
        this.handleUserDataUpdate(msgStr);
      } else if (topic === '/yaohe/miss/update') {
        this.handleMissDataUpdate(msgStr);
      }
    });
  },

  loadStoredData() {
    const medicineData = Storage.getMedicineData();
    const userData = Storage.getUserData();
    const missData = Storage.getMissData();
    
    if (medicineData && medicineData.bins) {
      medicineData.bins = this.normalizeBins(medicineData.bins);
      this.globalData.medicineData = medicineData;
      console.log('从本地存储加载药品数据成功，药品数量:', medicineData.bins.length);
    }
    
    if (userData) {
      this.globalData.userData = userData;
      console.log('从本地存储加载用户数据成功');
    }

    if (missData) {
      this.globalData.missData = missData;
      console.log('从本地存储加载遗漏服药数据成功，记录数:', missData.count);
    }
  },

  handleMedicineUpdate(msg) {
    console.log('收到药品数据更新通知');
    
    try {
      const data = JSON.parse(msg);
      
      if (data && data.bins) {
        console.log('解析成功，药品数量:', data.bins.length);
        
        data.bins = this.normalizeBins(data.bins);
        
        this.globalData.medicineData = data;
        
        Storage.setMedicineData(data);
        
        this.globalData.dataUpdateCallbacks.forEach(cb => cb(data));
        this.globalData.medicineDataUpdateCallbacks.forEach(cb => cb(data));
        
        console.log('数据更新成功，已保存到本地存储');
      } else {
        console.error('数据格式错误:', data);
      }
    } catch (e) {
      console.error('解析MQTT消息失败:', e);
    }
  },

  handleUserDataUpdate(msg) {
    console.log('收到用户数据更新通知');
    
    try {
      const data = JSON.parse(msg);
      
      if (data && data.users) {
        console.log('解析成功，用户数量:', data.users.length);
        
        this.globalData.userData = data;
        
        Storage.setUserData(data);
        
        this.globalData.userDataUpdateCallbacks.forEach(cb => cb(data));
        
        console.log('用户数据更新成功，已保存到本地存储');
      } else {
        console.error('用户数据格式错误:', data);
      }
    } catch (e) {
      console.error('解析用户MQTT消息失败:', e);
    }
  },

  handleMissDataUpdate(msg) {
    console.log('收到遗漏服药数据更新通知');

    try {
      const data = JSON.parse(msg);

      if (data && data.miss_records) {
        console.log('解析成功，遗漏记录数:', data.count);

        this.globalData.missData = data;

        Storage.setMissData(data);

        this.globalData.missDataUpdateCallbacks.forEach(cb => cb(data));

        console.log('遗漏服药数据更新成功，已保存到本地存储');
      } else {
        console.error('遗漏数据格式错误:', data);
      }
    } catch (e) {
      console.error('解析遗漏MQTT消息失败:', e);
    }
  },

  registerDataUpdateCallback(callback) {
    if (typeof callback === 'function') {
      this.globalData.dataUpdateCallbacks.push(callback);
    }
  },

  unregisterDataUpdateCallback(callback) {
    const index = this.globalData.dataUpdateCallbacks.indexOf(callback);
    if (index > -1) {
      this.globalData.dataUpdateCallbacks.splice(index, 1);
    }
  },

  registerUserDataUpdateCallback(callback) {
    if (typeof callback === 'function') {
      this.globalData.userDataUpdateCallbacks.push(callback);
    }
  },

  unregisterUserDataUpdateCallback(callback) {
    const index = this.globalData.userDataUpdateCallbacks.indexOf(callback);
    if (index > -1) {
      this.globalData.userDataUpdateCallbacks.splice(index, 1);
    }
  },

  registerMissDataUpdateCallback(callback) {
    if (typeof callback === 'function') {
      this.globalData.missDataUpdateCallbacks.push(callback);
    }
  },

  unregisterMissDataUpdateCallback(callback) {
    const index = this.globalData.missDataUpdateCallbacks.indexOf(callback);
    if (index > -1) {
      this.globalData.missDataUpdateCallbacks.splice(index, 1);
    }
  },

  registerMedicineDataUpdateCallback(callback) {
    if (typeof callback === 'function') {
      this.globalData.medicineDataUpdateCallbacks.push(callback);
    }
  },

  unregisterMedicineDataUpdateCallback(callback) {
    const index = this.globalData.medicineDataUpdateCallbacks.indexOf(callback);
    if (index > -1) {
      this.globalData.medicineDataUpdateCallbacks.splice(index, 1);
    }
  }
});
