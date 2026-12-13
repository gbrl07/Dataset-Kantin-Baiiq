"""Post-processing deterministik untuk mengubah prediksi token/tag menjadi kontrak JSON produksi."""

from __future__ import annotations

import re
from typing import Any, Optional

from rapidfuzz import fuzz

from src.preprocess import (
    AKUN_STAF,
    POLA_ANAFORA_RE,
    POLA_KONDISIONAL_RE,
    POLA_LOGISTIK_RE,
    POLA_RUPIAH_RE,
    SATUAN_PORSI,
    apply_lexical_normalization,
    clean_message_text,
    norm_nama_menu,
    tokenize_message,
)
from src.schema import OrderItem, OrderParseResponse


_SUB_SECTION_RE = re.compile(r"^([A-Z])\.\s*(.+)$")
_HEADER_BUYER_RE = re.compile(r"^\*([^*]+)\*")
_SUB_PORTION_RE = re.compile(
    r"\b(?:paha(?:\s+(?:atas|bawah))?|dada(?:\s+daging)?|sayap|kepala)\s*(\d+)\b",
    flags=re.IGNORECASE,
)


def detect_metode_antar(catatan_tx: Optional[str], is_multi_dest: bool = False) -> Optional[str]:
    """Memetakan teks catatan transaksi menjadi label metode_antar_terdeteksi terstandar."""
    if is_multi_dest:
        return "Multi-Tujuan"
    if not catatan_tx:
        return None
    low = catatan_tx.lower()
    if "grab" in low or "gojek" in low or "kurir" in low:
        return "Grab/Kurir"
    if "satpam" in low:
        return "Titip Satpam"
    if "takeshi" in low:
        return "Titip Takeshi"
    if "bensi" in low:
        return "Titip Bensi"
    if "sevila" in low:
        return "Antar Sevila"
    if "mbr" in low:
        return "Antar MBR"
    if "ambil" in low or "diambil" in low:
        return "Ambil Sendiri"
    if "antar" in low or "kirim" in low or "alamat" in low or "gantung" in low or "blok" in low:
        return "Antar Alamat"
    return None


def _kunci_menu(nama: str) -> str:
    """Kunci pembanding nama menu tanpa spasi/tanda baca: 'Cap Cay' == 'Capcay', 'Sop Kimlo' == 'sopkimlo'."""
    return re.sub(r"[^a-z0-9]", "", str(nama).lower())


def _snap_to_daily_menu(menu_name: str, daily_active_menu: Optional[list[str]]) -> str:
    """Pencocokan konservatif ke daftar Daily Active Menu jika kemiripan sangat tinggi (>= 92).

    Mengembalikan nama **asli** dari daftar menu harian (bukan hasil normalisasi kamus), karena backend
    mencocokkan nama_menu ke daftar itu secara persis (case-insensitive) untuk mengisi daily_menu_id.
    """
    if not daily_active_menu:
        return menu_name
    m_low = menu_name.lower()
    m_words = m_low.split()
    m_key = _kunci_menu(menu_name)
    best_cand = None
    best_score = 0.0
    for cand in daily_active_menu:
        cand_asli = str(cand).strip()
        c_norm = norm_nama_menu(cand_asli) or cand_asli
        if not c_norm:
            continue
        # Sama persis bila spasi & tanda baca diabaikan (mentah maupun setelah kamus normalisasi)
        if m_key and m_key in {_kunci_menu(cand_asli), _kunci_menu(c_norm)}:
            return cand_asli
        if abs(len(c_norm.split()) - len(m_words)) > 1:
            continue
        score = fuzz.token_set_ratio(m_low, c_norm.lower())
        if score > best_score:
            best_score = score
            best_cand = cand_asli
    if best_cand and best_score >= 92.0:
        return best_cand
    return menu_name


def _extract_spans_by_segment(
    tokens: list[str],
    tags: list[str],
) -> tuple[list[str], list[str], list[dict[str, Any]]]:
    """Mengelompokkan token bertag BIO menjadi buyer, logistics, dan kandidat item per segmen."""
    buyer_tokens: list[str] = []
    logistic_tokens: list[str] = []

    # Pisah segmen mengikuti aturan <NL>, koma di luar kurung, '/', dan '+' (kecuali dalam B/I-MENU)
    segments: list[list[tuple[str, str]]] = []
    cur: list[tuple[str, str]] = []
    paren_depth = 0
    for tok, tag in zip(tokens, tags):
        if tok == "(":
            paren_depth += 1
        elif tok == ")":
            paren_depth = max(0, paren_depth - 1)

        is_split_plus = tok == "+" and tag not in {"B-MENU", "I-MENU"}
        if tok == "<NL>" or (paren_depth == 0 and (tok in {",", "/"} or is_split_plus)):
            if cur:
                segments.append(cur)
                cur = []
        else:
            cur.append((tok, tag))
    if cur:
        segments.append(cur)

    # Kumpulkan buyer & logistic global
    for tok, tag in zip(tokens, tags):
        if tag in {"B-BUYER", "I-BUYER"}:
            buyer_tokens.append(tok)
        elif tag in {"B-LOGISTIC", "I-LOGISTIC"}:
            logistic_tokens.append(tok)

    raw_items: list[dict[str, Any]] = []
    for seg in segments:
        # Di dalam satu segmen bisa saja ada >1 B-MENU jika tidak dipisah koma
        seg_menus: list[list[str]] = []
        cur_menu: list[str] = []
        qtys: list[int] = []
        notes: list[str] = []

        for tok, tag in seg:
            if tag == "B-MENU":
                if cur_menu:
                    seg_menus.append(cur_menu)
                cur_menu = [tok]
            elif tag == "I-MENU":
                cur_menu.append(tok)
            elif tag == "B-QTY":
                if tok.isdigit() and int(tok) > 0:
                    qtys.append(int(tok))
            elif tag in {"B-NOTE", "I-NOTE"}:
                notes.append(tok)

        if cur_menu:
            seg_menus.append(cur_menu)

        if not seg_menus:
            continue

        # Jika ada 1 menu di segmen (kasus normal 99%)
        if len(seg_menus) == 1:
            raw_items.append({
                "menu_tokens": seg_menus[0],
                "qtys": qtys,
                "note_tokens": notes,
                "seg_text": " ".join(t for t, _ in seg),
            })
        else:
            for idx_m, m_toks in enumerate(seg_menus):
                q_list = [qtys[idx_m]] if idx_m < len(qtys) else ([qtys[-1]] if qtys else [])
                raw_items.append({
                    "menu_tokens": m_toks,
                    "qtys": q_list,
                    "note_tokens": notes if idx_m == 0 else [],
                    "seg_text": " ".join(t for t, _ in seg),
                })

    return buyer_tokens, logistic_tokens, raw_items


def _resolve_buyer_name(
    cleaned_msg: str,
    pengirim: Optional[str],
    buyer_tokens: list[str],
) -> tuple[Optional[str], Optional[str]]:
    """Mengekstrak nama_pemesan aktual serta kemungkinan alamat dari header *Nama - Alamat*."""
    header_addr: Optional[str] = None
    lines = [ln.strip() for ln in cleaned_msg.split("\n") if ln.strip()]

    # 1. Prioritaskan tag 👆 di baris akhir
    if lines and "👆" in lines[-1]:
        raw = lines[-1].replace("👆", "").strip(" :-.")
        if raw:
            return re.sub(r"\s+", " ", raw).title(), None

    # 2. Prioritaskan header *Nama* atau *Nama - Alamat* di baris awal
    if lines:
        m_head = _HEADER_BUYER_RE.match(lines[0])
        if m_head:
            inside = m_head.group(1).strip()
            if " - " in inside:
                left, right = inside.split(" - ", 1)
                return left.strip().title(), f"alamat {right.strip().lower()}"
            return inside.title(), None

    # 3. Gunakan span B/I-BUYER hasil model jika valid
    if buyer_tokens:
        b_name = " ".join(buyer_tokens).strip(" :-*.,")
        if b_name and len(b_name) >= 2:
            # Cek apakah ada pola "antar ke Bu Grace"
            b_name = re.sub(r"^(?:antar\s+ke|buat|untuk)\s+", "", b_name, flags=re.IGNORECASE).strip()
            if b_name:
                return b_name.title(), None

    # 4. Fallback regex "antar ke Bu <Nama>"
    m_antar_bu = re.search(r"\bantar\s+ke\s+(bu\s+[a-zA-Z]+(?:\s+[a-zA-Z]+)?)", cleaned_msg, flags=re.IGNORECASE)
    if m_antar_bu:
        return m_antar_bu.group(1).strip().title(), None

    # 5. Fallback pengirim (jika bukan akun staf)
    if pengirim and str(pengirim).strip() not in AKUN_STAF:
        return str(pengirim).strip(), header_addr

    return None, header_addr


def _clean_note_tokens(note_tokens: list[str], seg_text: str) -> Optional[str]:
    """Merapikan token catatan menjadi string bersih atau None."""
    if not note_tokens:
        return None
    raw = " ".join(note_tokens)
    raw = re.sub(r"\s*,\s*", ", ", raw)
    raw = re.sub(r"\s+", " ", raw).strip(" ,.-:()")
    # Hapus kata satuan murni jika berdiri sendiri
    if raw.lower() in SATUAN_PORSI:
        return None
    # Deteksi frasa kondisional utuh dari seg_text bila sebagian kata tidak masuk tag
    m_cond = POLA_KONDISIONAL_RE.search(seg_text)
    if m_cond and m_cond.group(0).lower() not in raw.lower():
        cond_norm = "jika masih ada" if "masih" in m_cond.group(0).lower() else m_cond.group(0).lower()
        raw = f"{raw}, {cond_norm}".strip(" ,")
    return raw.lower() if raw else None


def _extract_logistic_note(
    cleaned_msg: str,
    logistic_tokens: list[str],
    header_addr: Optional[str],
) -> tuple[Optional[str], dict[str, str]]:
    """
    Mengekstrak catatan transaksi tingkat order dan mendeteksi apakah ada sub-tujuan A./B.
    Returns: (catatan_transaksi, map_line_section_label)
    """
    lines = [ln.strip() for ln in cleaned_msg.split("\n") if ln.strip()]
    section_map: dict[str, str] = {}
    current_section: Optional[str] = None
    for ln in lines:
        m_sec = _SUB_SECTION_RE.match(ln)
        if m_sec and POLA_LOGISTIK_RE.search(m_sec.group(2)):
            current_section = m_sec.group(2).strip().lower()
            continue
        if current_section:
            section_map[ln.lower()] = current_section

    if len(set(section_map.values())) > 1:
        return None, section_map

    parts: list[str] = []
    if header_addr:
        parts.append(header_addr)

    if logistic_tokens:
        log_str = re.sub(r"\s+", " ", " ".join(logistic_tokens)).strip(" ,.-:()")
        # Hapus pengulangan dari header_addr jika sudah tercantum
        if log_str and (not header_addr or log_str.lower() not in header_addr.lower()):
            parts.append(log_str.lower())
    else:
        # Fallback: baris khusus logistik di akhir pesan
        for ln in lines:
            if POLA_LOGISTIK_RE.search(ln) and not re.search(r"\d+\s*(?:porsi|pcs|bks|bungkus)", ln.lower()):
                # Pastikan baris tersebut bukan baris menu+angka
                if not re.match(r"^(?:\d+[\.\)]\s*)?[a-z\s]+\d+\s*$", ln.lower()):
                    ln_clean = re.sub(r"\b(?:makasih|nuhun|terima\s*kasih|terimakasih)\b", "", ln, flags=re.I).strip(" ,.-!")
                    if ln_clean and (not header_addr or ln_clean.lower() not in header_addr.lower()):
                        # Jangan ambil baris *Nama - Alamat* atau tag 👆
                        if not ln_clean.startswith("*") and "👆" not in ln_clean:
                            parts.append(ln_clean.lower())

    if not parts:
        return None, {}
    combined = ", ".join(dict.fromkeys(p for p in parts if p))
    return combined or None, {}


def _try_resolve_context_buyer(context_messages: Optional[list[dict[str, Any]]]) -> Optional[str]:
    """Mencoba mengambil nama pemesan dari jendela pesan sebelumnya jika pengirim adalah staf."""
    if not context_messages:
        return None
    for ctx in reversed(context_messages):
        sender = str(ctx.get("pengirim") or "").strip()
        msg = clean_message_text(ctx.get("pesan") or "")
        if "👆" in msg:
            raw = msg.split("👆")[0].splitlines()[-1].strip(" :-.")
            if raw:
                return raw.title()
        if sender and sender not in AKUN_STAF:
            return sender
    return None


def decode_predictions_to_order(
    pesan: str,
    pengirim: Optional[str],
    is_order_pred: bool,
    is_order_prob: float,
    tokens: list[str],
    tags: list[str],
    daily_active_menu: Optional[list[str]] = None,
    context_messages: Optional[list[dict[str, Any]]] = None,
) -> OrderParseResponse:
    """Mengonversi keluaran model Stage 1 & Stage 2 menjadi OrderParseResponse standar produksi."""
    cleaned_msg = clean_message_text(pesan)

    if not is_order_pred:
        return OrderParseResponse(
            is_order=False,
            nama_pemesan=None,
            items=[],
            catatan_transaksi=None,
            metode_antar_terdeteksi=None,
            needs_review=False,
            alasan_review=None,
        )

    buyer_tokens, logistic_tokens, raw_items = _extract_spans_by_segment(tokens, tags)
    nama_pemesan, header_addr = _resolve_buyer_name(cleaned_msg, pengirim, buyer_tokens)
    catatan_tx, section_map = _extract_logistic_note(cleaned_msg, logistic_tokens, header_addr)
    is_multi_dest = len(set(section_map.values())) > 1

    review_reasons: list[str] = []

    if nama_pemesan is None:
        resolved_ctx_buyer = _try_resolve_context_buyer(context_messages)
        if resolved_ctx_buyer:
            nama_pemesan = resolved_ctx_buyer
        elif pengirim and str(pengirim).strip() in AKUN_STAF:
            nama_pemesan = str(pengirim).strip()
            review_reasons.append("butuh_konteks_bubble")

    # Cek apakah ada anafora tanpa entitas menu memadai
    if POLA_ANAFORA_RE.search(cleaned_msg):
        review_reasons.append("butuh_konteks_bubble")

    items: list[OrderItem] = []
    for r_item in raw_items:
        raw_menu_str = " ".join(r_item["menu_tokens"])
        # Bersihkan titik/koma nyasar dan terapkan kamus normalisasi
        menu_clean = norm_nama_menu(raw_menu_str)
        if not menu_clean or len(menu_clean) < 2:
            continue
        menu_clean = _snap_to_daily_menu(menu_clean, daily_active_menu)

        seg_text = r_item["seg_text"]
        note_str = _clean_note_tokens(r_item["note_tokens"], seg_text)

        # Edge Case 2a: Nominal Rupiah (10k / 20k / 10 rb) -> porsi = 1 & needs_review = True
        m_rupiah = POLA_RUPIAH_RE.search(seg_text)
        if m_rupiah:
            qty = 1
            rupiah_tok = m_rupiah.group(0).lower()
            if not note_str:
                note_str = rupiah_tok
            elif rupiah_tok not in note_str:
                note_str = f"{note_str}, {rupiah_tok}"
            if "nominal_rupiah" not in review_reasons:
                review_reasons.append("nominal_rupiah")
        elif r_item["qtys"]:
            qty = r_item["qtys"][0]
        else:
            # Cek sub-porsi di catatan atau seg_text (misal "dada 1 paha 1" -> total 2)
            sub_qtys = [int(x) for x in _SUB_PORTION_RE.findall(seg_text)]
            if len(sub_qtys) >= 2:
                qty = sum(sub_qtys)
            else:
                qty = 1

        # Edge Case 2b: Pesanan Bersyarat -> needs_review = True
        m_cond = POLA_KONDISIONAL_RE.search(seg_text) or POLA_KONDISIONAL_RE.search(cleaned_msg)
        if m_cond:
            cond_label = "jika masih ada" if "masih" in m_cond.group(0).lower() else m_cond.group(0).lower()
            if not note_str:
                # Hanya tempel ke item jika kondisional berada pada segmen item atau pesan 1 item
                if POLA_KONDISIONAL_RE.search(seg_text) or len(raw_items) == 1:
                    note_str = cond_label
            if "pesanan_bersyarat" not in review_reasons:
                review_reasons.append("pesanan_bersyarat")

        # Edge Case 1 (Excel 176): Multi-tujuan per sub-bagian A./B.
        if is_multi_dest:
            seg_low = apply_lexical_normalization(seg_text)
            matched_sec = None
            for line_low, sec_label in section_map.items():
                if any(w in line_low for w in menu_clean.lower().split()[:2]):
                    matched_sec = sec_label
                    break
            if matched_sec:
                note_str = f"{note_str}, {matched_sec}" if note_str else matched_sec

        items.append(
            OrderItem(
                nama_menu=menu_clean,
                jumlah_porsi=max(1, int(qty)),
                catatan_item=note_str,
            )
        )

    if not items:
        if "butuh_konteks_bubble" not in review_reasons:
            review_reasons.append("item_kosong_perlu_cek")
    elif is_order_prob < 0.60:
        review_reasons.append("low_confidence")

    metode_antar = detect_metode_antar(catatan_tx, is_multi_dest=is_multi_dest)
    needs_review = len(review_reasons) > 0
    alasan_review = ", ".join(review_reasons) if review_reasons else None

    return OrderParseResponse(
        is_order=True,
        nama_pemesan=nama_pemesan,
        items=items,
        catatan_transaksi=catatan_tx,
        metode_antar_terdeteksi=metode_antar,
        needs_review=needs_review,
        alasan_review=alasan_review,
    )
