Page({
  data: {
    users: [],
    updateTip: '',
    lastDataHash: '',
    hasPendingUsers: false,
    pendingUsersCount: 0,
    // 添加服药计划表单
    showAddForm: false,
    selectedUserId: -1,
    selectedMedicineIdx: -1,
    selectedTimes: [],
    quantity: 1,
    planUsers: [],
    planMedicines: [],
    timeOptions: []           // [{value: '00:00', selected: false}, ...]
  },

  onLoad() {
    this.registerDataUpdateCallback();
    this.loadMedicineList();
    this.buildTimeOptions();
  },

  onShow() {
    const app = getApp();
    if (app.globalData.userData) {
      this.processUserData(app.globalData.userData);
    }
    this.loadMedicineList();
  },

  onUnload() {
    this.unregisterDataUpdateCallback();
  },

  onPullDownRefresh() {
    const app = getApp();
    if (app.globalData.userData) {
      this.processUserData(app.globalData.userData);
    }
    this.loadMedicineList();
    setTimeout(() => { wx.stopPullDownRefresh(); }, 1000);
  },

  buildTimeOptions() {
    const options = [];
    for (let h = 0; h < 24; h++) {
      options.push({ value: String(h).padStart(2, '0') + ':00', selected: false });
    }
    this.setData({ timeOptions: options });
  },

  loadMedicineList() {
    try {
      const app = getApp();
      const medicineData = app.globalData.medicineData;
      if (medicineData && medicineData.bins && Array.isArray(medicineData.bins)) {
        const medicines = [];
        medicineData.bins.forEach(bin => {
          if (bin && bin.medicine && bin.medicine.name) {
            medicines.push(bin.medicine.name);
          }
        });
        const uniqueMedicines = [...new Set(medicines)];
        this.setData({ planMedicines: uniqueMedicines });
        console.log('已加载药品列表:', uniqueMedicines);
      } else {
        this.setData({ planMedicines: [] });
        console.log('无可用的药品数据');
      }
    } catch (e) {
      console.error('加载药品列表失败:', e);
      this.setData({ planMedicines: [] });
    }
  },

  processUserData(data) {
    const users = data.users || [];
    const pendingUsers = users.filter(u => u.pending);
    
    this.setData({
      users: users,
      planUsers: users,
      hasPendingUsers: pendingUsers.length > 0,
      pendingUsersCount: pendingUsers.length
    });
    
    if (pendingUsers.length > 0) {
      this.showMedicineReminder(pendingUsers);
    }
  },

  showMedicineReminder(pendingUsers) {
    const names = pendingUsers.map(u => u.user_id).join('、');
    wx.showModal({
      title: '服药提醒',
      content: `${names} 需要按时服药！请查看详情并确认服药。`,
      showCancel: false,
      confirmText: '查看详情',
      success: (res) => {
        if (res.confirm) { console.log('用户点击查看详情'); }
      }
    });
  },

  // ========== 添加服药计划 ==========

  onAddPlan() {
    console.log('onAddPlan 被点击');
    try {
      this.loadMedicineList();

      if (!this.data.planUsers || this.data.planUsers.length === 0) {
        wx.showToast({ title: '暂无已注册用户', icon: 'none', duration: 2000 });
        return;
      }
      if (!this.data.planMedicines || this.data.planMedicines.length === 0) {
        wx.showToast({ title: '药盒中暂无药品', icon: 'none', duration: 2000 });
        return;
      }

      this.buildTimeOptions();
      this.setData({
        showAddForm: true,
        selectedUserId: -1,
        selectedMedicineIdx: -1,
        selectedTimes: [],
        quantity: 1
      });
      console.log('表单已打开');
    } catch (e) {
      console.error('onAddPlan 出错:', e);
      wx.showToast({ title: '操作失败，请重试', icon: 'none' });
    }
  },

  onCancelAdd() {
    this.setData({ showAddForm: false });
  },

  noop() {},

  onSelectUser(e) {
    this.setData({ selectedUserId: e.currentTarget.dataset.index });
  },

  onSelectMedicine(e) {
    this.setData({ selectedMedicineIdx: e.currentTarget.dataset.index });
  },

  onToggleTime(e) {
    const timeIdx = e.currentTarget.dataset.index;
    const timeOptions = this.data.timeOptions.slice();
    const item = timeOptions[timeIdx];
    if (!item) return;

    item.selected = !item.selected;

    // 同步更新 selectedTimes 数组
    const selectedTimes = timeOptions.filter(o => o.selected).map(o => o.value);

    this.setData({
      timeOptions: timeOptions,
      selectedTimes: selectedTimes
    });
  },

  onQuantityMinus() {
    if (this.data.quantity > 1) {
      this.setData({ quantity: this.data.quantity - 1 });
    }
  },

  onQuantityPlus() {
    if (this.data.quantity < 10) {
      this.setData({ quantity: this.data.quantity + 1 });
    }
  },

  onSubmitPlan() {
    const { selectedUserId, selectedMedicineIdx, selectedTimes, quantity, planUsers, planMedicines } = this.data;

    if (selectedUserId < 0) {
      wx.showToast({ title: '请选择用户', icon: 'none' });
      return;
    }
    if (selectedMedicineIdx < 0) {
      wx.showToast({ title: '请选择药品', icon: 'none' });
      return;
    }
    if (selectedTimes.length === 0) {
      wx.showToast({ title: '请选择服药时间', icon: 'none' });
      return;
    }

    const user_id = planUsers[selectedUserId].user_id;
    const medicine_name = planMedicines[selectedMedicineIdx];

    const app = getApp();
    const success = app.publishPlanAdd(user_id, medicine_name, selectedTimes.slice().sort(), quantity);

    if (success) {
      wx.showToast({ title: '服药计划已提交', icon: 'success' });
      this.setData({ showAddForm: false });
    }
  },

  // ========== 删除服药计划 ==========

  onDeleteMedicine(e) {
    const { userId, medicineName } = e.currentTarget.dataset;

    wx.showModal({
      title: '确认删除',
      content: `确定要删除 ${userId} 的「${medicineName}」服药计划吗？`,
      confirmText: '删除',
      confirmColor: '#d32f2f',
      success: (res) => {
        if (res.confirm) {
          const app = getApp();
          const ok = app.publishPlanDelete(userId, medicineName);
          if (ok) {
            wx.showToast({ title: '已提交删除请求', icon: 'success' });
          }
        }
      }
    });
  },

  // ========== 数据更新 ==========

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
    setTimeout(() => { this.setData({ updateTip: '' }); }, 3000);
  },

  registerDataUpdateCallback() {
    const app = getApp();
    this.dataUpdateCallback = (data) => {
      console.log('用户页面收到MQTT数据更新:', data);
      const currentHash = this.calculateHash(JSON.stringify(data));
      if (currentHash !== this.data.lastDataHash) {
        this.processUserData(data);
        this.setData({ lastDataHash: currentHash });
        this.showUpdateTip();
      }
    };
    
    app.registerUserDataUpdateCallback(this.dataUpdateCallback);
    
    if (app.globalData.userData) {
      this.dataUpdateCallback(app.globalData.userData);
    }
  },

  unregisterDataUpdateCallback() {
    const app = getApp();
    if (this.dataUpdateCallback) {
      app.unregisterUserDataUpdateCallback(this.dataUpdateCallback);
    }
  },

  goBack() {
    wx.navigateBack();
  }
});
