"""Evaluator hibrida tunggal untuk membandingkan model NLP pada metrik yang identik."""

from __future__ import annotations

import re
from typing import Any, Optional

import numpy as np
import pandas as pd
from rapidfuzz import fuzz
from scipy.optimize import linear_sum_assignment

from src.preprocess import POLA_KONDISIONAL_RE, POLA_RUPIAH_RE, apply_lexical_normalization
from src.schema import OrderParseResponse, parse_gt_row


def _norm_str(s: Optional[str]) -> str:
    if s is None:
        return ""
    return re.sub(r"\s+", " ", str(s).strip().lower())


def _bipartite_match_items(
    gt_items: list[dict[str, Any]],
    pred_items: list[dict[str, Any]],
) -> list[tuple[int, int, float]]:
    """
    Memasangkan item GT dan Pred secara optimal 1-ke-1 menggunakan algoritma Hungarian
    berdasarkan kemiripan token_set_ratio pada nama_menu ternormalisasi.
    """
    if not gt_items or not pred_items:
        return []

    n_gt = len(gt_items)
    n_pr = len(pred_items)
    sim_matrix = np.zeros((n_gt, n_pr), dtype=float)

    for i, g in enumerate(gt_items):
        g_name = apply_lexical_normalization(g["nama_menu"])
        for j, p in enumerate(pred_items):
            p_name = apply_lexical_normalization(p["nama_menu"])
            sim = fuzz.token_set_ratio(g_name, p_name) / 100.0
            # Tie-breaker kecil jika jumlah porsi sama
            if int(g["jumlah_porsi"]) == int(p["jumlah_porsi"]):
                sim += 0.01
            sim_matrix[i, j] = sim

    row_ind, col_ind = linear_sum_assignment(-sim_matrix)
    return [(int(r), int(c), float(sim_matrix[r, c])) for r, c in zip(row_ind, col_ind)]


def extract_train_menu_vocab(df_train: pd.DataFrame) -> set[str]:
    """Mengambil himpunan nama menu ternormalisasi yang muncul pada data train."""
    vocab: set[str] = set()
    for _, row in df_train.iterrows():
        m_str = str(row["Target_Menu"]).strip()
        if m_str == "-":
            continue
        for m in m_str.split("|"):
            vocab.add(_norm_str(m))
    return vocab


def evaluate_predictions(
    df_gt: pd.DataFrame,
    preds: list[OrderParseResponse],
    train_menu_vocab: Optional[set[str]] = None,
) -> dict[str, Any]:
    """Menghitung seluruh metrik evaluasi hibrida secara konsisten."""
    assert len(df_gt) == len(preds), "Jumlah baris GT dan prediksi harus sama!"

    tp = fp = tn = fn = 0
    hn_total = hn_fp = 0

    buyer_total = buyer_correct = 0
    proxy_total = proxy_correct = 0

    gt_items_total = pred_items_total = 0
    exact_menu_tp = fuzzy_menu_tp = 0
    qty_matched_total = qty_exact_correct = 0
    order_total_qty_total = order_total_qty_exact = 0

    unseen_gt_total = unseen_fuzzy_tp = unseen_exact_tp = 0

    item_note_gt = item_note_pred = item_note_tp = 0
    tx_note_gt = tx_note_pred = tx_note_tp = 0

    review_trigger_gt = review_trigger_tp = 0

    difficulty_stats: dict[str, dict[str, int]] = {
        "Mudah": {"n": 0, "order_ok": 0, "gt_items": 0, "fuzzy_tp": 0},
        "Sedang": {"n": 0, "order_ok": 0, "gt_items": 0, "fuzzy_tp": 0},
        "Sulit": {"n": 0, "order_ok": 0, "gt_items": 0, "fuzzy_tp": 0},
    }
    cross_bubble_rows: list[int] = []

    for idx, (_, row) in enumerate(df_gt.iterrows()):
        gt = parse_gt_row(row)
        pr = preds[idx]
        excel_row = int(row["excel_row"]) if "excel_row" in row else int(idx) + 2
        if excel_row in {10, 322}:
            cross_bubble_rows.append(excel_row)

        diff = str(row["Tingkat_Kesulitan_Teks"]).strip()
        if diff in difficulty_stats:
            difficulty_stats[diff]["n"] += 1

        gt_is_order = gt["is_order"]
        pr_is_order = pr.is_order
        is_hard_neg = (not gt_is_order) and (str(row["Kategori_Pesan"]).strip() != "Basa_Basi_atau_Tanya")

        if is_hard_neg:
            hn_total += 1
            if pr_is_order:
                hn_fp += 1

        if gt_is_order and pr_is_order:
            tp += 1
        elif (not gt_is_order) and pr_is_order:
            fp += 1
        elif (not gt_is_order) and (not pr_is_order):
            tn += 1
        else:
            fn += 1

        if diff in difficulty_stats and (gt_is_order == pr_is_order):
            difficulty_stats[diff]["order_ok"] += 1

        # Evaluasi needs_review pada kasus rupiah & kondisional (Edge Case 2)
        raw_msg = str(row["Pesan_Gabungan"])
        raw_notes_str = str(row["Target_Catatan_Khusus"])
        is_edge2 = bool(
            gt_is_order
            and (
                POLA_RUPIAH_RE.search(raw_msg)
                or POLA_KONDISIONAL_RE.search(raw_notes_str)
                or "jika masih ada" in raw_notes_str.lower()
                or "kalau ada" in raw_notes_str.lower()
            )
        )
        if is_edge2:
            review_trigger_gt += 1
            if pr.needs_review:
                review_trigger_tp += 1

        if not gt_is_order:
            continue

        # Nama Pemesan
        buyer_total += 1
        is_proxy = str(row["Target_Nama_Pemesan"]).strip() != str(row["Pengirim_Bersih"]).strip()
        if is_proxy:
            proxy_total += 1
        if _norm_str(gt["nama_pemesan"]) == _norm_str(pr.nama_pemesan):
            buyer_correct += 1
            if is_proxy:
                proxy_correct += 1

        # Total porsi tingkat order
        order_total_qty_total += 1
        gt_sum_qty = sum(it["jumlah_porsi"] for it in gt["items"])
        pr_sum_qty = sum(it.jumlah_porsi for it in pr.items)
        if pr_is_order and gt_sum_qty == pr_sum_qty:
            order_total_qty_exact += 1

        # Transaction note detection
        if gt["catatan_transaksi"]:
            tx_note_gt += 1
        if pr.catatan_transaksi or pr.metode_antar_terdeteksi == "Multi-Tujuan":
            tx_note_pred += 1
        if gt["catatan_transaksi"] and (pr.catatan_transaksi or pr.metode_antar_terdeteksi == "Multi-Tujuan"):
            tx_note_tp += 1

        # Item-level matching
        gt_items = gt["items"]
        pred_items = [it.model_dump() for it in pr.items] if pr_is_order else []

        gt_items_total += len(gt_items)
        pred_items_total += len(pred_items)
        if diff in difficulty_stats:
            difficulty_stats[diff]["gt_items"] += len(gt_items)

        # Hitung item note GT & Pred total
        for g in gt_items:
            if g["catatan_item"]:
                item_note_gt += 1
            if train_menu_vocab is not None and _norm_str(g["nama_menu"]) not in train_menu_vocab:
                unseen_gt_total += 1
        for p in pred_items:
            if p["catatan_item"]:
                item_note_pred += 1

        matches = _bipartite_match_items(gt_items, pred_items)
        for gi, pi, _ in matches:
            g = gt_items[gi]
            p = pred_items[pi]
            g_norm = _norm_str(g["nama_menu"])
            p_norm = _norm_str(p["nama_menu"])
            is_unseen = train_menu_vocab is not None and g_norm not in train_menu_vocab

            exact_ok = g_norm == p_norm
            fuzzy_ok = fuzz.token_set_ratio(g_norm, p_norm) >= 85.0

            if exact_ok:
                exact_menu_tp += 1
                if is_unseen:
                    unseen_exact_tp += 1
            if fuzzy_ok:
                fuzzy_menu_tp += 1
                if diff in difficulty_stats:
                    difficulty_stats[diff]["fuzzy_tp"] += 1
                if is_unseen:
                    unseen_fuzzy_tp += 1
                qty_matched_total += 1
                if int(g["jumlah_porsi"]) == int(p["jumlah_porsi"]):
                    qty_exact_correct += 1

                # Item note match
                if g["catatan_item"] and p["catatan_item"]:
                    if fuzz.token_set_ratio(_norm_str(g["catatan_item"]), _norm_str(p["catatan_item"])) >= 75.0:
                        item_note_tp += 1

    def _prf(tp_v: int, pred_v: int, gt_v: int) -> tuple[float, float, float]:
        prec = tp_v / pred_v if pred_v > 0 else 0.0
        rec = tp_v / gt_v if gt_v > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        return round(prec, 4), round(rec, 4), round(f1, 4)

    bin_p, bin_r, bin_f1 = _prf(tp, tp + fp, tp + fn)
    menu_ex_p, menu_ex_r, menu_ex_f1 = _prf(exact_menu_tp, pred_items_total, gt_items_total)
    menu_fz_p, menu_fz_r, menu_fz_f1 = _prf(fuzzy_menu_tp, pred_items_total, gt_items_total)
    note_p, note_r, note_f1 = _prf(item_note_tp, item_note_pred, item_note_gt)
    tx_p, tx_r, tx_f1 = _prf(tx_note_tp, tx_note_pred, tx_note_gt)

    return {
        "n_samples": len(df_gt),
        "cross_bubble_rows_present": cross_bubble_rows,
        "binary_order": {
            "precision": bin_p,
            "recall": bin_r,
            "f1": bin_f1,
            "accuracy": round((tp + tn) / max(len(df_gt), 1), 4),
            "tp": tp,
            "fp": fp,
            "tn": tn,
            "fn": fn,
            "hard_negative_total": hn_total,
            "hard_negative_fp": hn_fp,
            "hard_negative_fpr": round(hn_fp / hn_total, 4) if hn_total > 0 else 0.0,
        },
        "buyer_name": {
            "exact_accuracy": round(buyer_correct / max(buyer_total, 1), 4),
            "proxy_exact_accuracy": round(proxy_correct / max(proxy_total, 1), 4),
            "proxy_total": proxy_total,
        },
        "menu_extraction": {
            "gt_items_total": gt_items_total,
            "pred_items_total": pred_items_total,
            "exact_precision": menu_ex_p,
            "exact_recall": menu_ex_r,
            "exact_f1": menu_ex_f1,
            "fuzzy_precision": menu_fz_p,
            "fuzzy_recall": menu_fz_r,
            "fuzzy_f1": menu_fz_f1,
            "unseen_gt_items": unseen_gt_total,
            "unseen_exact_recall": round(unseen_exact_tp / unseen_gt_total, 4) if unseen_gt_total > 0 else None,
            "unseen_fuzzy_recall": round(unseen_fuzzy_tp / unseen_gt_total, 4) if unseen_gt_total > 0 else None,
        },
        "quantity": {
            "matched_item_qty_exact_acc": round(qty_exact_correct / max(qty_matched_total, 1), 4),
            "order_total_qty_exact_acc": round(order_total_qty_exact / max(order_total_qty_total, 1), 4),
        },
        "notes_and_review": {
            "item_note_f1": note_f1,
            "tx_logistic_f1": tx_f1,
            "edge2_needs_review_recall": round(review_trigger_tp / max(review_trigger_gt, 1), 4),
            "edge2_total": review_trigger_gt,
        },
        "by_difficulty": {
            k: {
                "n": v["n"],
                "order_acc": round(v["order_ok"] / max(v["n"], 1), 4),
                "menu_fuzzy_recall": round(v["fuzzy_tp"] / max(v["gt_items"], 1), 4) if v["gt_items"] > 0 else None,
            }
            for k, v in difficulty_stats.items()
        },
    }
