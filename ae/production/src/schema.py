"""Skema kontrak JSON produksi (Pydantic v2) dan utilitas validasi Ground Truth."""

from __future__ import annotations

import re
from typing import Any, Optional

import pandas as pd
from pydantic import BaseModel, Field, field_validator


EXPECTED_GT_COLUMNS = [
    "Tanggal",
    "Waktu",
    "Pengirim_Bersih",
    "Kategori_Pesan",
    "Pesan_Gabungan",
    "Target_Nama_Pemesan",
    "Target_Menu",
    "Target_Jumlah_Porsi",
    "Target_Catatan_Khusus",
    "Tingkat_Kesulitan_Teks",
]

# Pola frasa logistik & pembayaran tingkat transaksi yang pada CSV GT tersimpan di Target_Catatan_Khusus
_GT_LOGISTIC_CLAUSE_RE = re.compile(
    r"(?:dititip|titip|diambil|ambil|diantar|antar|dikirim|kirim|gantung|digantung|"
    r"alamat|uangnya|transfer|ditransfer|\btrf\b|\btf\b|\bgrab\b|\bmbr\b|\bsevila\b|"
    r"\btakeshi\b|\bbensi\b|\bsiiha\b|\baula\b|\bblok\b|\bbbia\b|\bkantor\b)",
    flags=re.IGNORECASE,
)


class OrderItem(BaseModel):
    """Satu item menu terstruktur hasil ekstraksi AI."""

    nama_menu: str = Field(..., min_length=1, description="Nama menu ternormalisasi.")
    jumlah_porsi: int = Field(..., ge=1, description="Kuantitas porsi bilangan bulat >= 1.")
    catatan_item: Optional[str] = Field(
        default=None,
        description="Catatan spesifik item (potongan, tingkat pedas, kuah, nominal rupiah, atau kondisi).",
    )


class ContextMessage(BaseModel):
    """Pesan sebelumnya dalam jendela konteks percakapan (opsional)."""

    pengirim: Optional[str] = None
    pesan: str


class OrderParseRequest(BaseModel):
    """Payload permintaan parsing satu pesan WhatsApp dari backend Express."""

    pesan: str = Field(..., min_length=1, description="Teks pesan WhatsApp mentah atau gabungan.")
    pengirim: Optional[str] = Field(
        default=None,
        description="Identitas pengirim (misal Pelanggan_43 atau akun staf).",
    )
    tanggal: Optional[str] = Field(default=None, description="Tanggal pesan (opsional, mis. M/D/YY).")
    waktu: Optional[str] = Field(default=None, description="Waktu pesan (opsional, mis. 8:38 AM).")
    daily_active_menu: Optional[list[str]] = Field(
        default=None,
        description="Daftar menu aktif harian hasil broadcast Katalog_Menu_Harian (opsional).",
    )
    context_messages: Optional[list[ContextMessage]] = Field(
        default=None,
        description="2-3 pesan sebelumnya untuk resolusi konteks lintas bubble (opsional).",
    )


class OrderParseResponse(BaseModel):
    """Kontrak JSON standar keluaran AI Order Parser (README Bagian 5.1)."""

    is_order: bool
    nama_pemesan: Optional[str] = None
    items: list[OrderItem] = Field(default_factory=list)
    catatan_transaksi: Optional[str] = None
    metode_antar_terdeteksi: Optional[str] = None
    needs_review: bool = False
    alasan_review: Optional[str] = None

    @field_validator("items")
    @classmethod
    def ensure_items_empty_when_not_order(cls, v: list[OrderItem], info: Any) -> list[OrderItem]:
        if info.data.get("is_order") is False and v:
            return []
        return v


class BatchOrderParseRequest(BaseModel):
    """Payload batch untuk memproses banyak pesan sekaligus."""

    requests: list[OrderParseRequest] = Field(..., min_length=1, max_length=200)


class BatchOrderParseResponse(BaseModel):
    """Respons batch hasil parsing."""

    results: list[OrderParseResponse]
    total: int


def validate_ground_truth(df: pd.DataFrame, expected_rows: Optional[int] = 350) -> None:
    """Memvalidasi skema, jumlah baris, kelengkapan nilai, kesejajaran '|', dan tipe porsi."""
    missing_cols = [c for c in EXPECTED_GT_COLUMNS if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Kolom wajib tidak ditemukan: {missing_cols}")

    if expected_rows is not None and df.shape[0] != expected_rows:
        raise ValueError(
            f"Jumlah baris seharusnya {expected_rows}, ditemukan {df.shape[0]}"
        )

    nan_count = int(df[EXPECTED_GT_COLUMNS].isna().sum().sum())
    if nan_count != 0:
        raise ValueError(f"Ditemukan {nan_count} sel NaN pada dataset ground truth!")

    for idx, row in df.iterrows():
        excel_row = int(idx) + 2
        menu_str = str(row["Target_Menu"]).strip()
        porsi_str = str(row["Target_Jumlah_Porsi"]).strip()
        catatan_str = str(row["Target_Catatan_Khusus"]).strip()

        menus = [m.strip() for m in menu_str.split("|")]
        qtys = [q.strip() for q in porsi_str.split("|")]
        notes = [n.strip() for n in catatan_str.split("|")]

        if not (len(menus) == len(qtys) == len(notes)):
            raise ValueError(
                f"Baris Excel {excel_row} tidak sejajar: "
                f"menu={len(menus)}, porsi={len(qtys)}, catatan={len(notes)}"
            )

        if menu_str != "-":
            for q in qtys:
                if not q.isdigit() or int(q) <= 0:
                    raise ValueError(
                        f"Baris Excel {excel_row} memiliki porsi tidak valid: '{q}'"
                    )


def split_gt_note_slot(note: str) -> tuple[Optional[str], Optional[str]]:
    """
    Memisahkan satu slot `Target_Catatan_Khusus` CSV menjadi
    (catatan_item, catatan_transaksi) untuk evaluasi adil terhadap kontrak JSON produksi.
    """
    raw = str(note).strip()
    if raw == "-" or not raw:
        return None, None

    parts = [p.strip() for p in raw.split(",") if p.strip()]
    item_parts: list[str] = []
    tx_parts: list[str] = []

    for part in parts:
        # Kasus khusus: "diantar jam 1an, mau yang hangat" -> "mau yang hangat" adalah item note
        if _GT_LOGISTIC_CLAUSE_RE.search(part):
            tx_parts.append(part)
        else:
            item_parts.append(part)

    item_note = ", ".join(item_parts) if item_parts else None
    tx_note = ", ".join(tx_parts) if tx_parts else None
    return item_note, tx_note


def parse_gt_row(row: pd.Series) -> dict[str, Any]:
    """Mengonversi satu baris Dataset_Ground_Truth_Final menjadi dictionary standar + info evaluasi."""
    menu_str = str(row["Target_Menu"]).strip()
    nama_raw = str(row["Target_Nama_Pemesan"]).strip()

    if menu_str == "-":
        return {
            "is_order": False,
            "nama_pemesan": None if nama_raw == "-" else nama_raw,
            "items": [],
            "catatan_transaksi": None,
            "tingkat_kesulitan": str(row["Tingkat_Kesulitan_Teks"]).strip(),
        }

    menus = [m.strip() for m in menu_str.split("|")]
    qtys = [int(q.strip()) for q in str(row["Target_Jumlah_Porsi"]).split("|")]
    notes = [n.strip() for n in str(row["Target_Catatan_Khusus"]).split("|")]

    if not (len(menus) == len(qtys) == len(notes)):
        raise ValueError("Jumlah elemen pemisah '|' tidak sejajar pada baris input.")

    items: list[dict[str, Any]] = []
    tx_notes: list[str] = []

    # Cek apakah multi-tujuan per item (seperti Excel 176: antar ke rumah + grab ke rs)
    separated_notes = [split_gt_note_slot(n) for n in notes]
    distinct_tx = {t for _, t in separated_notes if t}
    is_multi_dest = len(distinct_tx) > 1 and any("rumah" in t.lower() or "grab" in t.lower() for t in distinct_tx)

    for menu, qty, raw_note, (item_note, tx_note) in zip(menus, qtys, notes, separated_notes):
        if is_multi_dest:
            # Pada multi-tujuan, pertahankan catatan per item apa adanya
            clean_item_note = None if raw_note == "-" else raw_note
        else:
            clean_item_note = item_note
            if tx_note and tx_note not in tx_notes:
                tx_notes.append(tx_note)

        items.append(
            {
                "nama_menu": menu,
                "jumlah_porsi": qty,
                "catatan_item": clean_item_note,
            }
        )

    catatan_tx = "Multi-tujuan per item" if is_multi_dest else (", ".join(tx_notes) if tx_notes else None)

    return {
        "is_order": True,
        "nama_pemesan": nama_raw,
        "items": items,
        "catatan_transaksi": catatan_tx,
        "tingkat_kesulitan": str(row["Tingkat_Kesulitan_Teks"]).strip(),
    }
