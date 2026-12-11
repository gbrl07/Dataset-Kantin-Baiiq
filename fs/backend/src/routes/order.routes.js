const router = require('express').Router();
const c = require('../controllers/order.controller');
const auth = require('../middleware/auth');
const validate = require('../middleware/validate');
const requireRole = require('../middleware/requireRole');
const v = require('../validators/order.schema');
const { idParam } = require('../validators/common');

router.get('/', auth, validate({ query: v.listOrdersQuery }), c.list);
router.get('/:id', auth, validate({ params: idParam }), c.get);
router.post('/confirm', auth, validate({ body: v.confirmSchema }), c.confirm);
router.put('/:id/confirm', auth, validate({ params: idParam, body: v.confirmExistingSchema }), c.confirmExisting);
router.post('/:id/cancel', auth, validate({ params: idParam }), requireRole('owner'), c.cancel);
router.patch('/:id/status-dapur', auth, validate({ params: idParam, body: v.statusDapurSchema }), c.statusDapur);
router.post('/parse', auth, validate({ body: v.parseSchema }), c.parse);
module.exports = router;