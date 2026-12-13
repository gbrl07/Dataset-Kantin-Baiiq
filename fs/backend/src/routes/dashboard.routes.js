const router = require('express').Router();
const c = require('../controllers/dashboard.controller');
const auth = require('../middleware/auth');
const validate = require('../middleware/validate');
const { dashboardQuery, generateSummarySchema } = require('../validators/dashboard.schema');

router.get('/summary', auth, validate({ query: dashboardQuery }), c.summary);
router.post('/generate-summary', auth, validate({ body: generateSummarySchema }), c.generateSummary);
module.exports = router;