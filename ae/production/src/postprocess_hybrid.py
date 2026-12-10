"""Post-processing gabungan (hybrid) untuk tag BIO berbasis tokenizer `parser_crf`.

Disepakati tim AE 9 Des 2026 (lihat ae/fatiyya/hasil_eksperimen/banding_postprocessing.py):
  1. Ekstraksi item (pecah menu, porsi, sub-porsi, catatan item, nomor daftar, harga) -> `ke_json`
     dari parser_crf (Fatiyya).
  2. Lapisan kontrak produksi -> helper src/postprocess.py (Naufal): nama pemesan (header *Nama - Alamat*,
     tag 👆, akun staf, context_messages), normalisasi + snap nama menu ke daily_active_menu, catatan
     transaksi & multi-tujuan A./B., metode_antar_terdeteksi, dan alasan needs_review.

Dipakai oleh semua model yang menghasilkan tag BIO di atas token `parser_crf.tokenisasi`
(CRF sekarang; IndoBERT bila dilatih ulang dengan data ae/fatiyya/data_ner), sehingga perbandingan
model memakai post-processing yang identik.

Semantik is_order mengikuti Model 1: bila gerbang Tahap 1 bilang "pesanan" tetapi tidak ada item
yang terbaca, keluaran is_order=False dengan needs_review=True (alasan item_kosong_perlu_cek) agar admin
tetap melihatnya.
"""

from __future__ import annotations

import re
from typing import Any, Optional

from src.models import parser_crf as pc
from src.postprocess import (
    _extract_logistic_note,
    _resolve_buyer_name,
    _snap_to_daily_menu,
    _try_resolve_context_buyer,
    detect_metode_antar,
)
from src.preprocess import (
    AKUN_STAF,
    POLA_ANAFORA_RE,
    POLA_KONDISIONAL_RE,
    POLA_RUPIAH_RE,
    apply_lexical_normalization,
    clean_message_text,
    norm_nama_menu,
)
from src.schema import OrderItem, OrderParseResponse

AMBANG_LOW_CONFIDENCE = 0.60


def _spans_text(r: dict[str, Any], tags: list[str], label: str) -> list[str]:
    """Teks asli (dengan offset karakter) setiap span berlabel `label`."""
    tok, teks = r["tok"], r["teks"]
    hasil = []
    for lab, a, b in pc.ambil_span(tags):
        if lab == label:
            s = teks[tok[a][1]:tok[b - 1][2]].strip(" *-:=.,")
            if s:
                hasil.append(s)
    return hasil


def _tambah_alasan(alasan: list[str], kode: str) -> None:
    if kode not in alasan:
        alasan.append(kode)


def decode_hybrid(
    pesan: str,
    pengirim: Optional[str],
    is_order_pred: bool,
    is_order_prob: float,
    tags: list[str],
    r: Optional[dict[str, Any]] = None,
    daily_active_menu: Optional[list[str]] = None,
    context_messages: Optional[list[dict[str, Any]]] = None,
) -> OrderParseResponse:
    """Tag BIO (label MENU/QTY/NOTE/LOGISTIC/NAME di atas token parser_crf) -> OrderParseResponse."""
    teks = str(pesan or "")
    r = r or {"teks": teks, "tok": pc.tokenisasi(teks)}
    tags = list(tags)
    if len(tags) != len(r["tok"]):
        raise ValueError(f"Panjang tag ({len(tags)}) != jumlah token ({len(r['tok'])})")

    if not is_order_pred:
        return OrderParseResponse(is_order=False)

    inti = pc.ke_json(r, tags, pengirim)
    if not inti["is_order"]:
        # Gerbang bilang pesanan, tetapi tidak ada menu yang terbaca -> serahkan ke admin
        return OrderParseResponse(is_order=False, needs_review=True, alasan_review="item_kosong_perlu_cek")

    cleaned_msg = clean_message_text(teks)
    low = cleaned_msg.lower()
    alasan: list[str] = []

    # ---- Nama pemesan (Naufal): 👆 > header *Nama* > span NAME > "antar ke Bu X" > pengirim non-staf ----
    nama_tokens = " ".join(_spans_text(r, tags, "NAME")).split()
    nama_pemesan, header_addr = _resolve_buyer_name(cleaned_msg, pengirim, nama_tokens)
    if nama_pemesan is None:
        nama_ctx = _try_resolve_context_buyer(context_messages)
        if nama_ctx:
            nama_pemesan = nama_ctx
        elif pengirim and str(pengirim).strip() in AKUN_STAF:
            nama_pemesan = str(pengirim).strip()
            _tambah_alasan(alasan, "butuh_konteks_bubble")
    if POLA_ANAFORA_RE.search(cleaned_msg):
        _tambah_alasan(alasan, "butuh_konteks_bubble")

    # ---- Catatan transaksi & multi-tujuan (Naufal), dari span LOGISTIC teks asli (Fatiyya) ----
    logistik = "; ".join(_spans_text(r, tags, "LOGISTIC"))
    catatan_tx, section_map = _extract_logistic_note(cleaned_msg, [logistik] if logistik else [], header_addr)
    is_multi_dest = len(set(section_map.values())) > 1

    # ---- Item: porsi & catatan dari ke_json, nama menu dinormalisasi + snap menu harian ----
    items: list[OrderItem] = []
    for it in inti["items"]:
        mentah = it["nama_menu"]
        # ke_json membuang angka kata ulang yang menempel ("Bala2" -> "Bala"); kembalikan agar kamus
        # normalisasi mengenali bentuk "bala2"/"ote2" -> "Bakwan Udang". Hanya dipakai bila kamus memang
        # punya entri untuk bentuk itu ("ijo2" di "sayur ijo2 2" tetap diperlakukan sebagai porsi).
        nama_menu = norm_nama_menu(mentah) or mentah.strip()
        if re.search(rf"{re.escape(mentah)}2(?!\d)", teks, flags=re.IGNORECASE):
            kandidat = norm_nama_menu(f"{mentah}2")
            if kandidat and not kandidat.endswith("2"):
                nama_menu = kandidat
        nama_menu = _snap_to_daily_menu(nama_menu, daily_active_menu)
        catatan = it["catatan_item"]
        if is_multi_dest:
            kata = nama_menu.lower().split()[:2]
            for baris_low, label in section_map.items():
                if any(w in apply_lexical_normalization(baris_low) for w in kata):
                    catatan = f"{catatan}, {label}" if catatan else label
                    break
        items.append(OrderItem(nama_menu=nama_menu, jumlah_porsi=max(1, int(it["jumlah_porsi"])),
                               catatan_item=catatan))

    # ---- needs_review: gabungan pola Fatiyya (ke_json) & Naufal ----
    if POLA_RUPIAH_RE.search(low) or pc.POLA_NOMINAL.search(teks):
        _tambah_alasan(alasan, "nominal_rupiah")
    if POLA_KONDISIONAL_RE.search(low) or pc.POLA_BERSYARAT.search(teks):
        _tambah_alasan(alasan, "pesanan_bersyarat")
    if is_order_prob < AMBANG_LOW_CONFIDENCE:
        _tambah_alasan(alasan, "low_confidence")

    return OrderParseResponse(
        is_order=True,
        nama_pemesan=nama_pemesan,
        items=items,
        catatan_transaksi=catatan_tx,
        metode_antar_terdeteksi=detect_metode_antar(catatan_tx, is_multi_dest=is_multi_dest),
        needs_review=bool(alasan),
        alasan_review=", ".join(alasan) or None,
    )
