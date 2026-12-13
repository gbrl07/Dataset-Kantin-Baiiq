"""Test Model 1 produksi (stacked_crf) + post-processing hybrid."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = ROOT_DIR.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.models import parser_crf as pc  # noqa: E402
from src.models.stacked_crf import StackedCRFOrderParser, pecah_menu_menyatu  # noqa: E402
from src.postprocess import _snap_to_daily_menu  # noqa: E402
from src.postprocess_hybrid import decode_hybrid  # noqa: E402

ARTEFAK = ROOT_DIR / "artifacts" / "stacked_crf_v1"
FAT = REPO_ROOT / "ae" / "fatiyya"


@pytest.fixture(scope="module")
def model() -> StackedCRFOrderParser:
    if not ARTEFAK.exists():
        pytest.skip("artifacts/stacked_crf_v1 belum diekspor (python scripts/export_stacked_crf.py).")
    return StackedCRFOrderParser.load(ARTEFAK)


def _tag(teks: str, label_per_kata: dict[str, str]) -> list[str]:
    return [label_per_kata.get(t[0].lower(), "O") for t in pc.tokenisasi(teks)]


def test_parser_crf_identik_dengan_versi_fatiyya() -> None:
    sumber = FAT / "parser_crf.py"
    if not sumber.exists():
        pytest.skip("ae/fatiyya/parser_crf.py tidak tersedia.")
    salinan = ROOT_DIR / "src" / "models" / "parser_crf.py"
    assert salinan.read_bytes() == sumber.read_bytes(), (
        "src/models/parser_crf.py berbeda dari ae/fatiyya/parser_crf.py — salin ulang lalu ekspor ulang model."
    )


def test_hybrid_header_nama_alamat_dan_subporsi() -> None:
    teks = "*Melina - MBR F9/33*\nAyam bakar Padang dada 1 paha 1\nKembung balado (2)"
    tags = _tag(teks, {"melina": "B-NAME", "ayam": "B-MENU", "bakar": "I-MENU", "padang": "I-MENU",
                       "dada": "B-NOTE", "paha": "B-NOTE", "kembung": "B-MENU", "balado": "I-MENU"})
    toks = pc.tokenisasi(teks)
    for i, t in enumerate(toks):  # angka setelah potongan = sub-porsi (QTY), "(2)" = porsi
        if t[0].isdigit() and toks[i - 1][0].lower() in {"dada", "paha", "("}:
            tags[i] = "B-QTY"
    res = decode_hybrid(teks, "Pelanggan_50", True, 0.99, tags)
    assert res.is_order and res.nama_pemesan == "Melina"
    assert [(i.nama_menu, i.jumlah_porsi) for i in res.items] == [("Ayam Bakar Padang", 2), ("Kembung Balado", 2)]
    assert res.metode_antar_terdeteksi == "Antar MBR"
    assert "mbr f9/33" in (res.catatan_transaksi or "")


def test_hybrid_gerbang_tolak_dan_item_kosong() -> None:
    teks = "Ok nuhun bu"
    tags = ["O"] * len(pc.tokenisasi(teks))
    assert decode_hybrid(teks, "Pelanggan_1", False, 0.1, tags).is_order is False
    kosong = decode_hybrid(teks, "Pelanggan_1", True, 0.7, tags)
    assert kosong.is_order is False and kosong.needs_review is True
    assert kosong.alasan_review == "item_kosong_perlu_cek"


def test_hybrid_panjang_tag_harus_sama() -> None:
    with pytest.raises(ValueError):
        decode_hybrid("Sop iga 1", "Pelanggan_1", True, 0.9, ["B-MENU"])


def test_model_kasus_khusus(model: StackedCRFOrderParser) -> None:
    r = model.predict_one("pesen soto Bandung 20k", "Pelanggan_3")
    assert r.is_order and r.items[0].jumlah_porsi == 1
    assert "nominal_rupiah" in (r.alasan_review or "")

    r = model.predict_one("Bu, pesan :\n1. Sayur asem 1\n2. Nasi+tumis kacang pnjng+salem balado 2bks", "Pelanggan_13")
    assert [(i.nama_menu, i.jumlah_porsi) for i in r.items] == [
        ("Sayur Asem", 1), ("Nasi + Tumis Kacang Panjang + Salem Balado", 2)]

    r = model.predict_one("Sayur nangka\nBala2 4\nCumi asin", "Pelanggan_8")
    assert ("Bakwan Udang", 4) in [(i.nama_menu, i.jumlah_porsi) for i in r.items]

    r = model.predict_one("Ayam goreng serundeng 2\nBu Grace👆", "Afri Kantin Baiiq MBR")
    assert r.nama_pemesan == "Bu Grace" and r.items[0].nama_menu == "Ayam Goreng Serundeng"

    r = model.predict_one("Mau ya kalau ada nanti diambil sama pergedel 1", "Pelanggan_5")
    assert r.needs_review and "pesanan_bersyarat" in r.alasan_review

    assert model.predict_one("Selamat Hari Raya Idul Fitri 1447 H mohon maaf lahir batin", "Pelanggan_90").is_order is False

    r = model.predict_one("Sayur nangka 1\nCumi asin 1", "Pelanggan_8", daily_active_menu=["Sayur Nangka Santan", "Cumi Asin"])
    assert r.items[1].nama_menu == "Cumi Asin"


def test_porsi_sama_dengan_ke_json_di_seluruh_dev(model: StackedCRFOrderParser) -> None:
    """Lapisan hybrid tidak boleh mengubah jumlah item, porsi, maupun is_order hasil Model 1 (ke_json)."""
    dev_path = FAT / "data_ner" / "dev.jsonl"
    if not dev_path.exists():
        pytest.skip("ae/fatiyya/data_ner/dev.jsonl tidak tersedia.")
    gt = pd.read_csv(REPO_ROOT / "ds" / "Dataset_Ground_Truth_Final.csv", dtype=str)
    for baris in open(dev_path, encoding="utf-8"):
        r = json.loads(baris)
        pengirim = gt.loc[r["baris_excel"] - 2, "Pengirim_Bersih"]
        lama = model.parser.parse(r["teks"], pengirim)
        baru = model.predict_one(r["teks"], pengirim)
        assert baru.is_order == lama["is_order"], r["baris_excel"]
        assert [i.jumlah_porsi for i in baru.items] == [i["jumlah_porsi"] for i in lama["items"]], r["baris_excel"]


def test_fastapi_dengan_stacked_crf(model: StackedCRFOrderParser) -> None:
    from fastapi.testclient import TestClient

    import api.main as api_main

    os.environ["ORDER_PARSER_MODEL_DIR"] = str(ARTEFAK)
    api_main._STATE.update({"model": None, "meta": {}})
    try:
        with TestClient(api_main.app) as client:
            h = client.get("/health").json()
            assert h["status"] == "ok" and h["model_type"] == "stacked_crf"

            d = client.post("/api/v1/parse-order", json={
                "pengirim": "Pelanggan_11",
                "pesan": "Bu mau\nSemur telor 2 porsi\nPerkedel kentang 3\nDi titip pak satpam ya",
            }).json()
            assert d["is_order"] is True
            assert [(i["nama_menu"], i["jumlah_porsi"]) for i in d["items"]] == [
                ("Semur Telur", 2), ("Perkedel Kentang", 3)]
            assert d["metode_antar_terdeteksi"] == "Titip Satpam"

            b = client.post("/api/v1/parse-batch", json={"requests": [
                {"pengirim": "Pelanggan_43", "pesan": "Pesan:\nSayur krecek 2 bungkus"},
                {"pengirim": "Pelanggan_48", "pesan": "Ok nuhun bu"},
            ]}).json()
            assert b["total"] == 2
            assert b["results"][0]["is_order"] is True and b["results"][1]["is_order"] is False
    finally:
        os.environ.pop("ORDER_PARSER_MODEL_DIR", None)
        api_main._STATE.update({"model": None, "meta": {}})


def test_snap_menu_harian_kembalikan_nama_asli() -> None:
    """Snap harus mengembalikan nama persis di daftar menu harian (backend mencocokkan nama secara persis)."""
    harian = ["Cap Cay", "Sop Kimlo", "Ayam Bakar"]
    assert _snap_to_daily_menu("Capcay", harian) == "Cap Cay"  # kamus DS menormalkan "Cap Cay" -> "Capcay"
    assert _snap_to_daily_menu("Sopkimlo", harian) == "Sop Kimlo"  # beda spasi saja
    assert _snap_to_daily_menu("Ayam Bakar", harian) == "Ayam Bakar"
    assert _snap_to_daily_menu("Rendang", harian) == "Rendang"  # tidak ada di daftar -> apa adanya
    assert _snap_to_daily_menu("Capcay", None) == "Capcay"


def test_pecah_menu_menyatu() -> None:
    harian = ["Sop Kimlo", "Ayam Bakar", "Tempe"]
    assert pecah_menu_menyatu("sopkimlo 1", harian) == "sop kimlo 1"
    assert pecah_menu_menyatu("SopKimlo2", harian) == "Sop Kimlo2"  # huruf asli & angka menempel dipertahankan
    assert pecah_menu_menyatu("supsopkimlo 1", harian) == "supsopkimlo 1"  # bukan kata utuh -> tidak diubah
    assert pecah_menu_menyatu("tempe 1", harian) == "tempe 1"  # menu satu kata tidak disentuh
    assert pecah_menu_menyatu("sopkimlo 1", None) == "sopkimlo 1"


def test_menu_menyatu_dan_beda_spasi_dikenali(model: StackedCRFOrderParser) -> None:
    harian = ["Sop Kimlo", "Cap Cay", "Ayam Bakar"]
    r = model.predict_one("*Mia*\nsopkimlo 1", "Pelanggan_99", daily_active_menu=harian)
    assert r.is_order and [(i.nama_menu, i.jumlah_porsi) for i in r.items] == [("Sop Kimlo", 1)]
    r = model.predict_one("*Mia*\nCap cay (2)", "Pelanggan_99", daily_active_menu=harian)
    assert [(i.nama_menu, i.jumlah_porsi) for i in r.items] == [("Cap Cay", 2)]
