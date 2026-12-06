"""Silver BIO Span Aligner untuk mengubah Ground Truth CSV menjadi label token-level."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd
from rapidfuzz import fuzz

from src.preprocess import (
    POLA_KONDISIONAL_RE,
    POLA_LOGISTIK_RE,
    POLA_RUPIAH_RE,
    SATUAN_PORSI,
    apply_lexical_normalization,
    clean_message_text,
    tokenize_message,
)

BIO_LABELS: list[str] = [
    "O",
    "B-MENU",
    "I-MENU",
    "B-QTY",
    "B-NOTE",
    "I-NOTE",
    "B-LOGISTIC",
    "I-LOGISTIC",
    "B-BUYER",
    "I-BUYER",
]

_GREETING_STOP = {
    "bu", "teh", "maiq", "mamiq", "mam", "mba", "mbak", "ibu", "pak",
    "pesan", "pesen", "pesannya", "order", "mau", "tambah", "tambahan",
    "assalamualaikum", "assalamu'alaikum", "nuhun", "makasih", "terimakasih",
    "terima", "kasih", "punten", "ya", "yaa", "yg", "yang", "kah", "dong",
}
_PUNCT_TOKENS = {"<NL>", ",", ":", ".", "(", ")", "[", "]", "*", "?", "!", "/", "-"}


def _norm_token(tok: str) -> str:
    t = tok.lower()
    if t.endswith("nya") and len(t) > 5:
        t = t[:-3]
    return apply_lexical_normalization(t)


def _split_token_segments(tokens: list[str]) -> list[tuple[int, int]]:
    """Memecah daftar token menjadi rentang indeks segmen [start, end) berdasarkan <NL>, koma luar kurung, dan '/'."""
    segments: list[tuple[int, int]] = []
    paren_depth = 0
    cur_start = 0

    for i, tok in enumerate(tokens):
        if tok == "(":
            paren_depth += 1
        elif tok == ")":
            paren_depth = max(0, paren_depth - 1)
        elif tok == "<NL>" or (paren_depth == 0 and tok in {",", "/"}):
            if cur_start < i:
                segments.append((cur_start, i))
            cur_start = i + 1

    if cur_start < len(tokens):
        segments.append((cur_start, len(tokens)))
    return segments


def _strip_leading_bullet_and_greetings(tokens: list[str], start: int, end: int) -> int:
    """Melewati nomor urut bullet ('1', '.') dan kata pembuka di awal segmen."""
    idx = start
    if idx + 1 < end and tokens[idx].isdigit() and tokens[idx + 1] in {".", ")"}:
        idx += 2
    while idx < end and (tokens[idx].lower() in _GREETING_STOP or tokens[idx] in {":", "-", "*"}):
        idx += 1
    return idx


def _mark_span(tags: list[str], indices: list[int], prefix: str) -> None:
    if not indices:
        return
    first = True
    for idx in indices:
        if tags[idx] == "O":
            tags[idx] = f"B-{prefix}" if first else f"I-{prefix}"
            first = False


def align_row_to_bio(row: pd.Series | dict[str, Any]) -> tuple[list[str], list[str], dict[str, Any]]:
    """
    Memetakan satu baris Ground Truth ke pasangan (tokens, bio_tags, metadata_alignment).
    """
    pesan = clean_message_text(row["Pesan_Gabungan"])
    tokens = tokenize_message(pesan)
    tags = ["O"] * len(tokens)

    target_menu = str(row["Target_Menu"]).strip()
    if target_menu == "-" or not tokens:
        return tokens, tags, {"total_items": 0, "matched_items": 0, "coverage": 1.0}

    menus = [m.strip() for m in target_menu.split("|")]
    qtys = [q.strip() for q in str(row["Target_Jumlah_Porsi"]).split("|")]
    notes = [n.strip() for n in str(row["Target_Catatan_Khusus"]).split("|")]
    target_buyer = str(row["Target_Nama_Pemesan"]).strip()

    # 1. Tandai BUYER & HEADER LOGISTIC
    segments = _split_token_segments(tokens)
    buyer_words = set(re.findall(r"[a-z0-9]+", target_buyer.lower())) if target_buyer != "-" else set()

    # 1a. Baris penunjuk 👆
    if "👆" in tokens:
        up_idx = tokens.index("👆")
        line_start = up_idx
        while line_start > 0 and tokens[line_start - 1] != "<NL>":
            line_start -= 1
        buyer_idxs = [j for j in range(line_start, up_idx) if tokens[j] not in _PUNCT_TOKENS]
        _mark_span(tags, buyer_idxs, "BUYER")

    # 1b. Header *Nama* atau *Nama - Alamat*
    if tokens and tokens[0] == "*":
        try:
            close_star = tokens.index("*", 1)
            header_toks = list(range(1, close_star))
            dash_pos = next((j for j in header_toks if tokens[j] == "-"), None)
            if dash_pos is not None:
                b_idxs = [j for j in range(1, dash_pos) if tokens[j] not in _PUNCT_TOKENS]
                l_idxs = [j for j in range(dash_pos + 1, close_star) if tokens[j] not in _PUNCT_TOKENS]
                _mark_span(tags, b_idxs, "BUYER")
                _mark_span(tags, l_idxs, "LOGISTIC")
            else:
                b_idxs = [j for j in header_toks if tokens[j] not in _PUNCT_TOKENS]
                _mark_span(tags, b_idxs, "BUYER")
        except ValueError:
            pass

    # 1c. Baris/segmen buyer eksplisit di luar '*' dan '👆' (misal "bu vika" atau "antar ke Bu Grace")
    if buyer_words and "B-BUYER" not in tags:
        for s_start, s_end in segments:
            seg_toks = [tokens[j].lower() for j in range(s_start, s_end)]
            seg_words = {re.sub(r"[^a-z0-9]", "", w) for w in seg_toks}
            if buyer_words.issubset(seg_words) and len(buyer_words) >= 1:
                b_idxs = [j for j in range(s_start, s_end) if re.sub(r"[^a-z0-9]", "", tokens[j].lower()) in buyer_words]
                _mark_span(tags, b_idxs, "BUYER")
                break

    # 2. Sub-pecah segmen jika mengandung '+' pemisah item terpisah (bukan paket 'nasi + ...')
    refined_segments: list[tuple[int, int]] = []
    for s_start, s_end in segments:
        seg_str = " ".join(tokens[s_start:s_end]).lower()
        if "+" in tokens[s_start:s_end] and not any("+" in m for m in menus):
            cur = s_start
            for j in range(s_start, s_end):
                if tokens[j] == "+":
                    if cur < j:
                        refined_segments.append((cur, j))
                    cur = j + 1
            if cur < s_end:
                refined_segments.append((cur, s_end))
        else:
            refined_segments.append((s_start, s_end))

    # 3. Petakan setiap item Target_Menu ke segmen dan span token terbaik
    matched_items = 0
    used_spans: set[tuple[int, int]] = set()
    item_segment_map: list[tuple[int, tuple[int, int], tuple[int, int] | None]] = []

    for item_idx, menu_name in enumerate(menus):
        m_norm = apply_lexical_normalization(menu_name)
        m_words = [w for w in re.findall(r"[a-z0-9]+", m_norm) if w]

        best_score = -1.0
        best_seg: tuple[int, int] | None = None
        best_span: tuple[int, int] | None = None

        for seg_idx, (s_start, s_end) in enumerate(refined_segments):
            # Lewati segmen header *...* atau tag 👆
            if all(tags[j] != "O" or tokens[j] in _PUNCT_TOKENS or tokens[j] == "👆" for j in range(s_start, s_end)):
                continue

            eff_start = _strip_leading_bullet_and_greetings(tokens, s_start, s_end)
            if eff_start >= s_end:
                continue

            # Bangun teks ternormalisasi segmen di luar kurung (kecuali jika menu menyebut kata dlm kurung)
            cand_indices = [
                j for j in range(eff_start, s_end)
                if tokens[j] not in {"(", ")", "[", "]", ":"}
                and tags[j] == "O"
            ]
            if not cand_indices:
                continue

            # Evaluasi semua sub-span kontigu dari cand_indices (panjang 1 s.d. len(m_words)+3)
            max_w = min(len(cand_indices), max(len(m_words) + 4, 3))
            for a in range(len(cand_indices)):
                # Jangan mulai span dari angka porsi
                if cand_indices[a] < len(tokens) and tokens[cand_indices[a]].isdigit():
                    continue
                for b in range(a + 1, min(len(cand_indices) + 1, a + max_w + 1)):
                    span_idxs = cand_indices[a:b]
                    # Jangan akhiri span di angka atau satuan
                    last_tok = tokens[span_idxs[-1]].lower()
                    if last_tok.isdigit() or last_tok in SATUAN_PORSI or last_tok in {"(", ")", ",", "+", "."}:
                        continue

                    span_raw = " ".join(_norm_token(tokens[j]) for j in span_idxs)
                    span_norm = apply_lexical_normalization(span_raw)
                    span_words = [w for w in re.findall(r"[a-z0-9]+", span_norm) if w]
                    if not span_words:
                        continue

                    # Hitung kemiripan token + fuzzy + penalti panjang berlebih
                    overlap = sum(1 for w in m_words if w in span_words)
                    if overlap == 0 and fuzz.ratio(m_norm, span_norm) < 70:
                        continue

                    # Hindari menabrak span menu item lain yang sudah dipakai
                    overlap_used = any(
                        not (span_idxs[-1] < u0 or span_idxs[0] > u1)
                        for (u0, u1) in used_spans
                    )
                    if overlap_used:
                        continue

                    recall_w = overlap / max(len(m_words), 1)
                    prec_w = overlap / max(len(span_words), 1)
                    f1_w = (2 * recall_w * prec_w / (recall_w + prec_w)) if (recall_w + prec_w) > 0 else 0.0
                    sim = fuzz.ratio(m_norm, span_norm) / 100.0
                    score = 0.65 * f1_w + 0.35 * sim

                    # Sedikit bonus jika panjang kata cocok
                    if len(span_words) == len(m_words):
                        score += 0.05

                    if score > best_score:
                        best_score = score
                        best_seg = (s_start, s_end)
                        best_span = (span_idxs[0], span_idxs[-1])

        if best_score >= 0.48 and best_seg is not None and best_span is not None:
            matched_items += 1
            used_spans.add(best_span)
            menu_idxs = [
                j for j in range(best_span[0], best_span[1] + 1)
                if tokens[j] not in {"(", ")", "[", "]", ",", ":"}
            ]
            _mark_span(tags, menu_idxs, "MENU")
            item_segment_map.append((item_idx, best_seg, best_span))
        elif best_seg is not None:
            item_segment_map.append((item_idx, best_seg, None))

    # 4. Tandai QTY dan NOTE pada segmen masing-masing item yang cocok
    for item_idx, (s_start, s_end), menu_span in item_segment_map:
        qty_str = qtys[item_idx]
        note_str = notes[item_idx].lower()
        eff_start = _strip_leading_bullet_and_greetings(tokens, s_start, s_end)

        # Cari token kuantitas == qty_str di segmen (di luar B-MENU/I-MENU, dan bukan nominal 10k)
        qty_candidates = [
            j for j in range(eff_start, s_end)
            if tags[j] == "O" and tokens[j] == qty_str
        ]
        if qty_candidates:
            # Pilih kandidat yang bukan bagian sub-porsi catatan (misal paha 1 di akhir vs total 2)
            # Prioritaskan token setelah menu_span jika ada
            chosen_qty = qty_candidates[-1]
            if menu_span is not None:
                after_menu = [j for j in qty_candidates if j > menu_span[1]]
                if after_menu:
                    chosen_qty = after_menu[0]
            tags[chosen_qty] = "B-QTY"

        # Tandai catatan item jika note_str != "-"
        if note_str != "-":
            note_words = set(re.findall(r"[a-z0-9]+", note_str))
            note_idxs: list[int] = []
            in_paren = False
            for j in range(eff_start, s_end):
                tok = tokens[j]
                if tok == "(":
                    in_paren = True
                    continue
                if tok == ")":
                    in_paren = False
                    continue
                if tags[j] != "O" or tok in _PUNCT_TOKENS:
                    continue
                tl = tok.lower()
                tl_norm = apply_lexical_normalization(tl)
                # Cocokkan kata catatan, nominal rupiah, atau isi kurung selain qty tunggal
                if (
                    tl in note_words
                    or tl_norm in note_words
                    or POLA_RUPIAH_RE.match(tl)
                    or (in_paren and not tl.isdigit())
                ):
                    note_idxs.append(j)
            _mark_span(tags, note_idxs, "NOTE")

    # 5. Tandai segmen LOGISTIC tersisa (baris/klausa logistik & pembayaran)
    for s_start, s_end in refined_segments:
        seg_text = " ".join(tokens[s_start:s_end])
        has_menu_tag = any(tags[j] in {"B-MENU", "I-MENU"} for j in range(s_start, s_end))
        if not has_menu_tag and POLA_LOGISTIK_RE.search(seg_text):
            log_idxs = [j for j in range(s_start, s_end) if tags[j] == "O" and tokens[j] not in _PUNCT_TOKENS]
            _mark_span(tags, log_idxs, "LOGISTIC")
        elif has_menu_tag:
            # Cek ekor kalimat logistik di dalam segmen yang sama (misal "titip di takeshi untuk Kynan 1A")
            m_log = POLA_LOGISTIK_RE.search(seg_text)
            if m_log:
                # Cari indeks token pertama dari match logistik
                running = 0
                log_start_tok = None
                for j in range(s_start, s_end):
                    if running >= m_log.start():
                        log_start_tok = j
                        break
                    running += len(tokens[j]) + 1
                if log_start_tok is not None:
                    log_idxs = [
                        j for j in range(log_start_tok, s_end)
                        if tags[j] == "O" and tokens[j] not in _PUNCT_TOKENS
                    ]
                    _mark_span(tags, log_idxs, "LOGISTIC")

    cov = matched_items / max(len(menus), 1)
    return tokens, tags, {
        "total_items": len(menus),
        "matched_items": matched_items,
        "coverage": cov,
    }


def audit_alignment(df: pd.DataFrame) -> dict[str, Any]:
    """Mengaudit cakupan alignment silver BIO pada seluruh baris pesanan valid di DataFrame."""
    total_items = 0
    matched_items = 0
    low_cov_rows: list[tuple[int, str, float]] = []

    for idx, row in df.iterrows():
        if str(row["Target_Menu"]).strip() == "-":
            continue
        _, _, meta = align_row_to_bio(row)
        total_items += meta["total_items"]
        matched_items += meta["matched_items"]
        if meta["coverage"] < 1.0:
            erow = int(row["excel_row"]) if "excel_row" in row else int(idx) + 2
            low_cov_rows.append((erow, str(row["Pesan_Gabungan"])[:60], meta["coverage"]))

    return {
        "total_valid_items": total_items,
        "matched_valid_items": matched_items,
        "item_coverage": round(matched_items / max(total_items, 1), 4),
        "incomplete_rows_count": len(low_cov_rows),
        "incomplete_rows_sample": low_cov_rows[:15],
    }
