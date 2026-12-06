"""
evaluasi.py — Evaluator bersama untuk semua model AI Order Parser Kantin Baiiq.

Dipakai oleh: 5_baseline_dan_evaluator.ipynb, 6_model_crf.ipynb, 7_model_indobert.ipynb
Semua model WAJIB dinilai dengan fungsi `evaluasi()` yang sama agar perbandingannya adil.

Format prediksi (kontrak JSON, README §5.1):
{
  "is_order": bool,
  "nama_pemesan": str | None,
  "items": [{"nama_menu": str, "jumlah_porsi": int, "catatan_item": str | None}, ...],
  "catatan_transaksi": str | None
}
"""
import re
import numpy as np
import pandas as pd
from rapidfuzz import fuzz
from scipy.optimize import linear_sum_assignment

# ---------------------------------------------------------------------------
# 1. Normalisasi nama menu (kamus tim DS, 2b_prelabeling_ground_truth.ipynb)
#    Diterapkan ke label DAN prediksi, supaya "ayam penyet" == "Ayam Penyet Cabe Ijo".
# ---------------------------------------------------------------------------
KAMUS_NORMALISASI_MENU = {
    r'\baym\b': 'ayam',
    r'\bgrg\b': 'goreng',
    r'\bbkr\b': 'bakar',
    r'\bcb\s*ijo\b': 'cabe ijo',
    r'\bprekedel\b|\bperkadel\b|\bpergedel\b': 'perkedel',
    r'\bote2\b|\bote-ote\b|\bbala2\b|\bbala-bala\b|\bbala²|\bbala\b': 'bakwan udang',
    r"ba'wan": 'bakwan',
    r'\btelor\b': 'telur',
    r'\bsambel\b': 'sambal',
    r'\bteriyak+i\b|\bteriaki\b': 'teriyaki',
    r'(?:ayam\s+)?(?:goreng\s+)?serundeng\b': 'ayam goreng serundeng',
    r'(?:ayam\s+)?penyet(?:\s+cabe\s+ijo)?\b': 'ayam penyet cabe ijo',
    r'\bkwetiau(?:\s+goreng)?(?:\s+spesial)?\b': 'kwetiau goreng spesial',
    r'\balupakat\b': 'alpukat',
    r'\bayam\s+rica(?:[\-\s]*rica|²)?\b': 'ayam rica-rica',
    r'\bcap\s*cay\b': 'capcay',
    r'\boreg\b': 'orek',
    r'\bbaso\b': 'bakso',
    r'\bsaos\b': 'saus',
    r'\bikan\s+kembung\b': 'kembung',
}

def norm_menu(teks):
    t = str(teks).lower().strip()
    t = re.sub(r'^[\d\.\-\*\•]+\s*', '', t)
    for pola, ganti in KAMUS_NORMALISASI_MENU.items():
        t = re.sub(pola, ganti, t)
    t = re.sub(r'(\w+)nya\b', r'\1', t)          # "liwetnya" -> "liwet"
    t = re.sub(r'[^\w\s\-+]', ' ', t)
    return re.sub(r'\s+', ' ', t).strip()

def mirip_menu(a, b):
    """Skor 0-100 kemiripan dua nama menu setelah normalisasi."""
    return fuzz.token_sort_ratio(norm_menu(a), norm_menu(b))

AMBANG_MENU = 85

# ---------------------------------------------------------------------------
# 2. Catatan item vs catatan transaksi (logistik/pembayaran)
# ---------------------------------------------------------------------------
POLA_LOGISTIK = re.compile(
    r"\b(antar|anter|diantar|dianter|titip|dititip|gantung|digantung|ambil|diambil|kirim|dikirim|"
    r"grab|gojek|kurir|ojol|transfer|tf|bayar|dibayar|uang|uangnya|lunas|alamat|rumah|warung|"
    r"mbr|sevila|takeshi|bensi|satpam|pagar|rs|jam|jm|dzuhur|zuhur|sore|siang|sekarang|nanti)\b",
    re.IGNORECASE)

def jenis_catatan(teks_catatan):
    return "LOGISTIC" if POLA_LOGISTIK.search(str(teks_catatan)) else "NOTE"

# ---------------------------------------------------------------------------
# 3. Adapter: 1 baris CSV ground truth -> JSON emas (gold)
# ---------------------------------------------------------------------------
def gold_dari_baris(row):
    menu_str = str(row["Target_Menu"]).strip()
    if menu_str == "-":
        return {"is_order": False, "nama_pemesan": None, "items": [], "catatan_transaksi": None}
    menus = [m.strip() for m in menu_str.split("|")]
    qtys = [int(q) for q in str(row["Target_Jumlah_Porsi"]).split("|")]
    notes = [n.strip() for n in str(row["Target_Catatan_Khusus"]).split("|")]
    items, logistik = [], []
    for m, q, n in zip(menus, qtys, notes):
        item_notes = []
        for bagian in [b.strip() for b in n.split(",") if b.strip() and b.strip() != "-"]:
            (logistik if jenis_catatan(bagian) == "LOGISTIC" else item_notes).append(bagian)
        items.append({"nama_menu": m, "jumlah_porsi": q,
                      "catatan_item": ", ".join(item_notes) or None})
    return {"is_order": True,
            "nama_pemesan": str(row["Target_Nama_Pemesan"]).strip(),
            "items": items,
            "catatan_transaksi": "; ".join(dict.fromkeys(logistik)) or None}

# ---------------------------------------------------------------------------
# 4. Pencocokan item 1-ke-1 (Hungarian), mendukung menu duplikat dalam 1 pesanan
# ---------------------------------------------------------------------------
def cocokkan_item(items_gold, items_pred):
    """Mengembalikan list pasangan (i_gold, j_pred, skor) yang skornya >= AMBANG_MENU."""
    if not items_gold or not items_pred:
        return []
    S = np.array([[mirip_menu(g["nama_menu"], p["nama_menu"]) for p in items_pred] for g in items_gold])
    r, c = linear_sum_assignment(-S)
    return [(i, j, S[i, j]) for i, j in zip(r, c) if S[i, j] >= AMBANG_MENU]

def _f1(p, r):
    return 2 * p * r / (p + r) if p + r else 0.0

def _norm_nama(s):
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()

# ---------------------------------------------------------------------------
# 5. Evaluasi utama
# ---------------------------------------------------------------------------
def evaluasi(df_gt, prediksi, verbose=True):
    """
    df_gt    : DataFrame baris ground truth yang dievaluasi (kolom asli CSV + 'is_hard_negative' opsional)
    prediksi : list JSON prediksi, urutan sama dengan df_gt
    Mengembalikan (ringkasan_metrik: dict, detail_per_baris: DataFrame)
    """
    assert len(df_gt) == len(prediksi)
    tp_o = fp_o = fn_o = 0
    hn_total = hn_lolos = 0
    n_gold_item = n_pred_item = n_cocok_menu = n_cocok_menu_qty = 0
    order_exact = n_order_gold = 0
    nama_benar = n_nama = 0
    detail = []

    for (_, row), pred in zip(df_gt.iterrows(), prediksi):
        gold = gold_dari_baris(row)
        g_order, p_order = gold["is_order"], bool(pred.get("is_order"))

        # (a) deteksi pesanan
        tp_o += g_order and p_order
        fp_o += (not g_order) and p_order
        fn_o += g_order and (not p_order)
        is_hn = (not g_order) and row["Kategori_Pesan"] != "Basa_Basi_atau_Tanya"
        if is_hn:
            hn_total += 1
            hn_lolos += p_order

        # (b) item: semua prediksi dihitung (prediksi item pada non-order = false positive)
        g_items = gold["items"]
        p_items = pred.get("items", []) if p_order else []
        pasangan = cocokkan_item(g_items, p_items)
        cocok_qty = sum(g_items[i]["jumlah_porsi"] == int(p_items[j]["jumlah_porsi"]) for i, j, _ in pasangan)
        n_gold_item += len(g_items)
        n_pred_item += len(p_items)
        n_cocok_menu += len(pasangan)
        n_cocok_menu_qty += cocok_qty

        # (c) pesanan sempurna & nama pemesan (hanya pesanan valid)
        exact = None
        if g_order:
            n_order_gold += 1
            exact = p_order and cocok_qty == len(g_items) == len(p_items)
            order_exact += exact
            n_nama += 1
            nama_benar += _norm_nama(gold["nama_pemesan"]) == _norm_nama(pred.get("nama_pemesan"))

        detail.append({
            "baris_excel": int(row.name) + 2, "teks": row["Pesan_Gabungan"],
            "gold_order": g_order, "pred_order": p_order, "hard_negative": is_hn,
            "n_item_gold": len(g_items), "n_item_pred": len(p_items),
            "cocok_menu": len(pasangan), "cocok_menu_qty": cocok_qty, "pesanan_sempurna": exact,
            "gold_items": " | ".join(f"{x['nama_menu']} x{x['jumlah_porsi']}" for x in g_items),
            "pred_items": " | ".join(f"{x['nama_menu']} x{x['jumlah_porsi']}" for x in p_items),
        })

    P_o = tp_o / (tp_o + fp_o) if tp_o + fp_o else 0.0
    R_o = tp_o / (tp_o + fn_o) if tp_o + fn_o else 0.0
    P_m = n_cocok_menu / n_pred_item if n_pred_item else 0.0
    R_m = n_cocok_menu / n_gold_item if n_gold_item else 0.0
    P_mq = n_cocok_menu_qty / n_pred_item if n_pred_item else 0.0
    R_mq = n_cocok_menu_qty / n_gold_item if n_gold_item else 0.0

    ringkasan = {
        "is_order_precision": P_o, "is_order_recall": R_o, "is_order_f1": _f1(P_o, R_o),
        "hard_negative_lolos": f"{hn_lolos}/{hn_total}",
        "menu_f1": _f1(P_m, R_m),
        "ITEM_F1 (menu+porsi) [METRIK UTAMA]": _f1(P_mq, R_mq),
        "item_precision": P_mq, "item_recall": R_mq,
        "pesanan_sempurna": order_exact / n_order_gold if n_order_gold else 0.0,
        "nama_pemesan_acc": nama_benar / n_nama if n_nama else 0.0,
    }
    if verbose:
        for k, v in ringkasan.items():
            print(f"{k:38s}: {v:.3f}" if isinstance(v, float) else f"{k:38s}: {v}")
    return ringkasan, pd.DataFrame(detail)
