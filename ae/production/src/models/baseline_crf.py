"""Model 1 (Baseline Terlatih): Two-Stage TF-IDF + Linear Classifier & BIO-CRF."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd
import sklearn_crfsuite
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC

from src.bio_aligner import align_row_to_bio
from src.postprocess import decode_predictions_to_order
from src.preprocess import (
    AKUN_STAF,
    KATA_MENU_RE,
    POLA_CATATAN,
    POLA_KONDISIONAL_RE,
    POLA_LOGISTIK_RE,
    POLA_RUPIAH_RE,
    SATUAN_PORSI,
    apply_lexical_normalization,
    clean_message_text,
    extract_structural_features_dict,
    tokenize_message,
)
from src.schema import OrderParseResponse


class MessageRoleTextExtractor(BaseEstimator, TransformerMixin):
    """Mengekstrak string '[ROLE] teks_bersih' dari DataFrame/list input."""

    def fit(self, X: Any, y: Any = None) -> "MessageRoleTextExtractor":
        return self

    def transform(self, X: Any) -> list[str]:
        out: list[str] = []
        for item in X:
            pesan, pengirim = item
            role = "STAF" if (pengirim and str(pengirim).strip() in AKUN_STAF) else "PELANGGAN"
            out.append(f"[{role}] {clean_message_text(pesan)}")
        return out


class StructuralFeatureExtractor(BaseEstimator, TransformerMixin):
    """Mengekstrak matriks fitur domain numerik untuk Stage 1 Order Classifier."""

    def fit(self, X: Any, y: Any = None) -> "StructuralFeatureExtractor":
        return self

    def transform(self, X: Any) -> np.ndarray:
        rows = [extract_structural_features_dict(pesan, pengirim) for pesan, pengirim in X]
        keys = sorted(rows[0].keys()) if rows else []
        return np.array([[r[k] for k in keys] for r in rows], dtype=float)


def _compute_token_context_meta(tokens: list[str]) -> list[dict[str, Any]]:
    """Menghitung metadata posisi baris dan status tanda kurung per token."""
    meta: list[dict[str, Any]] = []
    line_idx = 0
    pos_in_line = 0
    paren_depth = 0
    total_lines = tokens.count("<NL>") + 1

    for tok in tokens:
        if tok == "(":
            paren_depth += 1
        meta.append({
            "line_idx": line_idx,
            "pos_in_line": pos_in_line,
            "in_paren": paren_depth > 0,
            "is_first_line": line_idx == 0,
            "is_last_line": line_idx == (total_lines - 1),
        })
        if tok == ")":
            paren_depth = max(0, paren_depth - 1)
        if tok == "<NL>":
            line_idx += 1
            pos_in_line = 0
        else:
            pos_in_line += 1
    return meta


def _single_token_features(
    tokens: list[str],
    meta: list[dict[str, Any]],
    i: int,
    is_staff: bool,
) -> dict[str, Any]:
    tok = tokens[i]
    low = tok.lower()
    norm = apply_lexical_normalization(low)
    m = meta[i]

    feats: dict[str, Any] = {
        "bias": 1.0,
        "tok.lower": low,
        "tok.norm": norm,
        "tok.prefix2": low[:2],
        "tok.prefix3": low[:3],
        "tok.suffix2": low[-2:],
        "tok.suffix3": low[-3:],
        "tok.is_nl": tok == "<NL>",
        "tok.is_digit": tok.isdigit(),
        "tok.is_rupiah": bool(POLA_RUPIAH_RE.match(low)),
        "tok.is_unit": low in SATUAN_PORSI,
        "tok.is_menu_kw": bool(KATA_MENU_RE.search(norm)),
        "tok.is_log_kw": bool(POLA_LOGISTIK_RE.search(low)),
        "tok.is_note_kw": bool(POLA_CATATAN.search(low) or POLA_KONDISIONAL_RE.search(low)),
        "tok.is_paren": tok in {"(", ")"},
        "tok.is_star": tok == "*",
        "tok.is_plus": tok == "+",
        "tok.is_up": tok == "👆",
        "tok.is_comma": tok == ",",
        "tok.is_colon": tok == ":",
        "tok.is_slash": tok == "/",
        "tok.is_dot": tok == ".",
        "tok.in_paren": m["in_paren"],
        "tok.is_first_line": m["is_first_line"],
        "tok.is_last_line": m["is_last_line"],
        "tok.pos_0": m["pos_in_line"] == 0,
        "tok.pos_1": m["pos_in_line"] == 1,
        "msg.is_staff": is_staff,
    }

    for offset in (-2, -1, 1, 2):
        j = i + offset
        tag = f"{offset:+d}"
        if 0 <= j < len(tokens):
            ntok = tokens[j]
            nlow = ntok.lower()
            nnorm = apply_lexical_normalization(nlow)
            feats[f"{tag}:tok.lower"] = nlow
            feats[f"{tag}:tok.norm"] = nnorm
            feats[f"{tag}:is_nl"] = ntok == "<NL>"
            feats[f"{tag}:is_digit"] = ntok.isdigit()
            feats[f"{tag}:is_menu_kw"] = bool(KATA_MENU_RE.search(nnorm))
            feats[f"{tag}:is_log_kw"] = bool(POLA_LOGISTIK_RE.search(nlow))
            feats[f"{tag}:is_up"] = ntok == "👆"
            feats[f"{tag}:is_plus"] = ntok == "+"
        else:
            feats[f"{tag}:BOUNDARY"] = "BOS" if j < 0 else "EOS"

    return feats


def sent_to_crf_features(tokens: list[str], pengirim: Optional[str] = None) -> list[dict[str, Any]]:
    """Mengekstrak daftar fitur CRF untuk seluruh token dalam satu pesan."""
    meta = _compute_token_context_meta(tokens)
    is_staff = bool(pengirim and str(pengirim).strip() in AKUN_STAF)
    return [_single_token_features(tokens, meta, i, is_staff) for i in range(len(tokens))]


class BaselineCRFOrderParser:
    """Model 1: Two-Stage TF-IDF+LinearSVC (Order Detection) + BIO-CRF (Entity Extraction)."""

    def __init__(self, order_threshold: float = 0.5, random_state: int = 42) -> None:
        self.order_threshold = order_threshold
        self.random_state = random_state

        self.stage1_pipeline = Pipeline([
            (
                "features",
                FeatureUnion([
                    (
                        "word_tfidf",
                        Pipeline([
                            ("extract", MessageRoleTextExtractor()),
                            (
                                "tfidf",
                                TfidfVectorizer(
                                    ngram_range=(1, 2),
                                    min_df=2,
                                    max_features=4000,
                                    sublinear_tf=True,
                                ),
                            ),
                        ]),
                    ),
                    (
                        "char_tfidf",
                        Pipeline([
                            ("extract", MessageRoleTextExtractor()),
                            (
                                "tfidf",
                                TfidfVectorizer(
                                    analyzer="char_wb",
                                    ngram_range=(3, 5),
                                    min_df=2,
                                    max_features=6000,
                                    sublinear_tf=True,
                                ),
                            ),
                        ]),
                    ),
                    (
                        "struct",
                        Pipeline([
                            ("extract", StructuralFeatureExtractor()),
                            ("scale", StandardScaler()),
                        ]),
                    ),
                ]),
            ),
            (
                "clf",
                CalibratedClassifierCV(
                    LinearSVC(C=0.5, class_weight="balanced", random_state=self.random_state, max_iter=5000),
                    cv=3,
                    method="sigmoid",
                ),
            ),
        ])

        self.crf = sklearn_crfsuite.CRF(
            algorithm="lbfgs",
            c1=0.1,
            c2=0.1,
            max_iterations=150,
            all_possible_transitions=True,
        )

    def fit(self, df_train: pd.DataFrame) -> dict[str, Any]:
        """Melatih Stage 1 (Order vs Non-Order) dan Stage 2 (BIO-CRF) pada df_train."""
        t0 = time.perf_counter()
        X_s1 = list(zip(df_train["Pesan_Gabungan"].astype(str), df_train["Pengirim_Bersih"].astype(str)))
        y_s1 = (df_train["Target_Menu"].astype(str).str.strip() != "-").astype(int).to_numpy()
        self.stage1_pipeline.fit(X_s1, y_s1)

        # Stage 2 hanya dilatih pada baris pesanan valid
        df_valid = df_train[df_train["Target_Menu"].astype(str).str.strip() != "-"]
        X_crf: list[list[dict[str, Any]]] = []
        y_crf: list[list[str]] = []
        for _, row in df_valid.iterrows():
            tokens, tags, _ = align_row_to_bio(row)
            if tokens:
                X_crf.append(sent_to_crf_features(tokens, row.get("Pengirim_Bersih")))
                y_crf.append(tags)

        self.crf.fit(X_crf, y_crf)
        elapsed = time.perf_counter() - t0
        return {"train_seconds": round(elapsed, 3), "s1_samples": len(X_s1), "s2_samples": len(X_crf)}

    def predict_one(
        self,
        pesan: str,
        pengirim: Optional[str] = None,
        daily_active_menu: Optional[list[str]] = None,
        context_messages: Optional[list[dict[str, Any]]] = None,
    ) -> OrderParseResponse:
        """Memprediksi satu pesan WhatsApp menjadi kontrak OrderParseResponse."""
        prob = float(self.stage1_pipeline.predict_proba([(pesan, pengirim)])[0, 1])
        is_order_pred = prob >= self.order_threshold

        tokens = tokenize_message(pesan)
        if not is_order_pred or not tokens:
            tags = ["O"] * len(tokens)
        else:
            feats = sent_to_crf_features(tokens, pengirim)
            tags = self.crf.predict_single(feats)
            # Pastikan token <NL> selalu bertag 'O'
            tags = ["O" if tok == "<NL>" else tag for tok, tag in zip(tokens, tags)]

        return decode_predictions_to_order(
            pesan=pesan,
            pengirim=pengirim,
            is_order_pred=is_order_pred,
            is_order_prob=prob,
            tokens=tokens,
            tags=tags,
            daily_active_menu=daily_active_menu,
            context_messages=context_messages,
        )

    def predict_df(self, df: pd.DataFrame) -> tuple[list[OrderParseResponse], list[float]]:
        """Memprediksi seluruh baris DataFrame dan mengembalikan daftar latensi (ms) per pesan."""
        preds: list[OrderParseResponse] = []
        latencies_ms: list[float] = []
        for _, row in df.iterrows():
            t0 = time.perf_counter()
            res = self.predict_one(
                pesan=str(row["Pesan_Gabungan"]),
                pengirim=str(row["Pengirim_Bersih"]),
            )
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)
            preds.append(res)
        return preds, latencies_ms

    def save(self, dir_path: str | Path) -> None:
        out = Path(dir_path)
        out.mkdir(parents=True, exist_ok=True)
        joblib.dump(self.stage1_pipeline, out / "stage1_pipeline.joblib")
        joblib.dump(self.crf, out / "stage2_crf.joblib")
        with open(out / "config_meta.json", "w", encoding="utf-8") as f:
            json.dump(
                {
                    "model_type": "baseline_crf",
                    "order_threshold": self.order_threshold,
                    "random_state": self.random_state,
                },
                f,
                indent=2,
            )

    @classmethod
    def load(cls, dir_path: str | Path) -> "BaselineCRFOrderParser":
        p = Path(dir_path)
        with open(p / "config_meta.json", "r", encoding="utf-8") as f:
            meta = json.load(f)
        inst = cls(
            order_threshold=float(meta.get("order_threshold", 0.5)),
            random_state=int(meta.get("random_state", 42)),
        )
        inst.stage1_pipeline = joblib.load(p / "stage1_pipeline.joblib")
        inst.crf = joblib.load(p / "stage2_crf.joblib")
        return inst
