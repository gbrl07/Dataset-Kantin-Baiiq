const orders = require('../repositories/order.repository');
const ai = require('./ai.service');
const { todayWIB } = require('../utils/date');

const summary = async (tanggal = todayWIB()) =>
  ({ tanggal, ...(await orders.getSummaryByTanggal(tanggal)) });

// Semua data diambil backend sendiri dari DB (bukan dari FE) supaya ringkasan AI selalu cocok dengan dashboard.
// FE hanya boleh menentukan `tanggal` dan `forecast_besok`.
const generateSummary = async ({ tanggal = todayWIB(), forecast_besok = null } = {}) => {
  const [rekap, catatan_khusus] = await Promise.all([summary(tanggal), orders.findConfirmedItemNotes(tanggal)]);
  return ai.generateSummary({ ...rekap, catatan_khusus, forecast_besok });
};

module.exports = { summary, generateSummary };
