const router = require('express').Router();
const c = require('../controllers/auth.controller');
const auth = require('../middleware/auth');
const validate = require('../middleware/validate');
const { loginSchema, registerSchema, changePasswordSchema } = require('../validators/auth.schema');

router.post('/login', validate({ body: loginSchema }), c.login);
router.post('/register', validate({ body: registerSchema }), c.register);
router.get('/me', auth, c.me);
router.put('/password', auth, validate({ body: changePasswordSchema }), c.changePassword);
module.exports = router;