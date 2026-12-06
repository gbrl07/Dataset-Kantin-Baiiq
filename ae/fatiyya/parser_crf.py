"""
parser_crf.py — Model 1 AI Order Parser Kantin Baiiq (kode inferensi + pelatihan final).

Isi modul ini SAMA dengan fungsi-fungsi di 6_model_crf.ipynb (bagian 1, 2, 3, 4d). Notebook bagian 8
memeriksa kesamaannya (fitur & post-processing harus identik untuk semua baris dev).
Kalau mengubah aturan di notebook, ubah juga di sini (atau sebaliknya), lalu jalankan ulang bagian 8.

Alur:  teks -> tokenisasi -> fitur -> CRF (tag BIO) -> post-processing (JSON)
                                                  -> Tahap 1 (pesanan atau bukan) -> gerbang

Pemakaian (mis. di FastAPI):
    from parser_crf import ParserCRF
    model = ParserCRF.muat('model/model1_crf.joblib')
    model.parse("Bu pesan ayam bakar madu 2, sop kimlo 1")
"""
import re
import joblib
import numpy as np
import sklearn_crfsuite
from scipy.sparse import hstack, csr_matrix
from sklearn.pipeline import make_union
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

VERSI = '1.0.0'

# =============================================================================
# 1. Tokenisasi (identik dengan notebook 4)
# =============================================================================
POLA_TOKEN = re.compile(r"[^\W\d_]+²|\d+|[^\W\d_]+(?:[-'][^\W\d_]+)*|[^\w\s]", re.UNICODE)

def tokenisasi(teks):
    # list of (token, start, end, nomor_baris)
    hasil, baris, pos = [], 0, 0
    for m in POLA_TOKEN.finditer(teks):
        baris += teks.count('\n', pos, m.start())
        pos = m.start()
        hasil.append((m.group(), m.start(), m.end(), baris))
    return hasil

# =============================================================================
# 2. Fitur CRF
# =============================================================================
KAMUS_MENU = set('''ayam opor soto sop sup sayur tumis cah balado rendang semur pepes lele nila kembung tongkol bandeng
gurame udang cumi perkedel bakwan bala mendoan martabak tahu tempe jus juice nasi kerupuk krupuk sambal sambel ikan
telor telur kikil ceker iga tetelan gepuk teri jengkol pare kangkung bayam bayem genjer lodeh asem kimlo tekwan krecek
buntil bihun kwetiau mie fuyunghai sapo katsu bulgogi teriyaki manyung pari pakang cue salem dori pindang bawal jeniper
lemon jasuke pangsit bitter rawit ricebowl lontong liwet spagheti ketupat ktpt paket asin sepat oyong labu buncis jamur
ati ampla ampela dadar ceplok goreng grg bakar bkr madu penyet serundeng rica capcay orek bakso baso gule mangut urab
terong sawi toge kentang jagung acar kacang nangka mangga alpukat jambu
daging sapi putih usus bumbu kuning brokoli presto pesmol kalio gulai gule tiram saus kecap sirsak naga
betawi padang lada hitam'''.split())
KAMUS_CATATAN = set('paha dada sayap kepala pedas pedes kuah pisah dipisah atas bawah daging tanpa jangan gak tidak ga sedikit banyak'
                    ' gula bnyak bnyk banyakin susu pake pakai'.split())
KAMUS_LOGISTIK = set('''antar anter diantar dianter titip dititip gantung digantung ambil diambil kirim dikirim grab gojek
kurir ojol transfer tf trf bayar dibayar uang uangnya lunas alamat rumah warung mbr sevila takeshi bensi satpam pagar
rs jam jm dzuhur zuhur sore siang sekarang nanti blok blk'''.split())
SATUAN = set('porsi pcs bks bungkus box ekor potong ptg buah bh'.split())

def bentuk(t):
    s = re.sub(r'[A-Z]', 'X', t); s = re.sub(r'[a-z]', 'x', s); s = re.sub(r'\d', 'd', s)
    return re.sub(r'(.)\1+', r'\1', s)

def info_konteks(tok):
    n = len(tok); kedalaman = 0; hasil = []
    for i, (t, s, e, b) in enumerate(tok):
        if t == '(':
            kedalaman += 1
        awal = i == 0 or tok[i - 1][3] != b
        akhir = i == n - 1 or tok[i + 1][3] != b
        hasil.append({'kurung': kedalaman > 0 and t not in '()', 'awal': awal, 'akhir': akhir})
        if t == ')':
            kedalaman = max(0, kedalaman - 1)
        if akhir:
            kedalaman = 0
    sudah = set()
    for i, (t, s, e, b) in enumerate(tok):
        h = hasil[i]
        h['nomor_urut'] = t.isdigit() and h['awal'] and i + 1 < n and tok[i + 1][0] in '.)' and tok[i + 1][3] == b
        h['nempel'] = t.isdigit() and i > 0 and tok[i - 1][2] == s and tok[i - 1][0][0].isalpha()
        h['awal_isi'] = t[0].isalpha() and b not in sudah
        if t[0].isalpha():
            sudah.add(b)
    return hasil

def fitur_token(tok, ktx, i, set_fitur='lengkap'):
    t = tok[i][0]; w = t.lower()
    f = {'bias': 1.0, 'w': w}
    for d in (-1, 1):
        j = i + d
        f[f'w[{d:+d}]'] = tok[j][0].lower() if 0 <= j < len(tok) else ('<BOS>' if d < 0 else '<EOS>')
    if set_fitur == 'dasar':
        return f
    f.update({
        'suf3': w[-3:], 'pre3': w[:3], 'bentuk': bentuk(t),
        'angka': t.isdigit(), 'angka_kecil': t.isdigit() and int(t) <= 20,
        'kapital': t[:1].isupper(), 'tanda_baca': not t[0].isalnum(),
        'dalam_kurung': ktx[i]['kurung'], 'awal_baris': ktx[i]['awal'], 'akhir_baris': ktx[i]['akhir'],
        'kamus_menu': w in KAMUS_MENU, 'kamus_catatan': w in KAMUS_CATATAN,
        'kamus_logistik': w in KAMUS_LOGISTIK, 'satuan': w in SATUAN,
        'simbol_tunjuk': '👆' in t, 'bintang': t == '*', 'plus': t == '+',
        'nomor_urut': ktx[i]['nomor_urut'], 'nempel_huruf': ktx[i]['nempel'], 'awal_isi_baris': ktx[i]['awal_isi'],
    })
    for d in (-2, -1, 1, 2):
        j = i + d
        if 0 <= j < len(tok):
            tj = tok[j][0]; wj = tj.lower()
            f[f'angka[{d:+d}]'] = tj.isdigit()
            f[f'kamus_menu[{d:+d}]'] = wj in KAMUS_MENU
            f[f'kamus_catatan[{d:+d}]'] = wj in KAMUS_CATATAN
            f[f'satuan[{d:+d}]'] = wj in SATUAN
            f[f'tunjuk[{d:+d}]'] = '👆' in tj
            if abs(d) == 2:
                f[f'w[{d:+d}]'] = wj
            f[f'sebaris[{d:+d}]'] = tok[j][3] == tok[i][3]
    return f

def fitur_kalimat(r, set_fitur='lengkap'):
    ktx = info_konteks(r['tok'])
    return [fitur_token(r['tok'], ktx, i, set_fitur) for i in range(len(r['tok']))]

# =============================================================================
# 3. Post-processing: tag BIO -> JSON (kontrak README §5.1)
# =============================================================================
def ambil_span(tags):
    span, cur = [], None
    for i, g in enumerate(list(tags) + ['O']):
        if g.startswith('B-') or g == 'O' or (g.startswith('I-') and (cur is None or cur[0] != g[2:])):
            if cur: span.append(tuple(cur)); cur = None
            if g.startswith('B-') or g.startswith('I-'):
                cur = [g[2:], i, i + 1]
        else:
            cur[2] = i + 1
    return span

SETELAH_HARGA = re.compile(r'\s*(?:k|rb|ribu|rebu)\b', re.I)
POLA_NOMINAL = re.compile(r'\b\d+\s*(?:k|rb|ribu|rebu)\b|\brp\.?\s*\d', re.I)
POLA_BERSYARAT = re.compile(r'\b(?:kalau|kalo|klo|kl|jika)\s+(?:masih\s+|msh\s+)?ada\b', re.I)
POLA_POTONGAN = re.compile(r'\b(?:paha|dada|sayap|kepala|ceker|atas|bawah)\b', re.I)
ANGKA_BUKAN_HARGA = re.compile(r'\b(\d+)\b(?!\s*(?:k|rb|ribu|rebu)\b)', re.I)

KATA_AWAL_PENGISI = {'mau', 'pesan', 'pesen', 'psn', 'order', 'bu', 'teh', 'tolong', 'ok', 'oke', 'ya'}
KATA_AKHIR_PENGISI = {'nya', 'ya', 'yaa', 'yah', 'aja', 'ajah', 'deh', 'yg', 'yang', 'itu'}
PENGHUBUNG = {'sama', 'dan'}
KATA_POTONGAN = {'paha', 'dada', 'sayap', 'kepala', 'ceker', 'atas', 'bawah', 'daging'}

def bukan_pesanan():
    return {'is_order': False, 'nama_pemesan': None, 'items': [], 'catatan_transaksi': None,
            'needs_review': False, 'alasan_review': None}

def pecah_menu(tok, a, b):
    seg, cur = [], []
    for k in range(a, b):
        w = tok[k][0].lower()
        if cur and (tok[k][3] != tok[cur[-1]][3] or w in PENGHUBUNG):
            seg.append(cur); cur = []
        if w not in PENGHUBUNG:
            cur.append(k)
    if cur: seg.append(cur)
    hasil = []
    for sg in seg:
        while sg and (tok[sg[0]][0].lower() in KATA_AWAL_PENGISI or not tok[sg[0]][0][0].isalnum()): sg = sg[1:]
        while sg and (tok[sg[-1]][0].lower() in KATA_AKHIR_PENGISI or not tok[sg[-1]][0][0].isalnum()): sg = sg[:-1]
        if any(tok[k][0][0].isalpha() for k in sg):
            hasil.append((sg[0], sg[-1] + 1))
    return hasil

def ke_json(r, tags, pengirim=None):
    tok, teks = r['tok'], r['teks']
    ktx = info_konteks(tok)
    potong = lambda a, b: teks[tok[a][1]:tok[b - 1][2]].strip(' *-:=.,')
    span = ambil_span(tags)
    items, logistik, nama = [], [], None
    for lab, a, b in span:
        if lab == 'MENU':
            for a2, b2 in pecah_menu(tok, a, b):
                nama_menu = re.sub(r'\s*\+\s*', ' + ', potong(a2, b2))
                items.append({'nama_menu': nama_menu, 'a': a2, 'b': b2, 'baris': tok[a2][3],
                              'qty': None, 'sub': [], 'cat': []})

    def menu_untuk_qty(a, b):
        kosong = [it for it in items if it['baris'] == tok[a][3] and it['qty'] is None]
        sebelum = [it for it in kosong if it['b'] <= a]
        if sebelum: return max(sebelum, key=lambda it: it['b'])
        sesudah = [it for it in kosong if it['a'] >= b]
        if sesudah: return min(sesudah, key=lambda it: it['a'])
        if not any(it['baris'] == tok[a][3] for it in items):
            prev = [it for it in items if it['a'] < a][-1:]
            if prev and prev[0]['qty'] is None: return prev[0]
        return None

    def menu_untuk_catatan(a, b):
        kand = [it for it in items if it['baris'] == tok[a][3]] or [it for it in items if it['a'] < a][-1:]
        if not kand: return None
        return min(kand, key=lambda it: min(abs(a - it['b']), abs(it['a'] - b)))

    span_qty = [(a, b) for lab, a, b in span if lab == 'QTY']
    for lab, a, b in span:
        s = potong(a, b)
        if lab == 'QTY':
            angka = re.findall(r'\d+', s)
            if not angka or SETELAH_HARGA.match(teks[tok[b - 1][2]:]):
                continue
            if ktx[a]['nomor_urut']:
                continue
            if ktx[a]['nempel']:
                lanjut = [c for c, _ in span_qty if c > a and tok[c][3] == tok[a][3]]
                if lanjut and not any(a < it['a'] < lanjut[0] for it in items):
                    continue
            if a > 0 and tok[a - 1][0].lower() in KATA_POTONGAN and tok[a - 1][3] == tok[a][3]:
                it = menu_untuk_catatan(a, b)
                if it is not None: it['sub'].append(int(angka[0]))
                continue
            it = menu_untuk_qty(a, b)
            if it is not None:
                it['qty'] = int(angka[0])
        elif lab == 'NOTE':
            it = menu_untuk_catatan(a, b)
            if it is not None: it['cat'].append(s)
        elif lab == 'LOGISTIC':
            logistik.append(s)
        elif lab == 'NAME' and nama is None:
            nama = re.sub(r'[*👆]', '', s).strip()

    hasil = []
    for it in items:
        q = it['qty']
        if q is None:
            sub = it['sub'] + [int(x) for c in it['cat'] if POLA_POTONGAN.search(c) for x in ANGKA_BUKAN_HARGA.findall(c)]
            q = sum(sub) if sub else 1
        hasil.append({'nama_menu': it['nama_menu'], 'jumlah_porsi': q, 'catatan_item': ', '.join(it['cat']) or None})

    alasan = []
    if POLA_NOMINAL.search(teks):   alasan.append('ada nominal rupiah')
    if POLA_BERSYARAT.search(teks): alasan.append('pesanan bersyarat')
    if not hasil:
        return bukan_pesanan()
    return {'is_order': True, 'nama_pemesan': nama or pengirim, 'items': hasil,
            'catatan_transaksi': '; '.join(logistik) or None,
            'needs_review': bool(alasan), 'alasan_review': '; '.join(alasan) or None}

# =============================================================================
# 4. Tahap 1: pesanan atau bukan (TF-IDF + fitur dari CRF, stacking)
# =============================================================================
def bersih(t):
    return re.sub(r'\d+', ' 0 ', t.lower())

def buat_tfidf():
    return make_union(
        TfidfVectorizer(preprocessor=bersih, ngram_range=(1, 2), sublinear_tf=True),
        TfidfVectorizer(preprocessor=bersih, analyzer='char_wb', ngram_range=(3, 5), min_df=2, sublinear_tf=True))

POLA_RALAT = re.compile(r'\b(ganti|ralat|batal|gak jadi|ga jadi|nggak jadi)\b')
POLA_TANYA_STOK = re.compile(r'\b(msh|masih)\s+(ada|bisa)\b|\bada\s*(ga|gak|nggak)?\s*\?')
POLA_NIAT_PESAN = re.compile(r'\b(pesan|pesen|psn|order|mau|tambah)\b')
BOBOT_TAMBAHAN = 3

def fitur_tambahan(r, pred_crf):
    t = r['teks'].lower()
    return [min(len(pred_crf['items']), 6) / 6,
            float(bool(re.search(r'\d', t))),
            float('?' in t),
            float(bool(POLA_RALAT.search(t))),
            float(bool(POLA_TANYA_STOK.search(t))),
            float(bool(POLA_NIAT_PESAN.search(t)))]

def matriks(vec, data, pred_crf, fit, pakai_crf=True):
    teks = [r['teks'] for r in data]
    X = vec.fit_transform(teks) if fit else vec.transform(teks)
    if pakai_crf:
        tambahan = csr_matrix([fitur_tambahan(r, p) for r, p in zip(data, pred_crf)]) * BOBOT_TAMBAHAN
        X = hstack([X, tambahan]).tocsr()
    return X

# =============================================================================
# 5. Model lengkap
# =============================================================================
class ParserCRF:
    """Model 1 lengkap: Tahap 1 (classifier) + Tahap 2 (CRF) + Tahap 3 (post-processing)."""

    def __init__(self, crf, vec, clf, info=None, ambang=0.5):
        self.crf, self.vec, self.clf = crf, vec, clf
        self.info = info or {}
        self.ambang = ambang

    @classmethod
    def latih(cls, data, pred_crf_oof, c1=0.1, c2=0.1, C=1.0, ambang=0.5, info=None):
        """
        data         : list dict {'teks', 'tags', 'is_order'} (mis. dev.jsonl)
        pred_crf_oof : prediksi JSON CRF out-of-fold untuk tiap baris data (urutan sama) — dipakai
                       sebagai fitur Tahap 1 (stacking). JANGAN pakai prediksi dari CRF yang dilatih
                       di baris yang sama, karena hasilnya terlalu bagus dan classifier belajar dari data palsu.
        """
        data = [dict(r, tok=r.get('tok') or tokenisasi(r['teks'])) for r in data]
        crf = sklearn_crfsuite.CRF(algorithm='lbfgs', c1=c1, c2=c2, max_iterations=200, all_possible_transitions=True)
        crf.fit([fitur_kalimat(r) for r in data], [r['tags'] for r in data])
        vec = buat_tfidf()
        X = matriks(vec, data, pred_crf_oof, fit=True)
        clf = LogisticRegression(class_weight='balanced', C=C, max_iter=2000).fit(X, [r['is_order'] for r in data])
        info = dict(info or {}, versi=VERSI, c1=c1, c2=c2, C=C, ambang=ambang, n_latih=len(data))
        return cls(crf, vec, clf, info, ambang)

    def simpan(self, path):
        joblib.dump({'crf': self.crf, 'vec': self.vec, 'clf': self.clf, 'info': self.info, 'ambang': self.ambang}, path)

    @classmethod
    def muat(cls, path):
        d = joblib.load(path)
        return cls(d['crf'], d['vec'], d['clf'], d['info'], d['ambang'])

    def parse_detail(self, teks, pengirim=None):
        """Seperti parse(), ditambah probabilitas Tahap 1 dan tag BIO (untuk debugging / analisis)."""
        teks = str(teks or '')
        r = {'teks': teks, 'tok': tokenisasi(teks)}
        if not r['tok']:
            return bukan_pesanan(), 0.0, []
        tags = self.crf.predict_single(fitur_kalimat(r))
        pred = ke_json(r, tags, pengirim)
        proba = float(self.clf.predict_proba(matriks(self.vec, [r], [pred], fit=False))[0, 1])
        return (pred if proba >= self.ambang else bukan_pesanan()), proba, list(tags)

    def parse(self, teks, pengirim=None):
        """teks pesan WA -> JSON sesuai kontrak README §5.1."""
        return self.parse_detail(teks, pengirim)[0]
