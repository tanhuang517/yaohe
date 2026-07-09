Page({
  data: {
    binId: 1,
    medicine: null
  },

  onLoad(options) {
    const binId = parseInt(options.bin_id) || 1;
    let medicine = null;
    
    try {
      if (options.medicine) {
        medicine = JSON.parse(decodeURIComponent(options.medicine));
      }
    } catch (e) {
      console.error('解析药品数据失败:', e);
    }

    this.setData({
      binId,
      medicine
    });
  }
});