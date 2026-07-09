const STORAGE_KEYS = {
  MEDICINE_DATA: 'yaohe_medicine_data',
  USER_DATA: 'yaohe_user_data',
  MISS_DATA: 'yaohe_miss_data',
  LAST_UPDATE_TIME: 'yaohe_last_update_time'
};

const Storage = {
  setMedicineData(data) {
    try {
      wx.setStorageSync(STORAGE_KEYS.MEDICINE_DATA, JSON.stringify(data));
      wx.setStorageSync(STORAGE_KEYS.LAST_UPDATE_TIME, Date.now());
      return true;
    } catch (e) {
      console.error('保存药品数据失败:', e);
      return false;
    }
  },

  getMedicineData() {
    try {
      const data = wx.getStorageSync(STORAGE_KEYS.MEDICINE_DATA);
      if (data) {
        return JSON.parse(data);
      }
      return null;
    } catch (e) {
      console.error('读取药品数据失败:', e);
      return null;
    }
  },

  setUserData(data) {
    try {
      wx.setStorageSync(STORAGE_KEYS.USER_DATA, JSON.stringify(data));
      return true;
    } catch (e) {
      console.error('保存用户数据失败:', e);
      return false;
    }
  },

  getUserData() {
    try {
      const data = wx.getStorageSync(STORAGE_KEYS.USER_DATA);
      if (data) {
        return JSON.parse(data);
      }
      return null;
    } catch (e) {
      console.error('读取用户数据失败:', e);
      return null;
    }
  },

  getLastUpdateTime() {
    try {
      const time = wx.getStorageSync(STORAGE_KEYS.LAST_UPDATE_TIME);
      return time || 0;
    } catch (e) {
      return 0;
    }
  },

  clearAll() {
    try {
      wx.removeStorageSync(STORAGE_KEYS.MEDICINE_DATA);
      wx.removeStorageSync(STORAGE_KEYS.USER_DATA);
      wx.removeStorageSync(STORAGE_KEYS.MISS_DATA);
      wx.removeStorageSync(STORAGE_KEYS.LAST_UPDATE_TIME);
      return true;
    } catch (e) {
      console.error('清除存储数据失败:', e);
      return false;
    }
  },

  hasMedicineData() {
    try {
      const data = wx.getStorageSync(STORAGE_KEYS.MEDICINE_DATA);
      return !!data;
    } catch (e) {
      return false;
    }
  },

  setMissData(data) {
    try {
      wx.setStorageSync(STORAGE_KEYS.MISS_DATA, JSON.stringify(data));
      return true;
    } catch (e) {
      console.error('保存遗漏数据失败:', e);
      return false;
    }
  },

  getMissData() {
    try {
      const data = wx.getStorageSync(STORAGE_KEYS.MISS_DATA);
      if (data) {
        return JSON.parse(data);
      }
      return null;
    } catch (e) {
      console.error('读取遗漏数据失败:', e);
      return null;
    }
  }
};

module.exports = Storage;