const orders = require('../repositories/order.repository');
const { todayWIB } = require('../utils/date');

const summary = async (tanggal = todayWIB()) =>
  ({ tanggal, ...(await orders.getSummaryByTanggal(tanggal)) });

module.exports = { summary };