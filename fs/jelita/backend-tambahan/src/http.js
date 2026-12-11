// Format response mengikuti kontrak: {success, data} / {success:false, error}
export class HttpError extends Error {
  constructor(status, code, message) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export const handle = (fn, okStatus = 200) => async (req, res) => {
  try {
    res.status(okStatus).json({ success: true, data: await fn(req) });
  } catch (e) {
    const known = e instanceof HttpError;
    if (!known) console.error(e);
    res.status(known ? e.status : 500).json({
      success: false,
      error: { code: known ? e.code : 'INTERNAL_ERROR', message: known ? e.message : 'Terjadi kesalahan di server.', details: null },
    });
  }
};
