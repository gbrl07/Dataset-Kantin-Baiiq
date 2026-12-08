"""Modul preprocessing teks WhatsApp dan kamus normalisasi kuliner Kantin Baiiq MBR."""

from __future__ import annotations

import re
from typing import Optional

AKUN_STAF: set[str] = {"Afri Kantin Baiiq MBR", "Pelanggan_5", "Pelanggan_15"}

# Kamus normalisasi singkatan & ortografi lokal (dari 2b_prelabeling_ground_truth.ipynb + varian aman)
KAMUS_NORMALISASI_MENU: list[tuple[str, str]] = [
    (r"\baym\b", "ayam"),
    (r"\bgrg\b|\bgr\b", "goreng"),
    (r"\bbkr\b", "bakar"),
    (r"\bcb\s*ijo\b", "cabe ijo"),
    (r"\bprekedel\b|\bperkadel\b|\bpergedel\b|\bperkdel\b", "perkedel"),
    (r"\bote2\b|\bote-ote\b|\bbala2\b|\bbala-bala\b", "bakwan udang"),
    (r"\bbkwan\b", "bakwan"),
    (r"ba'wan", "bakwan"),
    (r"\btelor\b", "telur"),
    (r"\bsambel\b|\bsambrl\b", "sambal"),
    (r"\bteriyak+i\b|\bteriaki\b", "teriyaki"),
    # 'goreng' ikut ditangkap agar "ayam goreng serundeng" tidak menjadi "ayam goreng ayam goreng serundeng";
    # serundeng dengan olahan/bahan lain ("ayam bakar serundeng", "tempe serundeng") dibiarkan apa adanya
    (
        r"(?<!bakar )(?<!tempe )(?<!tahu )(?<!sapi )(?<!daging )(?<!ikan )"
        r"\b(?:ayam\s+)?(?:goreng\s+)?serundeng\b",
        "ayam goreng serundeng",
    ),
    (r"(?:ayam\s+)?penyet(?:\s+cabe\s+ijo)?\b", "ayam penyet cabe ijo"),
    (r"\bkwetiau(?:\s+goreng)?\b", "kwetiau goreng spesial"),
    (r"\balupakat\b", "alpukat"),
    (r"\bayam\s+rica(?:[\-\s]*rica|2)?\b", "ayam rica-rica"),
    (r"\bcap\s*cay\b", "capcay"),
    (r"\boreg\b", "orek"),
    (r"\bbaso\b", "bakso"),
    (r"\bsaos\b", "saus"),
    (r"\bikan\s+kembung\b", "kembung"),
    (r"\bsopbakso\b", "sop bakso"),
    (r"\bsopiga\b", "sop iga"),
    (r"\bkerecek\b", "krecek"),
    (r"\bthu\b", "tahu"),
    (r"\bpnjng\b", "panjang"),
]

# Pola catatan khusus (dari 2b_prelabeling_ground_truth.ipynb, diperluas dengan varian kondisional & nominal)
POLA_CATATAN = re.compile(
    r"(\([^)]+\)|paha\s*(?:atas|bawah)?|dada(?:\s*daging)?|sayap|kepala|"
    r"kuah\s*(?:pisah|dipisah|banyak|banyakin)?|pisah\s*kuah|"
    r"tidak\s*pedas|gak\s*pedas|ga\s*pedas|pedas|pedes|"
    r"titip\s*[\w\s]+|gantung\s*[\w\s]+|diambil\s*[\w\s]+|kirim\s*[\w\s]+)",
    flags=re.IGNORECASE,
)

# Kata kunci validasi entitas menu (dari cleaning_dan_kategorisasi.ipynb)
KATA_MENU_RE = re.compile(
    r"(?:ayam|aym|opor|soto|sop|sayur|tumis|cah|balado|rendang|semur|pepes|lele|nila|"
    r"kembung|tongkol|bandeng|gurame|udang|cumi|perkedel|prekedel|perkadel|pergedel|"
    r"perkdel|bakwan|bkwan|bala|mendoan|martabak|tahu|thu|tempe|jus|juice|nasi|"
    r"kerupuk|krupuk|sambal|sambel|ikan|telor|telur|kikil|ceker|iga|tetelan|gepuk|"
    r"teri|jengkol|pare|kangkung|bayam|bayem|genjer|lodeh|asem|kimlo|tekwan|krecek|"
    r"kerecek|buntil|bihun|kwetiau|mie|fuyunghai|sapo|katsu|bulgogi|teriyaki|"
    r"manyung|pari|pakang|cue|salem|dori|pindang|bawal|jeniper|lemon|jasuke|"
    r"pangsit|bitter|rawit|kuah|paha|dada|sayap|ricebowl|lontong|liwet|spagheti|"
    r"ketupat|ktpt|asin|sepat|oyong|labu|buncis|jamur|ati|ampla|ampela|dadar|"
    r"ceplok|goreng|grg|bakar|bkr|serundeng|penyet|rica|capcay|orek|oreg|bakso|baso)",
    flags=re.IGNORECASE,
)

POLA_FILTER_PII_NON_ORDER = re.compile(
    r"(?:\+62|628|08)\d[\d\-\s]{6,}|https?://|www\.|"
    r"resepsi pernikahan|selamat hari raya idul fitri|selamat idul fitri|"
    r"taqoballahu|minal aidin|innalillahi|innaalillaahi|husnul khatimah",
    flags=re.IGNORECASE,
)

POLA_ESTAFET_RE = re.compile(
    r"(?:list\s+sarapan|silahkan\s+(?:di\s*)?lanjut|mangga\s+(?:di\s*)?lanjut|"
    r"yang\s+minat\s+silahkan\s+list|assalamualaikum\s+pelanggan\s+kantin\s+baiiq)",
    flags=re.IGNORECASE,
)

POLA_RUPIAH_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:k|rb|ribu)\b",
    flags=re.IGNORECASE,
)

POLA_KONDISIONAL_RE = re.compile(
    r"\b(?:jika|kalau|kalo|kl|klo)\s+(?:masih\s+)?ada\b|"
    r"\bmsh\s+ada\s+kah\b|\bmasih\s+ada\s+(?:kah|ga|gak|ngga)\b",
    flags=re.IGNORECASE,
)

POLA_LOGISTIK_RE = re.compile(
    r"(?:\b(?:di)?titip\b|\b(?:di)?ambil\b|\b(?:di)?antar\b|\b(?:di)?kirim\b|"
    r"\b(?:di)?gantung\b|\bpagar\b|\bsatpam\b|\btransfer\b|\bditransfer\b|\btrf\b|\btf\b|"
    r"\bgrab\b|\balamat\b|\bblok\b|\bblk\b|\bmbr\b|\bsevila\b|\btakeshi\b|\bbensi\b|"
    r"\bsiiha\b|\baula\b|\bbbia\b|\bjl\.?\s*juanda\b)",
    flags=re.IGNORECASE,
)

POLA_ANAFORA_RE = re.compile(
    r"^(?:mau\s+ya|ya\s+(?:ibu|bu)|yg\s+itu|yang\s+itu|sama\s+itu)",
    flags=re.IGNORECASE,
)

SATUAN_PORSI: set[str] = {
    "porsi", "pcs", "bungkus", "bks", "box", "ekor", "potong", "ptg",
    "pack", "cup", "gelas", "btl", "botol", "kotak", "bh", "buah",
}

_UNIT_ATTACHED_RE = re.compile(
    r"^(\d+)(porsi|pcs|bungkus|bks|box|ekor|potong|ptg|pack|cup|gelas|btl|botol|kotak)$",
    flags=re.IGNORECASE,
)
_BLOCK_CODE_RE = re.compile(r"^[a-zA-Z]{1,3}\d+/\d+$|^\d+/\d+$")
_TIME_NUM_RE = re.compile(r"^\d{1,2}[.:]\d{2}$")


def clean_waktu(waktu: Optional[str]) -> str:
    """Membersihkan karakter Narrow No-Break Space (\\u202f) pada kolom Waktu."""
    if waktu is None:
        return ""
    return str(waktu).replace("\u202f", " ").replace("\xa0", " ").strip()


def clean_message_text(text: Optional[str]) -> str:
    """Membersihkan artefak WhatsApp sambil menjaga struktur baris dan simbol bermakna."""
    if text is None:
        return ""
    t = str(text)
    t = t.replace("<This message was edited>", "")
    t = t.replace("\u202f", " ").replace("\xa0", " ")
    t = t.replace("²", "2")
    # Normalisasi spasi horizontal tanpa menghapus newline
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in t.splitlines()]
    lines = [ln for ln in lines if ln]
    return "\n".join(lines)


def normalize_for_group(text: Optional[str]) -> str:
    """Normalisasi string untuk deteksi duplikat identik anti-leakage."""
    t = clean_message_text(text).lower()
    return re.sub(r"\s+", " ", t).strip()


def apply_lexical_normalization(teks: str) -> str:
    """Menerapkan kamus normalisasi kuliner secara case-insensitive."""
    t = clean_message_text(teks).lower()
    # Tangani typo titik di tengah nama menu seperti "Ayam.penyet"
    t = re.sub(r"(?<=[a-z])\.(?=[a-z])", " ", t)
    for pola, ganti in KAMUS_NORMALISASI_MENU:
        t = re.sub(pola, ganti, t, flags=re.IGNORECASE)
    # Hindari duplikasi "ayam ayam goreng serundeng" jika "ayam" muncul dua kali berturutan
    t = re.sub(r"\bayam\s+ayam\b", "ayam", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def norm_nama_menu(teks: str) -> str:
    """Membersihkan prefix penomoran dan menormalisasi ejaan nama menu ke format Title Case baku."""
    t = clean_message_text(teks).lower()
    # Hapus bullet/penomoran awal baris ("1.", "2)", "-", "*")
    t = re.sub(r"^[\d]+[\.\)]\s*", "", t)
    t = re.sub(r"^[\-\*\•]+\s*", "", t)
    # Hapus sisa kata pembuka pesan bila terbawa
    t = re.sub(
        r"^(?:bu|teh|maiq|mamiq|mam|mba)?\s*(?:mau\s+)?(?:pesan|pesen|pesannya|order|tambah|tambahan)\s*[:\-]?\s*",
        "",
        t,
        flags=re.IGNORECASE,
    ).strip()
    t = apply_lexical_normalization(t)
    # Rapikan spasi di sekitar '+' untuk menu paket
    t = re.sub(r"\s*\+\s*", " + ", t)
    t = re.sub(r"\s+", " ", t).strip(" :-,.")
    if not t:
        return ""
    titled = t.title()
    # Pastikan penghubung paket tetap rapi dan singkatan seperti 'Ijo' / 'Bbia' konsisten
    titled = re.sub(r"\s*\+\s*", " + ", titled)
    return titled


def tokenize_message(text: Optional[str]) -> list[str]:
    """
    Tokenisasi sadar-struktur WhatsApp:
    - Menjaga jeda baris sebagai token '<NL>'
    - Memisahkan tanda baca struktural '(', ')', ',', ':', '*', '+', '👆', '?', '!'
    - Memisahkan angka+satuan ('2bks' -> ['2', 'bks'])
    - Menjaga nominal ('10k', '20k'), jam ('11.30'), dan kode blok ('F9/33', 'C8/1') tetap utuh.
    """
    cleaned = clean_message_text(text)
    if not cleaned:
        return []

    tokens: list[str] = []
    lines = cleaned.split("\n")
    for line_idx, line in enumerate(lines):
        if line_idx > 0:
            tokens.append("<NL>")

        # Pisahkan emoji penunjuk & simbol kurung/bintang/koma/tanda tanya/plus
        spaced = line.replace("👆", " 👆 ")
        spaced = re.sub(r"([\(\)\[\],*+?!])", r" \1 ", spaced)
        # Pisahkan ':' kecuali dalam format jam HH:MM
        spaced = re.sub(r"(?<!\d):|:(?!\d)", " : ", spaced)

        for raw_tok in spaced.split():
            # Pertahankan kode blok seperti F9/33, C8/1, atau 10/11
            if _BLOCK_CODE_RE.match(raw_tok):
                tokens.append(raw_tok)
                continue

            # Jika ada '/' di luar kode blok (misal "Nasi/Bihun" atau "10k/Opor"), pecah di '/'
            sub_parts = [raw_tok]
            if "/" in raw_tok:
                sub_parts = [p for p in re.split(r"(/)", raw_tok) if p]

            for part in sub_parts:
                if part == "/":
                    tokens.append("/")
                    continue
                # Tangani penomoran awal seperti "1." atau "2." -> ["1", "."]
                m_numdot = re.match(r"^(\d+)\.$", part)
                if m_numdot:
                    tokens.append(m_numdot.group(1))
                    tokens.append(".")
                    continue
                # Pisahkan angka+satuan porsi ("2bks" -> ["2", "bks"]), tapi bukan "10k" / "20k"
                m_unit = _UNIT_ATTACHED_RE.match(part)
                if m_unit:
                    tokens.append(m_unit.group(1))
                    tokens.append(m_unit.group(2))
                    continue
                # Strip titik di tepi kata biasa (misal "Nuhun." atau "Ayam.penyet")
                if _TIME_NUM_RE.match(part) or re.match(r"^[a-zA-Z]\.$", part):
                    tokens.append(part)
                    continue
                if "." in part and not re.match(r"^\d+\.\d+$", part):
                    pieces = [p for p in re.split(r"(\.)", part) if p]
                    tokens.extend(pieces)
                    continue
                tokens.append(part)

    return [t for t in tokens if t]


def extract_structural_features_dict(pesan: str, pengirim: Optional[str] = None) -> dict[str, float]:
    """Mengekstrak fitur numerik/struktural domain untuk Stage 1 Order Classifier."""
    cleaned = clean_message_text(pesan)
    lower = cleaned.lower()

    # Bersihkan angka kata ulang ('anak2', 'ibu2', 'bala2') dan format jam ('11.30', 'jam 1')
    no_redup = re.sub(r"[a-z]+2\b", "", lower)
    no_time = re.sub(r"\b(?:jam|jm|pukul)\s*\d{1,2}(?:[.:]\d{2})?\b", "", no_redup)
    no_time = re.sub(r"\b\d{1,2}[.:]\d{2}\b", "", no_time)
    no_block = re.sub(r"\b(?:blok|blk)?\s*[a-z]{1,2}\s*\d+(?:/\d+)?\b", "", no_time)
    no_hijri = re.sub(r"\b14\d{2}\s*h\b", "", no_block)

    digits = re.findall(r"\b\d+\b", no_hijri)
    menu_hits = len(KATA_MENU_RE.findall(lower))
    lines = [ln for ln in cleaned.split("\n") if ln.strip()]

    has_question = 1.0 if "?" in cleaned else 0.0
    has_estafet = 1.0 if POLA_ESTAFET_RE.search(lower) else 0.0
    has_pii_non_order = 1.0 if POLA_FILTER_PII_NON_ORDER.search(lower) else 0.0
    has_order_verb = 1.0 if re.search(r"\b(?:pesan|pesen|mau|order|tambah|tambahan|list)\b", lower) else 0.0
    has_clarify_cue = 1.0 if re.search(
        r"\b(?:maksudnya|bukan|jd|jadi|apa\s+jadi|kapan|belum|blom|salam\s+kenal|uangnya|kemaren)\b",
        lower,
    ) else 0.0
    has_avail_question = 1.0 if (has_question and re.search(r"\b(?:ada|masih|msh|bisa|ready|kah)\b", lower) and not re.search(r"\b(?:kalo|kl|klo|jika)\s+(?:masih\s+)?ada\b", lower)) else 0.0
    is_staff = 1.0 if (pengirim and str(pengirim).strip() in AKUN_STAF) else 0.0
    has_tag_up = 1.0 if "👆" in cleaned else 0.0
    has_rupiah = 1.0 if POLA_RUPIAH_RE.search(lower) else 0.0
    has_numbered_list = 1.0 if len(re.findall(r"(?m)^\s*\d+[\.\)]\s+", cleaned)) >= 2 else 0.0
    has_bullet_with_names = 1.0 if len(re.findall(r"(?m)^\s*\d+[\.\)]\s*(?:bu|pak|ma|teh|mbak|mba)\b", lower)) >= 2 else 0.0

    return {
        "char_len": float(len(cleaned)),
        "word_len": float(len(cleaned.split())),
        "line_count": float(len(lines)),
        "digit_count": float(len(digits)),
        "has_digit": 1.0 if digits else 0.0,
        "menu_hits": float(menu_hits),
        "has_menu": 1.0 if menu_hits > 0 else 0.0,
        "has_question": has_question,
        "has_estafet": has_estafet,
        "has_pii_non_order": has_pii_non_order,
        "has_order_verb": has_order_verb,
        "has_clarify_cue": has_clarify_cue,
        "has_avail_question": has_avail_question,
        "is_staff": is_staff,
        "has_tag_up": has_tag_up,
        "has_rupiah": has_rupiah,
        "has_numbered_list": has_numbered_list,
        "has_bullet_with_names": has_bullet_with_names,
    }
