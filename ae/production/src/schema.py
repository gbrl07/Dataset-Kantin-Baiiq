"""Skema kontrak JSON produksi (Pydantic v2) dan utilitas validasi Ground Truth."""

from __future__ import annotations

import re
from typing import Any, Literal, Optional, Union

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, field_validator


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


class OrderSummaryStats(BaseModel):
    """Statistik agregat pesanan harian dari dashboard backend."""

    total_confirmed: int = Field(..., ge=0, description="Jumlah transaksi pesanan terkonfirmasi.")
    total_needs_review: int = Field(..., ge=0, description="Jumlah pesanan yang masih menunggu review admin.")
    total_porsi_terpesan: int = Field(..., ge=0, description="Total seluruh porsi terpesan yang terkonfirmasi.")


class MenuRekapItem(BaseModel):
    """Rekap kuota dan porsi dipesan untuk satu menu harian."""

    daily_menu_id: Optional[str] = Field(default=None, description="ID unik menu harian dari database (opsional).")
    nama_menu: str = Field(..., min_length=1, description="Nama menu aktif hari tersebut.")
    kuota_awal: Optional[int] = Field(default=None, ge=0, description="Kuota awal harian (opsional).")
    sisa_kuota: int = Field(..., ge=0, description="Sisa kuota yang masih tersedia.")
    total_porsi_dipesan: int = Field(..., ge=0, description="Total porsi terkonfirmasi untuk menu ini.")


class CatatanKhususItem(BaseModel):
    """Catatan khusus pelanggan atau logistik pengantaran dari pesanan terkonfirmasi."""

    nama_pemesan: Optional[str] = Field(default=None, description="Nama panggilan pemesan aktual.")
    nama_menu: Optional[str] = Field(default=None, description="Nama menu terkait catatan (opsional).")
    jumlah_porsi: Optional[int] = Field(default=None, ge=1, description="Jumlah porsi item terkait (opsional).")
    catatan_item: Optional[str] = Field(default=None, description="Catatan khusus masakan/kemasan per item.")
    catatan_transaksi: Optional[str] = Field(default=None, description="Catatan tingkat transaksi/alamat/pembayaran.")
    metode_antar: Optional[str] = Field(default=None, description="Metode pengantaran (mis. Antar MBR, Titip Satpam).")


class ForecastBesok(BaseModel):
    """Prediksi permintaan untuk hari berikutnya (opsional, dari modul forecasting DS)."""

    model_config = ConfigDict(extra="allow")

    tanggal: Optional[str] = Field(default=None, description="Tanggal target prediksi (YYYY-MM-DD).")
    estimasi_pesanan: Optional[int] = Field(default=None, ge=0, description="Perkiraan jumlah pesanan besok.")
    estimasi_porsi: Optional[int] = Field(default=None, ge=0, description="Perkiraan total porsi besok.")
    catatan: Optional[str] = Field(default=None, description="Catatan tambahan terkait prediksi permintaan.")


class GenerateSummaryRequest(BaseModel):
    """Payload permintaan ringkasan harian dapur & pemilik dari backend Express."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "tanggal": "2026-12-13",
                "ringkasan_pesanan": {
                    "total_confirmed": 12,
                    "total_needs_review": 2,
                    "total_porsi_terpesan": 34,
                },
                "rekap_dapur_per_menu": [
                    {
                        "daily_menu_id": "b1a2c3d4-1111-2222-3333-444455556666",
                        "nama_menu": "Ayam Penyet Cabe Ijo",
                        "kuota_awal": 20,
                        "sisa_kuota": 2,
                        "total_porsi_dipesan": 18,
                    },
                    {
                        "daily_menu_id": "c2d3e4f5-1111-2222-3333-444455556666",
                        "nama_menu": "Sop Kimlo",
                        "kuota_awal": 16,
                        "sisa_kuota": 0,
                        "total_porsi_dipesan": 16,
                    },
                ],
                "catatan_khusus": [
                    {
                        "nama_pemesan": "Melina",
                        "nama_menu": "Ayam Penyet Cabe Ijo",
                        "jumlah_porsi": 2,
                        "catatan_item": "paha, sambal dipisah",
                        "catatan_transaksi": "alamat mbr f9/33",
                        "metode_antar": "Antar MBR",
                    }
                ],
                "forecast_besok": {
                    "tanggal": "2026-12-14",
                    "estimasi_pesanan": 15,
                    "estimasi_porsi": 40,
                    "catatan": "Hari Senin cenderung padat di jam 08.00-09.59 WIB.",
                },
            }
        }
    )

    tanggal: str = Field(..., min_length=1, description="Tanggal rekap operasional (YYYY-MM-DD).")
    ringkasan_pesanan: OrderSummaryStats = Field(..., description="Statistik pesanan harian dari dashboard backend.")
    rekap_dapur_per_menu: list[MenuRekapItem] = Field(
        default_factory=list,
        description="Daftar rekap porsi dan sisa kuota per menu harian.",
    )
    catatan_khusus: list[CatatanKhususItem] = Field(
        default_factory=list,
        description="Daftar catatan khusus masak, pengemasan, dan logistik pengantaran.",
    )
    forecast_besok: Optional[Union[ForecastBesok, str, dict[str, Any]]] = Field(
        default=None,
        description="Prediksi permintaan besok dari tim DS (opsional).",
    )


class GenerateSummaryResponse(BaseModel):
    """Respons ringkasan harian dapur & pemilik beserta metadata sumber/fallback."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "tanggal": "2026-12-13",
                "ringkasan_dapur": "Total 34 porsi dari 12 pesanan terkonfirmasi pada 2026-12-13: Ayam Penyet Cabe Ijo 18 porsi dan Sop Kimlo 16 porsi. Perhatian dapur untuk Melina: Ayam Penyet Cabe Ijo 2 porsi (paha, sambal dipisah, Antar MBR).",
                "ringkasan_pemilik": "Per 2026-12-13 tercatat 12 pesanan terkonfirmasi (34 porsi) dan 2 pesanan masih perlu review admin. Menu Sop Kimlo sudah habis (sisa 0) dan Ayam Penyet Cabe Ijo menipis (sisa 2). Perkiraan besok 2026-12-14: sekitar 15 pesanan (40 porsi).",
                "poin_penting": [
                    "Total 34 porsi terpesan dari 12 pesanan terkonfirmasi.",
                    "Menu habis: Sop Kimlo (sisa 0); menipis: Ayam Penyet Cabe Ijo (sisa 2).",
                    "Ada 2 pesanan needs_review yang menunggu konfirmasi admin.",
                    "Catatan khusus Melina: Ayam Penyet Cabe Ijo 2 porsi (paha, sambal dipisah).",
                ],
                "source": "gemini",
                "model_used": "gemini-3.5-flash-lite",
                "fallback_reason": None,
            }
        }
    )

    tanggal: str = Field(..., description="Tanggal rekap operasional.")
    ringkasan_dapur: str = Field(..., description="Ringkasan operasional singkat untuk staf dapur.")
    ringkasan_pemilik: str = Field(..., description="Ringkasan bisnis dan stok untuk pemilik kantin.")
    poin_penting: list[str] = Field(..., description="Daftar poin penting siap baca/kirim WhatsApp.")
    source: Literal["gemini", "fallback"] = Field(..., description="Sumber pembangkitan ringkasan.")
    model_used: str = Field(..., description="Nama model Gemini atau 'template-deterministik'.")
    fallback_reason: Optional[str] = Field(
        default=None,
        description="Kode alasan fallback jika source='fallback' (None jika sukses dari Gemini).",
    )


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
