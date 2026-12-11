"""Eksperimen 9 Des 2026: post-processing mana yang dipakai bersama untuk CRF & IndoBERT?

Membandingkan `ke_json` (ae/fatiyya/parser_crf.py) vs `decode_predictions_to_order`
(ae/production/src/postprocess.py) dengan:
  - tag BIO yang SAMA (CRF: 5-fold OOF fitur lengkap c1=c2=0.1; IndoBERT: OOF NB7 di oof_indobert_dev.json),
  - gating pesanan/bukan yang SAMA (proba Tahap 1 >= 0.5 DAN ada tag MENU),
  - evaluator yang SAMA (evaluasi.py, metrik utama ITEM_F1), split resmi data_ner/split.csv (dev 279).
Hanya post-processing yang berbeda.

Adaptor ke decoder Naufal: token dari tokenizer Fatiyya, token '<NL>' disisipkan tiap ganti baris,
label NAME -> BUYER. Catatan: tag mengikuti konvensi BIO Fatiyya, jadi decoder Naufal sedikit dirugikan.

Jalankan dari mana saja:  python ae/fatiyya/hasil_eksperimen/banding_postprocessing.py
Keluaran: banding_postprocessing.csv (ringkasan) & banding_postprocessing_beda.csv (baris yang berbeda).

Hasil 9 Des 2026 (ITEM_F1, rata-rata ± std fold):
  Sebelum fix bug serundeng di production/src/preprocess.py:
    CRF      + ke_json 0.974 ± 0.012 | + decoder Naufal 0.957 ± 0.008
    IndoBERT + ke_json 0.954 ± 0.012 | + decoder Naufal 0.940 ± 0.008
  Setelah fix (decoder Naufal 0.968 / 0.951; sisa beda baris CRF: 5 ke_json, 1 Naufal):
    CRF      + ke_json 0.974 ± 0.012 | + decoder Naufal 0.968 ± 0.012
    IndoBERT + ke_json 0.954 ± 0.012 | + decoder Naufal 0.951 ± 0.008
"""
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn_crfsuite
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings('ignore')
HERE = Path(__file__).resolve().parent
FAT = HERE.parent
AE = FAT.parent
sys.path.insert(0, str(FAT))
sys.path.insert(0, str(AE / 'production'))

import parser_crf as pc  # noqa: E402
from evaluasi import evaluasi  # noqa: E402
from src.postprocess import decode_predictions_to_order  # noqa: E402

KUNCI = 'ITEM_F1 (menu+porsi) [METRIK UTAMA]'

dev = [json.loads(l) for l in open(FAT / 'data_ner' / 'dev.jsonl', encoding='utf-8')]
for r in dev:
    r['tok'] = pc.tokenisasi(r['teks'])
assert all([t[0] for t in r['tok']] == r['tokens'] for r in dev)
gt = pd.read_csv(AE.parent / 'ds' / 'Dataset_Ground_Truth_Final.csv', dtype=str)
gt_dev = gt.loc[[r['baris_excel'] - 2 for r in dev]]
pengirim = {r['baris_excel']: gt.loc[r['baris_excel'] - 2, 'Pengirim_Bersih'] for r in dev}

# ---- Tag CRF OOF + proba Tahap 1 OOF (identik dengan NB6 Model 1 FINAL) ----
tags_crf, pred_crf, proba_crf = {}, {}, {}
for k in range(5):
    latih = [r for r in dev if r['fold'] != k]
    uji = [r for r in dev if r['fold'] == k]
    crf = sklearn_crfsuite.CRF(algorithm='lbfgs', c1=0.1, c2=0.1, max_iterations=200, all_possible_transitions=True)
    crf.fit([pc.fitur_kalimat(r) for r in latih], [r['tags'] for r in latih])
    for r, t in zip(uji, crf.predict([pc.fitur_kalimat(r) for r in uji])):
        tags_crf[r['baris_excel']] = list(t)
        pred_crf[r['baris_excel']] = pc.ke_json(r, list(t), pengirim[r['baris_excel']])
for k in range(5):
    latih = [r for r in dev if r['fold'] != k]
    uji = [r for r in dev if r['fold'] == k]
    vec = pc.buat_tfidf()
    Xtr = pc.matriks(vec, latih, [pred_crf[r['baris_excel']] for r in latih], True)
    Xte = pc.matriks(vec, uji, [pred_crf[r['baris_excel']] for r in uji], False)
    clf = LogisticRegression(class_weight='balanced', C=1.0, max_iter=2000).fit(Xtr, [r['is_order'] for r in latih])
    for r, p in zip(uji, clf.predict_proba(Xte)[:, 1]):
        proba_crf[r['baris_excel']] = float(p)

# ---- Tag IndoBERT OOF (NB7) ----
ib = json.load(open(HERE / 'oof_indobert_dev.json', encoding='utf-8'))
tags_ib = {int(k): v['tags'] for k, v in ib.items()}
proba_ib = {int(k): v['proba'] for k, v in ib.items()}
assert all(len(tags_ib[r['baris_excel']]) == len(r['tok']) for r in dev)


def ke_naufal(r, tags, gate, proba):
    toks, tg, prev = [], [], None
    for (w, _, _, baris), t in zip(r['tok'], tags):
        if prev is not None and baris != prev:
            toks.append('<NL>')
            tg.append('O')
        prev = baris
        toks.append(w)
        tg.append(t.replace('-NAME', '-BUYER'))
    out = decode_predictions_to_order(r['teks'], pengirim[r['baris_excel']], gate, proba, toks, tg).model_dump()
    out.pop('metode_antar_terdeteksi', None)
    return out


ringkasan, beda = [], []
for model, tags, proba in (('CRF', tags_crf, proba_crf), ('IndoBERT', tags_ib, proba_ib)):
    pf, pn = [], []
    for r in dev:
        b, t = r['baris_excel'], tags[r['baris_excel']]
        gate = proba[b] >= 0.5 and any(x.endswith('MENU') for x in t)
        pf.append(pc.ke_json(r, t, pengirim[b]) if gate else pc.bukan_pesanan())
        pn.append(ke_naufal(r, t, gate, proba[b]))
    det = {}
    for nama, pred in (('ke_json (Fatiyya)', pf), ('decode_predictions_to_order (Naufal)', pn)):
        s, det[nama] = evaluasi(gt_dev, pred, verbose=False)
        per = [evaluasi(gt_dev.iloc[idx], [pred[i] for i in idx], verbose=False)[0][KUNCI]
               for idx in ([i for i, r in enumerate(dev) if r['fold'] == k] for k in range(5))]
        ringkasan.append({'tag_dari': model, 'post_processing': nama, 'ITEM_F1': round(s[KUNCI], 3),
                          'ITEM_F1_fold': f'{np.mean(per):.3f} ± {np.std(per):.3f}',
                          'item_precision': round(s['item_precision'], 3), 'item_recall': round(s['item_recall'], 3),
                          'menu_f1': round(s['menu_f1'], 3), 'pesanan_sempurna': round(s['pesanan_sempurna'], 3),
                          'nama_pemesan_acc': round(s['nama_pemesan_acc'], 3)})
    a, n = det['ke_json (Fatiyya)'], det['decode_predictions_to_order (Naufal)']
    for i in np.where(a.cocok_menu_qty.values != n.cocok_menu_qty.values)[0]:
        beda.append({'tag_dari': model, 'baris_excel': a.baris_excel.iloc[i],
                     'lebih_baik': 'ke_json' if a.cocok_menu_qty.iloc[i] > n.cocok_menu_qty.iloc[i] else 'Naufal',
                     'teks': a.teks.iloc[i], 'gold': a.gold_items.iloc[i],
                     'pred_ke_json': a.pred_items.iloc[i], 'pred_naufal': n.pred_items.iloc[i]})

tabel = pd.DataFrame(ringkasan)
tabel.to_csv(HERE / 'banding_postprocessing.csv', index=False)
pd.DataFrame(beda).to_csv(HERE / 'banding_postprocessing_beda.csv', index=False)
print(tabel.to_string(index=False))
print('\nBaris berbeda:', pd.DataFrame(beda).groupby(['tag_dari', 'lebih_baik']).size().to_dict())
