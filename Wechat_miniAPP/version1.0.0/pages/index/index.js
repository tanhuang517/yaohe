Page({
  data: {
    medicineList: [],
    updateTip: '',
    lastDataHash: ''
  },

  onLoad() {
    const app = getApp();
    if (app.globalData.medicineData) {
      this.setData({
        medicineList: app.globalData.medicineData.bins
      });
    } else {
      this.initMockData();
    }
    this.registerDataUpdateCallback();
  },

  onShow() {
    const app = getApp();
    if (app.globalData.medicineData) {
      this.setData({
        medicineList: app.globalData.medicineData.bins
      });
    }
  },

  onUnload() {
    this.unregisterDataUpdateCallback();
  },

  onPullDownRefresh() {
    const app = getApp();
    if (app.globalData.medicineData) {
      this.setData({
        medicineList: app.globalData.medicineData.bins
      });
    }
    setTimeout(() => {
      wx.stopPullDownRefresh();
    }, 1000);
  },

  calculateHash(str) {
    let hash = 0;
    for (let i = 0; i < str.length; i++) {
      const char = str.charCodeAt(i);
      hash = ((hash << 5) - hash) + char;
      hash = hash & hash;
    }
    return hash.toString();
  },

  showUpdateTip() {
    this.setData({ updateTip: '数据已更新' });
    setTimeout(() => {
      this.setData({ updateTip: '' });
    }, 3000);
  },

  initMockData() {
    this.setData({
      medicineList: [
        { bin_id: 1, medicine: null },
        { bin_id: 2, medicine: null },
        { bin_id: 3, medicine: null },
        { bin_id: 4, medicine: null },
        { bin_id: 5, medicine: null },
        { bin_id: 6, medicine: null },
        { bin_id: 7, medicine: null },
        { bin_id: 8, medicine: null },
        { bin_id: 9, medicine: null },
        { bin_id: 10, medicine: null },
        { bin_id: 11, medicine: null },
        { bin_id: 12, medicine: null }
      ]
    });
  },

  registerDataUpdateCallback() {
    const app = getApp();
    this.dataUpdateCallback = (data) => {
      console.log('首页收到MQTT数据更新:', data);
      const currentHash = this.calculateHash(JSON.stringify(data));
      if (currentHash !== this.data.lastDataHash) {
        this.setData({
          medicineList: data.bins,
          lastDataHash: currentHash
        });
        this.showUpdateTip();
      }
    };
    
    app.registerDataUpdateCallback(this.dataUpdateCallback);
    
    if (app.globalData.medicineData) {
      this.dataUpdateCallback(app.globalData.medicineData);
    }
  },

  unregisterDataUpdateCallback() {
    const app = getApp();
    if (this.dataUpdateCallback) {
      app.unregisterDataUpdateCallback(this.dataUpdateCallback);
    }
  },

  goToDetail(e) {
    const binId = e.currentTarget.dataset.binId;
    const medicine = this.data.medicineList.find(item => item.bin_id === binId);
    
    wx.navigateTo({
      url: `/pages/detail/detail?bin_id=${binId}&medicine=${encodeURIComponent(JSON.stringify(medicine.medicine))}`
    });
  },

  goToUsers() {
    wx.navigateTo({
      url: '/pages/users/users'
    });
  },

  goToControl() {
    wx.navigateTo({
      url: '/pages/control/control'
    });
  }
});