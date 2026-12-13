"""Model 1 produksi: Stacking CRF (Fatiyya) + post-processing hybrid.

Alur: teks -> parser_crf.tokenisasi -> CRF (tag BIO) -> Tahap 1 (TF-IDF + fitur dari keluaran CRF,
LogisticRegression) -> gerbang proba >= ambang -> src.postprocess_hybrid.decode_hybrid.

Bobot: model1_crf.joblib (~300 KB) hasil ae/fatiyya/6_model_crf.ipynb bagian 8c, dilatih di dev 279 baris
split resmi. Hanya butuh scikit-learn + sklearn-crfsuite (tanpa torch/transformers).
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from src.models import parser_crf as pc
from src.postprocess_hybrid import decode_hybrid
from src.schema import OrderParseResponse

# joblib menyimpan referensi fungsi `parser_crf.bersih` (preprocessor TF-IDF) -> nama modul harus ada.
sys.modules.setdefault("parser_crf", pc)

NAMA_BOBOT = "model1_crf.joblib"


def pecah_menu_menyatu(pesan: str, daily_active_menu: Optional[list[str]]) -> str:
    """Sisipkan spasi pada nama menu harian yang ditulis menyatu, sebelum teks masuk model.

    Model tidak melihat daftar menu harian, sehingga kata gabungan yang tidak ada di data latih
    ("sopkimlo") tidak dikenali sebagai MENU. Kata yang sama persis dengan nama menu harian
    berkata >= 2 tanpa spasi ("Sop Kimlo" -> "sopkimlo") dipecah mengikuti batas kata menu itu,
    dengan huruf besar/kecil teks asli dipertahankan ("SopKimlo" -> "Sop Kimlo"). Hanya kata utuh
    yang dipecah (tidak di tengah kata lain); angka yang menempel di belakang tetap ("sopkimlo2").
    """
    if not pesan or not daily_active_menu:
        return pesan
    peta: dict[str, list[int]] = {}
    for menu in daily_active_menu:
        kata = re.findall(r"[a-z]+", str(menu).lower())
        if len(kata) >= 2:
            peta.setdefault("".join(kata), [len(k) for k in kata])
    if not peta:
        return pesan
    pola = re.compile(
        r"(?<![a-z])(" + "|".join(re.escape(k) for k in sorted(peta, key=len, reverse=True)) + r")(?![a-z])",
        flags=re.IGNORECASE,
    )

    def _sisip(m: re.Match) -> str:
        asli, potong, i = m.group(1), [], 0
        for n in peta[asli.lower()]:
            potong.append(asli[i:i + n])
            i += n
        return " ".join(potong)

    return pola.sub(_sisip, pesan)


class StackedCRFOrderParser:
    """Antarmuka sama dengan BaselineCRFOrderParser / IndoBERTOrderParser (predict_one, predict_df, load)."""

    model_type = "stacked_crf"

    def __init__(self, parser: pc.ParserCRF) -> None:
        self.parser = parser

    @classmethod
    def load(cls, dir_path: str | Path) -> "StackedCRFOrderParser":
        return cls(pc.ParserCRF.muat(Path(dir_path) / NAMA_BOBOT))

    def save(self, dir_path: str | Path, extra_meta: Optional[dict[str, Any]] = None) -> None:
        out = Path(dir_path)
        out.mkdir(parents=True, exist_ok=True)
        self.parser.simpan(out / NAMA_BOBOT)
        meta = {"model_type": self.model_type, "order_threshold": self.parser.ambang,
                "info": self.parser.info, **(extra_meta or {})}
        with open(out / "config_meta.json", "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)

    def predict_detail(self, pesan: str, pengirim: Optional[str] = None) -> tuple[dict[str, Any], list[str], float]:
        """(r, tags, proba Tahap 1) — r = {'teks', 'tok'} dari tokenizer parser_crf."""
        teks = str(pesan or "")
        r = {"teks": teks, "tok": pc.tokenisasi(teks)}
        if not r["tok"]:
            return r, [], 0.0
        _, proba, tags = self.parser.parse_detail(teks, pengirim)
        return r, tags, proba

    def predict_one(
        self,
        pesan: str,
        pengirim: Optional[str] = None,
        daily_active_menu: Optional[list[str]] = None,
        context_messages: Optional[list[dict[str, Any]]] = None,
    ) -> OrderParseResponse:
        pesan = pecah_menu_menyatu(pesan, daily_active_menu)
        r, tags, proba = self.predict_detail(pesan, pengirim)
        return decode_hybrid(
            pesan=r["teks"],
            pengirim=pengirim,
            is_order_pred=bool(tags) and proba >= self.parser.ambang,
            is_order_prob=proba,
            tags=tags,
            r=r,
            daily_active_menu=daily_active_menu,
            context_messages=context_messages,
        )

    def predict_df(self, df: pd.DataFrame) -> tuple[list[OrderParseResponse], list[float]]:
        preds, lat = [], []
        for _, row in df.iterrows():
            t0 = time.perf_counter()
            preds.append(self.predict_one(str(row["Pesan_Gabungan"]), str(row["Pengirim_Bersih"])))
            lat.append((time.perf_counter() - t0) * 1000.0)
        return preds, lat
