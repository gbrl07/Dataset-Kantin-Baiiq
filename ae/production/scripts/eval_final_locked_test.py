"""Evaluasi final 1x pada Locked Test (71 baris) untuk Model 1 (Stacked CRF + decode_hybrid)
dan penyusunan laporan benchmark resmi Fase 2 (5-Fold CV Dev 279 + Locked Test 71).

Jalankan dari root repo atau ae/production/:
    .venv/bin/python ae/production/scripts/eval_final_locked_test.py
"""

from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import sklearn_crfsuite
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

ROOT_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = ROOT_DIR.parent.parent
FAT_DIR = REPO_ROOT / "ae" / "fatiyya"
NAUFAL_DIR = REPO_ROOT / "ae" / "naufal"

for p in (ROOT_DIR, FAT_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from evaluasi import evaluasi  # noqa: E402  (ae/fatiyya/evaluasi.py)
from src.evaluate import evaluate_predictions, extract_train_menu_vocab  # noqa: E402
from src.models import parser_crf as pc  # noqa: E402
from src.models.stacked_crf import StackedCRFOrderParser  # noqa: E402
from src.postprocess_hybrid import decode_hybrid  # noqa: E402

KEY_ITEM_F1 = "ITEM_F1 (menu+porsi) [METRIK UTAMA]"


def _evaluate_dev_oof_stacked_crf(df_dev: pd.DataFrame) -> dict[str, Any]:
    """Menjalankan evaluasi 5-Fold OOF pada 279 baris dev untuk Stacked CRF + decode_hybrid."""
    dev_jsonl = [json.loads(ln) for ln in open(FAT_DIR / "data_ner" / "dev.jsonl", encoding="utf-8")]
    for r in dev_jsonl:
        r["tok"] = pc.tokenisasi(r["teks"])

    dev_map = df_dev.set_index(df_dev["excel_row"].astype(int))
    pengirim = {r["baris_excel"]: str(dev_map.loc[r["baris_excel"], "Pengirim_Bersih"]) for r in dev_jsonl}
    fold_resmi = {int(er): int(cf) for er, cf in zip(df_dev["excel_row"], df_dev["cv_fold"])}
    assert all(fold_resmi[r["baris_excel"]] == r["fold"] for r in dev_jsonl), "Fold dev.jsonl != dev.csv"

    crf_models: dict[int, Any] = {}
    vec_models: dict[int, Any] = {}
    clf_models: dict[int, Any] = {}
    tags_oof: dict[int, list[str]] = {}
    inti_oof: dict[int, dict[str, Any]] = {}
    proba_oof: dict[int, float] = {}

    for k in range(5):
        latih = [r for r in dev_jsonl if r["fold"] != k]
        uji = [r for r in dev_jsonl if r["fold"] == k]
        crf = sklearn_crfsuite.CRF(
            algorithm="lbfgs", c1=0.1, c2=0.1, max_iterations=200, all_possible_transitions=True
        )
        crf.fit([pc.fitur_kalimat(r) for r in latih], [r["tags"] for r in latih])
        crf_models[k] = crf
        for r, t in zip(uji, crf.predict([pc.fitur_kalimat(r) for r in uji])):
            tags_oof[r["baris_excel"]] = list(t)
            inti_oof[r["baris_excel"]] = pc.ke_json(r, list(t), pengirim[r["baris_excel"]])

    for k in range(5):
        latih = [r for r in dev_jsonl if r["fold"] != k]
        uji = [r for r in dev_jsonl if r["fold"] == k]
        vec = pc.buat_tfidf()
        Xtr = pc.matriks(vec, latih, [inti_oof[r["baris_excel"]] for r in latih], True)
        Xte = pc.matriks(vec, uji, [inti_oof[r["baris_excel"]] for r in uji], False)
        clf = LogisticRegression(class_weight="balanced", C=1.0, max_iter=2000)
        clf.fit(Xtr, [r["is_order"] for r in latih])
        vec_models[k] = vec
        clf_models[k] = clf
        for r, p in zip(uji, clf.predict_proba(Xte)[:, 1]):
            proba_oof[r["baris_excel"]] = float(p)

    pred_hybrid, lat_decode, lat_e2e = [], [], []
    for r in dev_jsonl:
        b = r["baris_excel"]
        k = r["fold"]
        t0_e2e = time.perf_counter()
        toks = pc.tokenisasi(r["teks"])
        r_tok = {"teks": r["teks"], "tok": toks}
        tags = list(crf_models[k].predict_single(pc.fitur_kalimat(r_tok)))
        pred_raw = pc.ke_json(r_tok, tags, pengirim[b])
        proba = float(clf_models[k].predict_proba(pc.matriks(vec_models[k], [r_tok], [pred_raw], fit=False))[0, 1])
        t0_dec = time.perf_counter()
        resp = decode_hybrid(r["teks"], pengirim[b], bool(tags) and proba >= 0.5, proba, tags, r=r_tok)
        lat_decode.append((time.perf_counter() - t0_dec) * 1000.0)
        lat_e2e.append((time.perf_counter() - t0_e2e) * 1000.0)
        pred_hybrid.append(resp)

    gt_ordered = dev_map.loc[[r["baris_excel"] for r in dev_jsonl]].reset_index(drop=True)
    pred_dicts = [p.model_dump() for p in pred_hybrid]
    ev_summary, _ = evaluasi(gt_ordered, pred_dicts, verbose=False)

    fold_scores = []
    for k in range(5):
        idx_k = [i for i, r in enumerate(dev_jsonl) if r["fold"] == k]
        sk, _ = evaluasi(gt_ordered.iloc[idx_k], [pred_dicts[i] for i in idx_k], verbose=False)
        fold_scores.append(sk[KEY_ITEM_F1])

    extra = evaluate_predictions(gt_ordered, pred_hybrid, train_menu_vocab=None)
    return {
        "model": "Stacked CRF (decode_hybrid, produksi)",
        "ITEM_F1": round(float(ev_summary[KEY_ITEM_F1]), 4),
        "ITEM_F1_fold": f"{np.mean(fold_scores):.3f} ± {np.std(fold_scores):.3f}",
        "is_order_f1": round(float(ev_summary["is_order_f1"]), 4),
        "hard_negative_lolos": ev_summary["hard_negative_lolos"],
        "menu_f1": round(float(ev_summary["menu_f1"]), 4),
        "item_precision": round(float(ev_summary["item_precision"]), 4),
        "item_recall": round(float(ev_summary["item_recall"]), 4),
        "pesanan_sempurna": round(float(ev_summary["pesanan_sempurna"]), 4),
        "nama_pemesan_acc": round(float(ev_summary["nama_pemesan_acc"]), 4),
        "item_note_f1": extra["notes_and_review"]["item_note_f1"],
        "tx_logistic_f1": extra["notes_and_review"]["tx_logistic_f1"],
        "edge2_needs_review_recall": extra["notes_and_review"]["edge2_needs_review_recall"],
        "edge2_total": extra["notes_and_review"]["edge2_total"],
        "decode_ms_p50": round(float(np.percentile(lat_decode, 50)), 2),
        "latensi_ms_p50": round(float(np.percentile(lat_e2e, 50)), 2),
        "latensi_ms_p95": round(float(np.percentile(lat_e2e, 95)), 2),
    }


def main() -> dict[str, Any]:
    df_dev = pd.read_csv(ROOT_DIR / "data" / "splits" / "dev.csv", dtype=str)
    df_test = pd.read_csv(ROOT_DIR / "data" / "splits" / "test.csv", dtype=str)
    assert len(df_dev) == 279 and len(df_test) == 71

    # 1. Ringkasan 5-Fold CV Dev (279 baris)
    dev_crf = _evaluate_dev_oof_stacked_crf(df_dev)

    # 2. Evaluasi Final 1x Locked Test (71 baris) untuk Model 1 (Stacked CRF)
    art_dir = ROOT_DIR / "artifacts" / "stacked_crf_v1"
    model = StackedCRFOrderParser.load(art_dir)
    preds_test, latencies_test = model.predict_df(df_test)

    probas_test: list[float] = []
    for _, row in df_test.iterrows():
        _, proba, _ = model.parser.parse_detail(str(row["Pesan_Gabungan"]), str(row["Pengirim_Bersih"]))
        probas_test.append(round(float(proba), 4))

    pred_dicts_test = [p.model_dump() for p in preds_test]
    ev_test, detail_df = evaluasi(df_test, pred_dicts_test, verbose=False)
    detail_df["baris_excel"] = df_test["excel_row"].astype(int).values
    detail_df["proba_pesanan"] = probas_test
    detail_df["needs_review"] = [p.needs_review for p in preds_test]
    detail_df["alasan_review"] = [p.alasan_review or "" for p in preds_test]

    train_vocab = extract_train_menu_vocab(df_dev)
    extra_test = evaluate_predictions(df_test, preds_test, train_menu_vocab=train_vocab)

    err_csv_path = ROOT_DIR / "artifacts" / "stacked_crf_test_errors.csv"
    detail_df.to_csv(err_csv_path, index=False)

    test_crf = {
        "model": "Stacked CRF (decode_hybrid, produksi)",
        "ITEM_F1": round(float(ev_test[KEY_ITEM_F1]), 4),
        "is_order_f1": round(float(ev_test["is_order_f1"]), 4),
        "is_order_precision": round(float(ev_test["is_order_precision"]), 4),
        "is_order_recall": round(float(ev_test["is_order_recall"]), 4),
        "hard_negative_lolos": ev_test["hard_negative_lolos"],
        "menu_f1": round(float(ev_test["menu_f1"]), 4),
        "item_precision": round(float(ev_test["item_precision"]), 4),
        "item_recall": round(float(ev_test["item_recall"]), 4),
        "pesanan_sempurna": round(float(ev_test["pesanan_sempurna"]), 4),
        "nama_pemesan_acc": round(float(ev_test["nama_pemesan_acc"]), 4),
        "item_note_f1": extra_test["notes_and_review"]["item_note_f1"],
        "tx_logistic_f1": extra_test["notes_and_review"]["tx_logistic_f1"],
        "edge2_needs_review_recall": None
        if extra_test["notes_and_review"]["edge2_total"] == 0
        else extra_test["notes_and_review"]["edge2_needs_review_recall"],
        "edge2_total": extra_test["notes_and_review"]["edge2_total"],
        "unseen_fuzzy_recall": extra_test["menu_extraction"]["unseen_fuzzy_recall"],
        "proxy_buyer_exact_acc": extra_test["buyer_name"]["proxy_exact_accuracy"],
        "by_difficulty": extra_test["by_difficulty"],
        "latensi_ms_p50": round(float(np.percentile(latencies_test, 50)), 2),
        "latensi_ms_p95": round(float(np.percentile(latencies_test, 95)), 2),
    }

    # 3. Gabungkan dengan hasil Model 2 (IndoBERT Two-Stage)
    ib_dev_rep = json.loads((NAUFAL_DIR / "indobert_official_dev_report.json").read_text(encoding="utf-8"))
    ib_test_rep = json.loads((NAUFAL_DIR / "indobert_official_test_report.json").read_text(encoding="utf-8"))

    ib_dev_by_name = {m["model"]: m for m in ib_dev_rep["comparison"]}
    ib_test_ev = ib_test_rep["metrics_evaluasi_py"]
    ib_test_pel = ib_test_rep["metrics_pelengkap"]

    test_indobert = {
        "model": "IndoBERT Two-Stage (decode_hybrid)",
        "ITEM_F1": round(float(ib_test_ev[KEY_ITEM_F1]), 4),
        "is_order_f1": round(float(ib_test_ev["is_order_f1"]), 4),
        "is_order_precision": round(float(ib_test_ev["is_order_precision"]), 4),
        "is_order_recall": round(float(ib_test_ev["is_order_recall"]), 4),
        "hard_negative_lolos": ib_test_ev["hard_negative_lolos"],
        "menu_f1": round(float(ib_test_ev["menu_f1"]), 4),
        "item_precision": round(float(ib_test_ev["item_precision"]), 4),
        "item_recall": round(float(ib_test_ev["item_recall"]), 4),
        "pesanan_sempurna": round(float(ib_test_ev["pesanan_sempurna"]), 4),
        "nama_pemesan_acc": round(float(ib_test_ev["nama_pemesan_acc"]), 4),
        "item_note_f1": ib_test_pel["item_note_f1"],
        "tx_logistic_f1": ib_test_pel["tx_logistic_f1"],
        "edge2_needs_review_recall_raw": ib_test_pel["edge2_needs_review_recall"],
        "edge2_needs_review_recall": None
        if extra_test["notes_and_review"]["edge2_total"] == 0
        else ib_test_pel["edge2_needs_review_recall"],
        "edge2_total": extra_test["notes_and_review"]["edge2_total"],
        "latensi_ms_p50": ib_test_rep["latensi_ms_p50"],
    }

    joblib_bytes = (art_dir / "model1_crf.joblib").stat().st_size
    final_report = {
        "metadata": {
            "date": "2026-12-10",
            "phase": "Fase 2 — Official Benchmark & Model Selection",
            "split_source": "ae/fatiyya/data_ner/split.csv (279 dev 5-fold / 71 locked test, zero-leakage)",
            "ground_truth_source": "ds/Dataset_Ground_Truth_Final.csv",
            "primary_evaluator": "ae/fatiyya/evaluasi.py (ITEM_F1)",
            "complementary_evaluator": "ae/production/src/evaluate.py",
            "post_processing": "ae/production/src/postprocess_hybrid.py::decode_hybrid",
        },
        "dev_5fold_cv_279": {
            "stacked_crf_hybrid": dev_crf,
            "stacked_crf_ke_json_only": ib_dev_by_name["Stacked CRF (ke_json murni, NB6)"],
            "indobert_two_stage_hybrid": ib_dev_by_name["IndoBERT Two-Stage (decode_hybrid)"],
            "indobert_ner_only_hybrid": ib_dev_by_name["IndoBERT NER-Only (decode_hybrid)"],
        },
        "locked_test_1x_71": {
            "stacked_crf_hybrid": test_crf,
            "indobert_two_stage_hybrid": test_indobert,
        },
        "deployment_comparison": {
            "selected_production_model": "stacked_crf_v1 (Stacked CRF + decode_hybrid)",
            "stacked_crf_artifact_bytes": joblib_bytes,
            "stacked_crf_artifact_kb": round(joblib_bytes / 1024, 1),
            "indobert_weights_approx_mb": 947,
            "stacked_crf_runtime": "CPU-only (scikit-learn + sklearn-crfsuite, tanpa torch/transformers)",
            "indobert_runtime": "GPU T4 untuk latensi ~18-23 ms/pesan (~500 MB per stage, total ~947 MB)",
        },
        "edge2_audit_note": (
            "Seluruh 7 sampel Edge Case 2 (nominal rupiah: baris 27, 316, 318; pesanan bersyarat: "
            "baris 153, 161, 292, 322) berada di dev.csv, sehingga edge2_total = 0 pada test.csv (71 baris). "
            "Nilai 0.0 pada indobert_official_test_report.json berasal dari 0/max(0, 1) (N/A, bukan kegagalan model)."
        ),
    }

    report_path = ROOT_DIR / "artifacts" / "final_benchmark_report.json"
    report_path.write_text(json.dumps(final_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("=== FINAL BENCHMARK REPORT (Fase 2) ===")
    print(json.dumps(final_report, indent=2, ensure_ascii=False))
    print(f"\nTersimpan: {err_csv_path}")
    print(f"Tersimpan: {report_path}")
    return final_report


if __name__ == "__main__":
    main()
