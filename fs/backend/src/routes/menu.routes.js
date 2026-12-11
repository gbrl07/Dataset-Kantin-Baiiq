const router = require('express').Router();
const c = require('../controllers/menu.controller');
const auth = require('../middleware/auth');
const validate = require('../middleware/validate');
const requireRole = require('../middleware/requireRole');
const v = require('../validators/menu.schema');
const { idParam } = require('../validators/common');

router.get('/', auth, validate({ query: v.listMenusQuery }), c.list);
router.post('/', auth, validate({ body: v.createMenuSchema }), c.create);
router.post('/bulk', auth, validate({ body: v.bulkMenusSchema }), c.bulkCreate);
router.put('/:id', auth, validate({ params: idParam, body: v.updateMenuSchema }), c.update);
router.delete('/:id', auth, validate({ params: idParam }), requireRole('owner'), c.remove);
module.exports = router;