const blankToNull = (v) => (v == null || v.trim() === '' ? null : v);
module.exports = { blankToNull };