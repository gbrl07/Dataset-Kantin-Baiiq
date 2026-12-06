"""Pipeline Training 5-Fold CV, Evaluasi Locked Test Set, & Perbandingan Model 1 vs Model 2."""

from __future__ import annotations

import argparse
import gc
import json
import sys
import time
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.bio_aligner import audit_alignment  # noqa: E402
from src.evaluate import evaluate_predictions, extract_train_menu_vocab  # noqa: E402
from src.models.baseline_crf import BaselineCRFOrderParser  # noqa: E402
from src.models.neural_parser import IndoBERTOrderParser  # noqa: E402


def _aggregate_fold_metrics(fold_metrics: list[dict[str, Any]]) -> dict[str, Any]:
    """Menghitung rata-rata dan standar deviasi metrik utama lintas fold CV."""
    def _stats(vals: list[float]) -> dict[str, float]:
        arr = [v for v in vals if v is not None]
        if not arr:
            return {"mean": 0.0, "std": 0.0}
        return {"mean": round(float(np.mean(arr)), 4), "std": round(float(np.std(arr)), 4)}

    return {
        "binary_f1": _stats([m["binary_order"]["f1"] for m in fold_metrics]),
        "binary_precision": _stats([m["binary_order"]["precision"] for m in fold_metrics]),
        "binary_recall": _stats([m["binary_order"]["recall"] for m in fold_metrics]),
        "hard_negative_fpr": _stats([m["binary_order"]["hard_negative_fpr"] for m in fold_metrics]),
        "buyer_exact_acc": _stats([m["buyer_name"]["exact_accuracy"] for m in fold_metrics]),
        "proxy_buyer_exact_acc": _stats([m["buyer_name"]["proxy_exact_accuracy"] for m in fold_metrics]),
        "menu_exact_f1": _stats([m["menu_extraction"]["exact_f1"] for m in fold_metrics]),
        "menu_fuzzy_f1": _stats([m["menu_extraction"]["fuzzy_f1"] for m in fold_metrics]),
        "unseen_menu_fuzzy_recall": _stats([m["menu_extraction"]["unseen_fuzzy_recall"] for m in fold_metrics]),
        "qty_exact_acc": _stats([m["quantity"]["matched_item_qty_exact_acc"] for m in fold_metrics]),
        "order_total_qty_exact": _stats([m["quantity"]["order_total_qty_exact_acc"] for m in fold_metrics]),
        "item_note_f1": _stats([m["notes_and_review"]["item_note_f1"] for m in fold_metrics]),
        "tx_logistic_f1": _stats([m["notes_and_review"]["tx_logistic_f1"] for m in fold_metrics]),
    }


def run_cv_for_model(
    model_name: str,
    model_factory: Callable[[], Any],
    df_dev: pd.DataFrame,
    n_folds: int = 5,
) -> dict[str, Any]:
    """Menjalankan StratifiedGroupKFold CV pada df_dev."""
    print(f"\n>>> Menjalankan {n_folds}-Fold CV untuk {model_name}...")
    fold_metrics: list[dict[str, Any]] = []
    oof_preds: list[Any] = [None] * len(df_dev)
    all_latencies: list[float] = []
    train_times: list[float] = []

    for fold in range(n_folds):
        val_mask = df_dev["cv_fold"].astype(int) == fold
        df_tr = df_dev.loc[~val_mask].reset_index(drop=True)
        df_va = df_dev.loc[val_mask].reset_index(drop=True)

        model = model_factory()
        tr_info = model.fit(df_tr)
        train_times.append(tr_info["train_seconds"])

        preds, lats = model.predict_df(df_va)
        all_latencies.extend(lats)

        val_indices = df_dev.index[val_mask].tolist()
        for pos, orig_idx in enumerate(val_indices):
            oof_preds[orig_idx] = preds[pos]

        tr_vocab = extract_train_menu_vocab(df_tr)
        m_fold = evaluate_predictions(df_va, preds, train_menu_vocab=tr_vocab)
        fold_metrics.append(m_fold)
        print(
            f"  Fold {fold} ({tr_info['train_seconds']:.1f}s) | "
            f"BinF1={m_fold['binary_order']['f1']:.4f} | "
            f"MenuExactF1={m_fold['menu_extraction']['exact_f1']:.4f} | "
            f"MenuFuzzyF1={m_fold['menu_extraction']['fuzzy_f1']:.4f} | "
            f"QtyAcc={m_fold['quantity']['matched_item_qty_exact_acc']:.4f}"
        )

        del model
        gc.collect()

    oof_metrics = evaluate_predictions(df_dev, oof_preds, train_menu_vocab=None)
    cv_agg = _aggregate_fold_metrics(fold_metrics)
    return {
        "cv_summary_mean_std": cv_agg,
        "oof_overall": oof_metrics,
        "fold_train_seconds_mean": round(float(np.mean(train_times)), 2),
        "latency_ms_p50": round(float(np.percentile(all_latencies, 50)), 2),
        "latency_ms_p95": round(float(np.percentile(all_latencies, 95)), 2),
    }


def evaluate_on_locked_test(
    model_name: str,
    model_factory: Callable[[], Any],
    df_dev: pd.DataFrame,
    df_test: pd.DataFrame,
    save_dir: Path,
    quantize_cpu: bool = False,
) -> dict[str, Any]:
    """Melatih model penuh pada seluruh df_dev (280 baris) dan mengevaluasi sekali di Locked Test (70 baris)."""
    print(f"\n>>> Training final {model_name} pada 100% Dev ({len(df_dev)} baris) & evaluasi Locked Test ({len(df_test)} baris)...")
    model = model_factory()
    tr_info = model.fit(df_dev)
    model.save(save_dir)

    if quantize_cpu and hasattr(model, "quantize_for_cpu"):
        # Simpan juga versi terkuantisasi untuk benchmark serving CPU
        q_dir = save_dir.parent / f"{save_dir.name}_int8"
        q_dir.mkdir(parents=True, exist_ok=True)
        model.quantize_for_cpu()

    preds, lats = model.predict_df(df_test)
    dev_vocab = extract_train_menu_vocab(df_dev)
    metrics = evaluate_predictions(df_test, preds, train_menu_vocab=dev_vocab)

    print(
        f"  [TEST {model_name}] BinF1={metrics['binary_order']['f1']:.4f} "
        f"(HN-FPR={metrics['binary_order']['hard_negative_fpr']:.4f}) | "
        f"MenuExactF1={metrics['menu_extraction']['exact_f1']:.4f} | "
        f"MenuFuzzyF1={metrics['menu_extraction']['fuzzy_f1']:.4f} | "
        f"UnseenRecall={metrics['menu_extraction']['unseen_fuzzy_recall']} | "
        f"QtyAcc={metrics['quantity']['matched_item_qty_exact_acc']:.4f} | "
        f"P50={np.percentile(lats, 50):.1f}ms"
    )

    del model
    gc.collect()

    return {
        "train_seconds": tr_info["train_seconds"],
        "test_metrics": metrics,
        "latency_ms_p50": round(float(np.percentile(lats, 50)), 2),
        "latency_ms_p95": round(float(np.percentile(lats, 95)), 2),
        "saved_path": str(save_dir.relative_to(ROOT_DIR)),
    }


def _build_markdown_report(report: dict[str, Any]) -> str:
    m1_cv = report["models"]["model1_baseline_crf"]["cv"]["cv_summary_mean_std"]
    m2_cv = report["models"]["model2_indobert"]["cv"]["cv_summary_mean_std"]
    m1_te = report["models"]["model1_baseline_crf"]["locked_test"]["test_metrics"]
    m2_te = report["models"]["model2_indobert"]["locked_test"]["test_metrics"]

    lines = [
        "# Ringkasan Evaluasi Komparatif Model AI Order Parser",
        "",
        f"- **BIO Alignment Coverage (Dev 280 baris)**: `{report['bio_alignment_dev']['item_coverage'] * 100:.2f}%` "
        f"({report['bio_alignment_dev']['matched_valid_items']}/{report['bio_alignment_dev']['total_valid_items']} item)",
        "",
        "## 1. Performa 5-Fold StratifiedGroupKFold CV (280 Baris Dev)",
        "",
        "| Metrik | Model 1: TF-IDF+Linear + BIO-CRF | Model 2: Fine-Tuned IndoBERT Two-Stage |",
        "| :--- | :---: | :---: |",
        f"| Order Detection F1 (Binary) | {m1_cv['binary_f1']['mean']:.4f} ± {m1_cv['binary_f1']['std']:.4f} | {m2_cv['binary_f1']['mean']:.4f} ± {m2_cv['binary_f1']['std']:.4f} |",
        f"| Hard-Negative FPR (lebih rendah lebih baik) | {m1_cv['hard_negative_fpr']['mean']:.4f} | {m2_cv['hard_negative_fpr']['mean']:.4f} |",
        f"| Nama Pemesan Exact Acc | {m1_cv['buyer_exact_acc']['mean']:.4f} | {m2_cv['buyer_exact_acc']['mean']:.4f} |",
        f"| Menu Normalized Exact F1 | {m1_cv['menu_exact_f1']['mean']:.4f} ± {m1_cv['menu_exact_f1']['std']:.4f} | {m2_cv['menu_exact_f1']['mean']:.4f} ± {m2_cv['menu_exact_f1']['std']:.4f} |",
        f"| Menu Fuzzy Match F1 (>=85) | {m1_cv['menu_fuzzy_f1']['mean']:.4f} ± {m1_cv['menu_fuzzy_f1']['std']:.4f} | {m2_cv['menu_fuzzy_f1']['mean']:.4f} ± {m2_cv['menu_fuzzy_f1']['std']:.4f} |",
        f"| Unseen/Singleton Menu Recall | {m1_cv['unseen_menu_fuzzy_recall']['mean']:.4f} | {m2_cv['unseen_menu_fuzzy_recall']['mean']:.4f} |",
        f"| Kuantitas Porsi Exact Acc | {m1_cv['qty_exact_acc']['mean']:.4f} | {m2_cv['qty_exact_acc']['mean']:.4f} |",
        f"| Catatan Item F1 | {m1_cv['item_note_f1']['mean']:.4f} | {m2_cv['item_note_f1']['mean']:.4f} |",
        f"| Catatan Transaksi/Logistik F1 | {m1_cv['tx_logistic_f1']['mean']:.4f} | {m2_cv['tx_logistic_f1']['mean']:.4f} |",
        "",
        "## 2. Performa Final pada Locked Test Set (70 Baris, Zero-Leakage)",
        "",
        "| Metrik | Model 1: TF-IDF+Linear + BIO-CRF | Model 2: Fine-Tuned IndoBERT Two-Stage |",
        "| :--- | :---: | :---: |",
        f"| Order Detection F1 (Binary) | {m1_te['binary_order']['f1']:.4f} | {m2_te['binary_order']['f1']:.4f} |",
        f"| Hard-Negative FPR | {m1_te['binary_order']['hard_negative_fpr']:.4f} ({m1_te['binary_order']['hard_negative_fp']}/{m1_te['binary_order']['hard_negative_total']}) | {m2_te['binary_order']['hard_negative_fpr']:.4f} ({m2_te['binary_order']['hard_negative_fp']}/{m2_te['binary_order']['hard_negative_total']}) |",
        f"| Nama Pemesan Exact Acc | {m1_te['buyer_name']['exact_accuracy']:.4f} | {m2_te['buyer_name']['exact_accuracy']:.4f} |",
        f"| Proxy Order Buyer Exact Acc | {m1_te['buyer_name']['proxy_exact_accuracy']:.4f} | {m2_te['buyer_name']['proxy_exact_accuracy']:.4f} |",
        f"| Menu Normalized Exact F1 | {m1_te['menu_extraction']['exact_f1']:.4f} | {m2_te['menu_extraction']['exact_f1']:.4f} |",
        f"| Menu Fuzzy Match F1 (>=85) | {m1_te['menu_extraction']['fuzzy_f1']:.4f} | {m2_te['menu_extraction']['fuzzy_f1']:.4f} |",
        f"| Unseen Menu Fuzzy Recall | {m1_te['menu_extraction']['unseen_fuzzy_recall']} | {m2_te['menu_extraction']['unseen_fuzzy_recall']} |",
        f"| Kuantitas Porsi Exact Acc | {m1_te['quantity']['matched_item_qty_exact_acc']:.4f} | {m2_te['quantity']['matched_item_qty_exact_acc']:.4f} |",
        f"| Order Total Porsi Exact Acc | {m1_te['quantity']['order_total_qty_exact_acc']:.4f} | {m2_te['quantity']['order_total_qty_exact_acc']:.4f} |",
        f"| Catatan Item F1 | {m1_te['notes_and_review']['item_note_f1']:.4f} | {m2_te['notes_and_review']['item_note_f1']:.4f} |",
        f"| Catatan Transaksi/Logistik F1 | {m1_te['notes_and_review']['tx_logistic_f1']:.4f} | {m2_te['notes_and_review']['tx_logistic_f1']:.4f} |",
        f"| Edge Case 2 `needs_review` Recall | {m1_te['notes_and_review']['edge2_needs_review_recall']:.4f} | {m2_te['notes_and_review']['edge2_needs_review_recall']:.4f} |",
        f"| Latensi CPU P50 / P95 (ms/pesan) | {report['models']['model1_baseline_crf']['locked_test']['latency_ms_p50']} / {report['models']['model1_baseline_crf']['locked_test']['latency_ms_p95']} ms | {report['models']['model2_indobert']['locked_test']['latency_ms_p50']} / {report['models']['model2_indobert']['locked_test']['latency_ms_p95']} ms |",
        "",
        f"**Rekomendasi Model Terpilih**: `{report['selected_model']}`",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train & evaluate Model 1 (CRF) vs Model 2 (IndoBERT).")
    parser.add_argument("--cv-folds", type=int, default=5)
    parser.add_argument("--s1-epochs", type=int, default=5)
    parser.add_argument("--s2-epochs", type=int, default=8)
    args = parser.parse_args()

    splits_dir = ROOT_DIR / "data" / "splits"
    df_dev = pd.read_csv(splits_dir / "dev.csv", dtype=str)
    df_test = pd.read_csv(splits_dir / "test.csv", dtype=str)

    bio_audit = audit_alignment(df_dev)
    print(f"Audit BIO Alignment (Dev): {bio_audit['matched_valid_items']}/{bio_audit['total_valid_items']} item ({bio_audit['item_coverage']*100:.2f}%)")

    m1_factory = lambda: BaselineCRFOrderParser(order_threshold=0.5, random_state=42)
    m2_factory = lambda: IndoBERTOrderParser(
        s1_epochs=args.s1_epochs,
        s2_epochs=args.s2_epochs,
        random_state=42,
    )

    m1_cv = run_cv_for_model("Model 1 (Baseline CRF)", m1_factory, df_dev, n_folds=args.cv_folds)
    m2_cv = run_cv_for_model("Model 2 (IndoBERT Two-Stage)", m2_factory, df_dev, n_folds=args.cv_folds)

    models_dir = ROOT_DIR / "artifacts" / "models"
    m1_test = evaluate_on_locked_test(
        "Model 1 (Baseline CRF)", m1_factory, df_dev, df_test, models_dir / "model1_baseline_crf"
    )
    m2_test = evaluate_on_locked_test(
        "Model 2 (IndoBERT Two-Stage)", m2_factory, df_dev, df_test, models_dir / "model2_indobert"
    )

    # Pilih pemenang berdasar skor gabungan kualitas pada Locked Test + CV
    def _composite_score(te: dict[str, Any], cv: dict[str, Any]) -> float:
        return (
            0.25 * te["binary_order"]["f1"]
            + 0.30 * te["menu_extraction"]["fuzzy_f1"]
            + 0.20 * te["menu_extraction"]["exact_f1"]
            + 0.15 * te["quantity"]["matched_item_qty_exact_acc"]
            + 0.10 * cv["cv_summary_mean_std"]["menu_fuzzy_f1"]["mean"]
        )

    score_m1 = _composite_score(m1_test["test_metrics"], m1_cv)
    score_m2 = _composite_score(m2_test["test_metrics"], m2_cv)
    selected = "model2_indobert" if score_m2 >= score_m1 else "model1_baseline_crf"

    report = {
        "bio_alignment_dev": bio_audit,
        "selected_model": selected,
        "composite_scores": {"model1_baseline_crf": round(score_m1, 4), "model2_indobert": round(score_m2, 4)},
        "models": {
            "model1_baseline_crf": {"cv": m1_cv, "locked_test": m1_test},
            "model2_indobert": {"cv": m2_cv, "locked_test": m2_test},
        },
    }

    artifacts_dir = ROOT_DIR / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    with open(artifacts_dir / "evaluation_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    md_summary = _build_markdown_report(report)
    with open(artifacts_dir / "evaluation_summary.md", "w", encoding="utf-8") as f:
        f.write(md_summary)

    print("\n" + md_summary)


if __name__ == "__main__":
    main()
