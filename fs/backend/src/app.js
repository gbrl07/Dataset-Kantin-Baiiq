const express = require('express');
const cors = require('cors');
const morgan = require('morgan');
const pool = require('./config/db');
const { success, error } = require('./utils/response');

const app = express();
app.use(cors({ origin: process.env.CORS_ORIGIN.split(',') }));
app.use(express.json({ limit: '1mb' }));
if (process.env.NODE_ENV !== 'production') app.use(morgan('dev'));

const health = async (req, res) => {
  try {
    await pool.query('SELECT 1');
    success(res, { status: 'ok', database: 'connected', timestamp: new Date().toISOString() });
  } catch (err) {
    console.error('[health]', err.code, err.message);
    error(res, 'INTERNAL_ERROR', 'Database tidak terhubung', 503);
  }
};

const api = express.Router();
api.get('/health', health);
api.use('/auth', require('./routes/auth.routes'));
api.use('/menus', require('./routes/menu.routes'));
api.use('/operational', require('./routes/operational.routes'));
api.use('/orders', require('./routes/order.routes'));
api.use('/dashboard', require('./routes/dashboard.routes'));

app.get('/health', health);
app.use('/api/v1', api);
app.use('/api', api); // alias buat FE
app.use(require('./middleware/notFound'));
app.use(require('./middleware/errorHandler'));
module.exports = app;