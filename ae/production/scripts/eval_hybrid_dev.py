"""Evaluasi dev 5-fold OOF: Stacking CRF + post-processing hybrid (split resmi, fold resmi).

- Data latih/fold: ae/fatiyya/data_ner/dev.jsonl (tag BIO 5 entitas, fold = cv_fold di data/splits/dev.csv).
- Metrik utama: ITEM_F1 dari ae/fatiyya/evaluasi.py (kesepakatan tim AE 9 Des 2026).
- Metrik pelengkap: src/evaluate.py (Naufal) -> item_note_f1, tx_logistic_f1, latensi.
- Pembanding: ke_json murni (= Model 1 di NB6, harus 0.974).
Test set TIDAK disentuh.

Jalankan:  python scripts/eval_hybrid_dev.py
"""

from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn_crfsuite
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")
ROOT_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = ROOT_DIR.parent.parent
FAT = REPO_ROOT / "ae" / "fatiyya"
for p in (ROOT_DIR, FAT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from evaluasi import evaluasi  # noqa: E402  (ae/fatiyya/evaluasi.py)
from src.evaluate import evaluate_predictions  # noqa: E402
from src.models import parser_crf as pc  # noqa: E402
from src.postprocess_hybrid import decode_hybrid  # noqa: E402

KUNCI = "ITEM_F1 (menu+porsi) [METRIK UTAMA]"


def main() -> dict:
    dev = [json.loads(l) for l in open(FAT / "data_ner" / "dev.jsonl", encoding="utf-8")]
    for r in dev:
        r["tok"] = pc.tokenisasi(r["teks"])
    gt = pd.read_csv(REPO_ROOT / "ds" / "Dataset_Ground_Truth_Final.csv", dtype=str)
    gt_dev = gt.loc[[r["baris_excel"] - 2 for r in dev]]
    pengirim = {r["baris_excel"]: gt.loc[r["baris_excel"] - 2, "Pengirim_Bersih"] for r in dev}

    split_dev = pd.read_csv(ROOT_DIR / "data" / "splits" / "dev.csv", dtype=str)
    fold_resmi = dict(zip(split_dev["excel_row"].astype(int), split_dev["cv_fold"].astype(int)))
    assert all(fold_resmi[r["baris_excel"]] == r["fold"] for r in dev), "fold dev.jsonl != data/splits/dev.csv"

    # CRF OOF -> ke_json -> Tahap 1 OOF (identik dengan NB6 bagian 4d, Model 1 FINAL)
    tags, inti, proba = {}, {}, {}
    for k in range(5):
        latih = [r for r in dev if r["fold"] != k]
        uji = [r for r in dev if r["fold"] == k]
        crf = sklearn_crfsuite.CRF(algorithm="lbfgs", c1=0.1, c2=0.1, max_iterations=200,
                                   all_possible_transitions=True)
        crf.fit([pc.fitur_kalimat(r) for r in latih], [r["tags"] for r in latih])
        for r, t in zip(uji, crf.predict([pc.fitur_kalimat(r) for r in uji])):
            tags[r["baris_excel"]] = list(t)
            inti[r["baris_excel"]] = pc.ke_json(r, list(t), pengirim[r["baris_excel"]])
    for k in range(5):
        latih = [r for r in dev if r["fold"] != k]
        uji = [r for r in dev if r["fold"] == k]
        vec = pc.buat_tfidf()
        Xtr = pc.matriks(vec, latih, [inti[r["baris_excel"]] for r in latih], True)
        Xte = pc.matriks(vec, uji, [inti[r["baris_excel"]] for r in uji], False)
        clf = LogisticRegression(class_weight="balanced", C=1.0, max_iter=2000)
        clf.fit(Xtr, [r["is_order"] for r in latih])
        for r, p in zip(uji, clf.predict_proba(Xte)[:, 1]):
            proba[r["baris_excel"]] = float(p)

    pred_kejson, pred_hybrid, lat = [], [], []
    for r in dev:
        b = r["baris_excel"]
        gate = proba[b] >= 0.5
        pred_kejson.append(inti[b] if gate else pc.bukan_pesanan())
        t0 = time.perf_counter()
        pred_hybrid.append(decode_hybrid(r["teks"], pengirim[b], gate, proba[b], tags[b], r=r))
        lat.append((time.perf_counter() - t0) * 1000)

    hasil = {}
    for nama, pred in (("ke_json murni (NB6)", pred_kejson),
                       ("hybrid (produksi)", [p.model_dump() for p in pred_hybrid])):
        s, _ = evaluasi(gt_dev, pred, verbose=False)
        per = [evaluasi(gt_dev.iloc[idx], [pred[i] for i in idx], verbose=False)[0][KUNCI]
               for idx in ([i for i, r in enumerate(dev) if r["fold"] == k] for k in range(5))]
        hasil[nama] = {"ITEM_F1": round(s[KUNCI], 4), "ITEM_F1_fold": f"{np.mean(per):.3f} ± {np.std(per):.3f}",
                       "is_order_f1": round(s["is_order_f1"], 4), "hard_negative_lolos": s["hard_negative_lolos"],
                       "pesanan_sempurna": round(s["pesanan_sempurna"], 4),
                       "nama_pemesan_acc": round(s["nama_pemesan_acc"], 4)}

    df_dev = split_dev.set_index(split_dev["excel_row"].astype(int)).loc[[r["baris_excel"] for r in dev]]
    m = evaluate_predictions(df_dev.reset_index(drop=True), pred_hybrid, train_menu_vocab=None)
    hasil["hybrid (produksi)"].update({
        "item_note_f1": m["notes_and_review"]["item_note_f1"],
        "tx_logistic_f1": m["notes_and_review"]["tx_logistic_f1"],
        "decode_ms_p50": round(float(np.percentile(lat, 50)), 2),
    })
    print(json.dumps(hasil, indent=2, ensure_ascii=False))
    return hasil


if __name__ == "__main__":
    main()
