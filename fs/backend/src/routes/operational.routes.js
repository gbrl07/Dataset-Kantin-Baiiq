const router = require('express').Router();
const c = require('../controllers/operational.controller');
const auth = require('../middleware/auth');
const validate = require('../middleware/validate');
const { tanggalParam } = require('../validators/common');
const { operationalSchema } = require('../validators/operational.schema');

router.put('/:tanggal', auth, validate({ params: tanggalParam, body: operationalSchema }), c.set);
module.exports = router;