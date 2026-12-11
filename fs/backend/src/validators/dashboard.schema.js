const Joi = require('joi');
const { dateString } = require('./common');

const dashboardQuery = Joi.object({ tanggal: dateString.optional() });
module.exports = { dashboardQuery };
