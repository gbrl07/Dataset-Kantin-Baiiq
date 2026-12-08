"""Unit & Integration Tests untuk preprocessing, split anti-leakage, 4 edge cases, dan FastAPI."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = ROOT_DIR.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from api.main import app
from src.bio_aligner import audit_alignment
from src.postprocess import decode_predictions_to_order
from src.preprocess import clean_waktu, norm_nama_menu, normalize_for_group, tokenize_message
from src.schema import validate_ground_truth


def test_ground_truth_integrity_and_splits() -> None:
    df_gt = pd.read_csv(REPO_ROOT / "ds" / "Dataset_Ground_Truth_Final.csv", dtype=str)
    validate_ground_truth(df_gt, expected_rows=350)

    dev_path = ROOT_DIR / "data" / "splits" / "dev.csv"
    test_path = ROOT_DIR / "data" / "splits" / "test.csv"
    assert dev_path.exists() and test_path.exists(), "Jalankan scripts/split_data.py terlebih dahulu."

    df_dev = pd.read_csv(dev_path, dtype=str)
    df_test = pd.read_csv(test_path, dtype=str)
    assert len(df_dev) + len(df_test) == 350

    dev_groups = set(df_dev["Pesan_Gabungan"].apply(normalize_for_group))
    test_groups = set(df_test["Pesan_Gabungan"].apply(normalize_for_group))
    assert len(dev_groups.intersection(test_groups)) == 0, "Ada leakage antara dev dan test!"

    # Pasangan duplikat Excel 136 & 254 tidak boleh terpecah
    dev_excel = set(df_dev["excel_row"].astype(int))
    test_excel = set(df_test["excel_row"].astype(int))
    assert ({136, 254}.issubset(dev_excel)) or ({136, 254}.issubset(test_excel))


def test_preprocess_unicode_and_normalization() -> None:
    assert clean_waktu("8:38\u202fAM") == "8:38 AM"
    assert norm_nama_menu("1. aym grg cb ijo") == "Ayam Goreng Cabe Ijo"
    assert norm_nama_menu("ote2") == "Bakwan Udang"
    assert norm_nama_menu("bala²") == "Bakwan Udang"
    assert norm_nama_menu("prekedel") == "Perkedel"
    # Regresi: serundeng tidak boleh terduplikasi menjadi "Ayam Goreng Ayam Goreng Serundeng"
    for varian in ("ayam goreng serundeng", "Ayam grg serundeng", "ayam serundeng", "serundeng",
                   "Ayam Goreng Serundeng"):
        assert norm_nama_menu(varian) == "Ayam Goreng Serundeng", varian
    assert norm_nama_menu("ayam bakar serundeng") == "Ayam Bakar Serundeng"
    assert norm_nama_menu("tempe serundeng") == "Tempe Serundeng"
    assert norm_nama_menu("3. Nasi+tumis kacang pnjng+salem balado") == "Nasi + Tumis Kacang Panjang + Salem Balado"

    toks = tokenize_message("Pesan:\nAyam serundeng 2bks\nMBR F9/33\n20k")
    assert "<NL>" in toks
    assert "2" in toks and "bks" in toks
    assert "F9/33" in toks
    assert "20k" in toks


def test_bio_alignment_coverage_above_threshold() -> None:
    df_dev = pd.read_csv(ROOT_DIR / "data" / "splits" / "dev.csv", dtype=str)
    audit = audit_alignment(df_dev)
    assert audit["item_coverage"] >= 0.92, f"Coverage terlalu rendah: {audit}"


def test_edge_case_1_logistics_and_header_separation() -> None:
    msg = "*Melina - MBR F9/33*\nAyam penyet cabe ijo (paha - 2)\nKembung balado (2)"
    tokens = tokenize_message(msg)
    # Simulasi tag BIO ideal
    tags = ["O"] * len(tokens)
    for i, t in enumerate(tokens):
        tl = t.lower()
        if tl == "melina":
            tags[i] = "B-BUYER"
        elif tl in {"mbr", "f9/33"}:
            tags[i] = "B-LOGISTIC" if tl == "mbr" else "I-LOGISTIC"
        elif tl in {"ayam", "kembung"}:
            tags[i] = "B-MENU"
        elif tl in {"penyet", "cabe", "ijo", "balado"}:
            tags[i] = "I-MENU"
        elif tl == "paha":
            tags[i] = "B-NOTE"
        elif tl == "2":
            tags[i] = "B-QTY"

    res = decode_predictions_to_order(msg, "Pelanggan_50", True, 0.99, tokens, tags)
    assert res.is_order is True
    assert res.nama_pemesan == "Melina"
    assert len(res.items) == 2
    assert res.items[0].nama_menu == "Ayam Penyet Cabe Ijo"
    assert res.items[0].jumlah_porsi == 2
    assert res.items[0].catatan_item == "paha"
    assert res.catatan_transaksi is not None and "mbr f9/33" in res.catatan_transaksi.lower()
    assert res.metode_antar_terdeteksi == "Antar MBR"


def test_edge_case_2_rupiah_and_conditional_trigger_review() -> None:
    msg1 = "pesen soto Bandung 20k"
    toks1 = tokenize_message(msg1)
    tags1 = ["O", "B-MENU", "I-MENU", "B-NOTE"]
    res1 = decode_predictions_to_order(msg1, "Pelanggan_3", True, 0.95, toks1, tags1)
    assert res1.items[0].jumlah_porsi == 1
    assert res1.items[0].catatan_item == "20k"
    assert res1.needs_review is True
    assert "nominal_rupiah" in (res1.alasan_review or "")

    msg2 = "Nasi kebulinya msh ada kah Bu Kl ada, mau 3 ya yg ayam"
    toks2 = tokenize_message(msg2)
    tags2 = ["B-MENU", "I-MENU", "O", "O", "O", "O", "O", "O", "O", "O", "B-QTY", "O", "O", "I-MENU"]
    res2 = decode_predictions_to_order(msg2, "Pelanggan_2", True, 0.92, toks2, tags2)
    assert res2.needs_review is True
    assert "pesanan_bersyarat" in (res2.alasan_review or "")


def test_edge_case_3_compound_bundle_plus_stays_single_item() -> None:
    msg = "3. Nasi+tumis pare+telur 2bks"
    toks = tokenize_message(msg)
    # Paket '+' bertag B-MENU / I-MENU berkesinambungan
    tags = ["O", "O", "B-MENU", "I-MENU", "I-MENU", "I-MENU", "I-MENU", "I-MENU", "B-QTY", "O"]
    res = decode_predictions_to_order(msg, "Pelanggan_13", True, 0.99, toks, tags)
    assert len(res.items) == 1
    assert "+" in res.items[0].nama_menu
    assert res.items[0].jumlah_porsi == 2


def test_edge_case_4_cross_bubble_and_staff_without_tag() -> None:
    msg = "Mau ya kalau ada nanti diambil sama pergedel 1"
    toks = tokenize_message(msg)
    tags = ["O"] * len(toks)
    tags[-2] = "B-MENU"
    tags[-1] = "B-QTY"
    res = decode_predictions_to_order(msg, "Pelanggan_5", True, 0.90, toks, tags)
    assert res.needs_review is True
    assert "butuh_konteks_bubble" in (res.alasan_review or "")


def test_fastapi_endpoints_with_exported_model() -> None:
    model_dir = ROOT_DIR / "artifacts" / "order_parser_v1"
    if not model_dir.exists():
        pytest.skip("artifacts/order_parser_v1 belum diekspor.")

    os.environ["ORDER_PARSER_MODEL_DIR"] = str(model_dir)
    with TestClient(app) as client:
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        r_order = client.post(
            "/api/v1/parse-order",
            json={
                "pengirim": "Pelanggan_11",
                "pesan": "Bu mau\nSemur telor 2 porsi\nPerkedel kentang 3\nDi titip pak satpam ya",
            },
        )
        assert r_order.status_code == 200
        data = r_order.json()
        assert data["is_order"] is True
        assert len(data["items"]) >= 2

        r_neg = client.post(
            "/api/v1/parse-order",
            json={
                "pengirim": "Pelanggan_90",
                "pesan": "Selamat Hari Raya Idul Fitri 1447 H mohon maaf lahir batin",
            },
        )
        assert r_neg.status_code == 200
        assert r_neg.json()["is_order"] is False

        r_batch = client.post(
            "/api/v1/parse-batch",
            json={
                "requests": [
                    {"pengirim": "Pelanggan_43", "pesan": "Pesan:\nSayur krecek 2 bungkus"},
                    {"pengirim": "Pelanggan_48", "pesan": "Ok nuhun bu"},
                ]
            },
        )
        assert r_batch.status_code == 200
        assert r_batch.json()["total"] == 2
