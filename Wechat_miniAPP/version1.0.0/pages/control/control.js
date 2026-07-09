Page({
  data: {
    isConnected: false,
    activeTab: 'plan', // 'plan' | 'miss'
    userPlanList: [],  // 用户服药计划列表
    missList: [],       // 遗漏记录列表
    missCount: 0
  },

  onLoad() {
    this.setupMQTT();
    this.loadStoredData();
    this.registerCallbacks();
  },

  onShow() {
    const app = getApp();
    if (app.globalData.userData) {
      this.processUserData(app.globalData.userData);
    }
    if (app.globalData.missData) {
      this.processMissData(app.globalData.missData);
    }
  },

  onUnload() {
    this.unregisterCallbacks();
  },

  loadStoredData() {
    const app = getApp();
    if (app.globalData.userData) {
      this.processUserData(app.globalData.userData);
    }
    if (app.globalData.missData) {
      this.processMissData(app.globalData.missData);
    }
  },

  setupMQTT() {
    const app = getApp();
    const client = app.globalData.client;

    if (client && client.connected) {
      this.setData({ isConnected: true });
    } else {
      app.globalData.mqttReadyCallbacks.push(() => {
        this.setData({ isConnected: true });
      });
    }

    client.on('connect', () => {
      this.setData({ isConnected: true });
    });

    client.on('close', () => {
      this.setData({ isConnected: false });
    });
  },

  registerCallbacks() {
    const app = getApp();

    this.userDataCallback = (data) => {
      this.processUserData(data);
    };
    app.registerUserDataUpdateCallback(this.userDataCallback);

    this.missDataCallback = (data) => {
      this.processMissData(data);
    };
    app.registerMissDataUpdateCallback(this.missDataCallback);
  },

  unregisterCallbacks() {
    const app = getApp();
    if (this.userDataCallback) {
      app.unregisterUserDataUpdateCallback(this.userDataCallback);
    }
    if (this.missDataCallback) {
      app.unregisterMissDataUpdateCallback(this.missDataCallback);
    }
  },

  processUserData(data) {
    if (!data || !data.users) return;

    const planList = [];
    data.users.forEach(user => {
      if (user.medicines) {
        user.medicines.forEach(med => {
          planList.push({
            user: user.user_id || user.name || '未知用户',
            medicine: med.name || '未知药品',
            time: med.time || '未设定',
            dosage: med.dosage || '',
            usage: med.usage || ''
          });
        });
      }
    });

    this.setData({ userPlanList: planList });
  },

  processMissData(data) {
    if (!data || !data.miss_records) return;

    const missList = data.miss_records.map(record => ({
      time: record.timestamp || '',
      user: record.user || '',
      medicine: record.medicine || '',
      planTime: record.plan_time || '',
      reason: record.reason || '超时未服药'
    }));

    this.setData({
      missList: missList,
      missCount: data.count || missList.length
    });
  },

  switchTab(e) {
    const tab = e.currentTarget.dataset.tab;
    this.setData({ activeTab: tab });
  }
});
