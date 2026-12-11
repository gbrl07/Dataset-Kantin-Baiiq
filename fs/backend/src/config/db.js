const { Pool, types } = require('pg');
types.setTypeParser(1082, (v) => v); // DATE tetap string, biar tanggal ga geser
module.exports = new Pool({ connectionString: process.env.DATABASE_URL, max: 10 });