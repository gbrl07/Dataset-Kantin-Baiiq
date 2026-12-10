// Satu-satunya tempat FE tahu URL backend. [BARU] = belum ada di kontrak awal (lihat ../backend-tambahan).
import client from './client';

export const api = {
  login: (body) => client.post('/auth/login', body), // [BARU]
  register: (body) => client.post('/auth/register', body), // [BARU]

  getMenus: (tanggal) => client.get('/menus', { params: { tanggal } }),
  createMenusBulk: (body) => client.post('/menus/bulk', body), // [BARU]
  createMenu: (body) => client.post('/menus', body),
  updateMenu: (id, body) => client.put(`/menus/${id}`, body),
  deleteMenu: (id) => client.delete(`/menus/${id}`),
  setOperational: (tanggal, body) => client.put(`/operational/${tanggal}`, body),

  parseOrder: (body) => client.post('/orders/parse', body),
  createOrder: (body) => client.post('/orders/confirm', body),
  confirmOrder: (id, body) => client.put(`/orders/${id}/confirm`, body),
  getOrders: (params) => client.get('/orders', { params }),
  getOrder: (id) => client.get(`/orders/${id}`),
  cancelOrder: (id) => client.post(`/orders/${id}/cancel`),
  setStatusDapur: (id, status_dapur) => client.patch(`/orders/${id}/status-dapur`, { status_dapur }), // [BARU]
  getSummary: (tanggal) => client.get('/dashboard/summary', { params: { tanggal } }),
};
