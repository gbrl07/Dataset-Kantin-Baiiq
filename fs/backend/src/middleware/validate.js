const { AppError } = require('../utils/errors');

module.exports = (schemas) => (req, res, next) => {
  for (const part of ['params', 'query', 'body']) {
    if (!schemas[part]) continue;
    const { error, value } = schemas[part].validate(req[part] ?? {},
      { abortEarly: false, stripUnknown: true, convert: true });
    if (error) {
      const details = error.details.map((d) => ({ field: d.path.join('.'), message: d.message }));
      return next(new AppError(400, 'VALIDATION_ERROR', details[0].message, details));
    }
    req[part] = value;
  }
  next();
};