"""Layanan Generatif AI untuk Rekap Harian Dapur & Pemilik dengan fallback deterministik."""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Optional

from src.schema import (
    CatatanKhususItem,
    ForecastBesok,
    GenerateSummaryRequest,
    GenerateSummaryResponse,
    MenuRekapItem,
)

logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GEMINI_TIMEOUT_SECONDS = 10.0
FALLBACK_MODEL_NAME = "template-deterministik"
LOW_QUOTA_THRESHOLD = 5
MAX_DETAIL_NOTES = 5

_INT_RE = re.compile(r"\b\d+\b")
_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", flags=re.IGNORECASE)

_FEW_SHOT_EXAMPLE_1_INPUT = {
    "tanggal": "2026-12-10",
    "ringkasan_pesanan": {
        "total_confirmed": 5,
        "total_needs_review": 1,
        "total_porsi_terpesan": 14,
    },
    "rekap_dapur_per_menu": [
        {"nama_menu": "Soto Bandung", "kuota_awal": 10, "sisa_kuota": 0, "total_porsi_dipesan": 10},
        {"nama_menu": "Opor Ayam", "kuota_awal": 8, "sisa_kuota": 4, "total_porsi_dipesan": 4},
    ],
    "catatan_khusus": [
        {
            "nama_pemesan": "Bu Lita",
            "nama_menu": "Opor Ayam",
            "jumlah_porsi": 2,
            "catatan_item": "paha, kuah dipisah",
            "catatan_transaksi": "titip satpam",
            "metode_antar": "Titip Satpam",
        }
    ],
    "forecast_besok": {
        "tanggal": "2026-12-11",
        "estimasi_pesanan": 8,
        "estimasi_porsi": 20,
        "catatan": "Menjelang akhir pekan pesanan pagi biasanya meningkat.",
    },
}

_FEW_SHOT_EXAMPLE_1_OUTPUT = {
    "ringkasan_dapur": (
        "Total 14 porsi dari 5 pesanan terkonfirmasi pada 2026-12-10: Soto Bandung 10 porsi dan "
        "Opor Ayam 4 porsi. Perhatian dapur untuk Bu Lita: Opor Ayam 2 porsi (paha, kuah dipisah; "
        "Titip Satpam - titip satpam)."
    ),
    "ringkasan_pemilik": (
        "Pada 2026-12-10 tercatat 5 pesanan terkonfirmasi (14 porsi) dan 1 pesanan perlu dicek admin. "
        "Soto Bandung sudah habis (sisa 0) dan Opor Ayam tersisa 4 porsi. "
        "Prediksi besok 2026-12-11 sekitar 8 pesanan (20 porsi)."
    ),
    "poin_penting": [
        "Total 14 porsi terpesan dari 5 pesanan terkonfirmasi.",
        "Menu habis: Soto Bandung (sisa 0); kuota menipis: Opor Ayam (sisa 4).",
        "Ada 1 pesanan needs_review menunggu konfirmasi admin.",
        "Catatan Bu Lita: Opor Ayam 2 porsi (paha, kuah dipisah, Titip Satpam).",
        "Forecast 2026-12-11: estimasi 8 pesanan dan 20 porsi.",
    ],
}

_FEW_SHOT_EXAMPLE_2_INPUT = {
    "tanggal": "2026-12-12",
    "ringkasan_pesanan": {
        "total_confirmed": 0,
        "total_needs_review": 2,
        "total_porsi_terpesan": 0,
    },
    "rekap_dapur_per_menu": [],
    "catatan_khusus": [],
    "forecast_besok": None,
}

_FEW_SHOT_EXAMPLE_2_OUTPUT = {
    "ringkasan_dapur": (
        "Belum ada pesanan terkonfirmasi pada 2026-12-12 (0 porsi). "
        "Terdapat 2 pesanan di antrean review admin yang belum masuk hitungan dapur."
    ),
    "ringkasan_pemilik": (
        "Per 2026-12-12 belum ada transaksi terkonfirmasi (0 pesanan, 0 porsi), "
        "namun ada 2 pesanan berstatus needs_review yang perlu ditinjau admin."
    ),
    "poin_penting": [
        "Belum ada pesanan terkonfirmasi (0 porsi) pada 2026-12-12.",
        "Segera cek 2 pesanan di antrean needs_review agar bisa diproses dapur.",
    ],
}


def get_gemini_config() -> tuple[str, str, float]:
    """Membaca konfigurasi Gemini dari environment variable secara aman."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    raw_timeout = os.getenv("GEMINI_TIMEOUT_SECONDS", "").strip()
    timeout_seconds = DEFAULT_GEMINI_TIMEOUT_SECONDS
    if raw_timeout:
        try:
            parsed = float(raw_timeout)
            if parsed > 0:
                timeout_seconds = parsed
        except ValueError:
            timeout_seconds = DEFAULT_GEMINI_TIMEOUT_SECONDS
    return api_key, model, timeout_seconds


def _format_note_entry(note: CatatanKhususItem) -> str:
    """Memformat satu catatan khusus pelanggan menjadi frasa ringkas."""
    who = note.nama_pemesan or "Pelanggan"
    item_part = ""
    if note.nama_menu and note.jumlah_porsi:
        item_part = f"{note.nama_menu} {note.jumlah_porsi} porsi"
    elif note.nama_menu:
        item_part = note.nama_menu
    elif note.jumlah_porsi:
        item_part = f"{note.jumlah_porsi} porsi"

    details = [
        part.strip()
        for part in (note.catatan_item, note.metode_antar, note.catatan_transaksi)
        if part and part.strip()
    ]
    detail_str = ", ".join(details)
    if item_part and detail_str:
        return f"{who}: {item_part} ({detail_str})"
    if item_part:
        return f"{who}: {item_part}"
    if detail_str:
        return f"{who}: {detail_str}"
    return who


def _format_forecast_text(forecast: Any) -> Optional[str]:
    """Merangkum data forecast_besok menjadi satu kalimat ringkas bila tersedia."""
    if forecast is None:
        return None
    if isinstance(forecast, str):
        text = forecast.strip()
        return text or None

    data = forecast.model_dump(exclude_none=True) if isinstance(forecast, ForecastBesok) else dict(forecast)
    if not data:
        return None

    tgl = data.get("tanggal")
    est_pesanan = data.get("estimasi_pesanan")
    est_porsi = data.get("estimasi_porsi")
    catatan = data.get("catatan")

    parts: list[str] = []
    if est_pesanan is not None:
        parts.append(f"{est_pesanan} pesanan")
    if est_porsi is not None:
        parts.append(f"{est_porsi} porsi")

    prefix = f"Prediksi besok ({tgl})" if tgl else "Prediksi besok"
    if parts:
        summary = f"{prefix}: sekitar {' / '.join(parts)}"
    else:
        summary = prefix

    if catatan:
        summary = f"{summary} ({str(catatan).strip()})"
    return summary + "."


def _build_menu_status_parts(menus: list[MenuRekapItem]) -> tuple[list[str], list[str], list[str]]:
    """Mengelompokkan menu terpesan, menu habis, dan menu berkuota menipis."""
    ordered = sorted(
        (m for m in menus if m.total_porsi_dipesan > 0),
        key=lambda m: (-m.total_porsi_dipesan, m.nama_menu),
    )
    ordered_labels = [f"{m.nama_menu} {m.total_porsi_dipesan} porsi" for m in ordered]
    sold_out = [f"{m.nama_menu} (sisa 0)" for m in menus if m.sisa_kuota == 0]
    low_quota = [
        f"{m.nama_menu} (sisa {m.sisa_kuota})"
        for m in menus
        if 0 < m.sisa_kuota <= LOW_QUOTA_THRESHOLD
    ]
    return ordered_labels, sold_out, low_quota


def build_deterministic_summary(req: GenerateSummaryRequest) -> dict[str, Any]:
    """Menyusun ringkasan template deterministik sebagai fallback yang selalu andal."""
    stats = req.ringkasan_pesanan
    menus = req.rekap_dapur_per_menu
    notes = [_format_note_entry(n) for n in req.catatan_khusus]
    notes = [n for n in notes if n]
    forecast_text = _format_forecast_text(req.forecast_besok)

    if stats.total_confirmed == 0 and stats.total_porsi_terpesan == 0:
        review_msg = (
            f" Terdapat {stats.total_needs_review} pesanan di antrean needs_review yang menunggu dicek admin."
            if stats.total_needs_review > 0
            else ""
        )
        menu_msg = (
            f" Terdaftar {len(menus)} menu aktif hari ini."
            if menus
            else ""
        )
        dapur_text = (
            f"Belum ada pesanan terkonfirmasi pada {req.tanggal} (0 porsi)."
            f"{review_msg}"
        ).strip()
        pemilik_text = (
            f"Per {req.tanggal} belum ada pesanan terkonfirmasi (0 pesanan, 0 porsi)."
            f"{menu_msg}{review_msg}"
        ).strip()
        if forecast_text:
            pemilik_text = f"{pemilik_text} {forecast_text}"

        bullets = [f"Belum ada pesanan terkonfirmasi (0 porsi) pada {req.tanggal}."]
        if stats.total_needs_review > 0:
            bullets.append(f"Segera tinjau {stats.total_needs_review} pesanan di antrean needs_review.")
        if menus:
            bullets.append(f"Ada {len(menus)} menu harian siap dipesan.")
        if forecast_text:
            bullets.append(forecast_text)
        return {
            "ringkasan_dapur": dapur_text,
            "ringkasan_pemilik": pemilik_text,
            "poin_penting": bullets,
        }

    ordered_labels, sold_out, low_quota = _build_menu_status_parts(menus)

    if ordered_labels:
        menu_text = ", ".join(ordered_labels)
        dapur_base = (
            f"Total {stats.total_porsi_terpesan} porsi dari {stats.total_confirmed} pesanan terkonfirmasi "
            f"pada {req.tanggal}: {menu_text}."
        )
    else:
        dapur_base = (
            f"Total {stats.total_porsi_terpesan} porsi dari {stats.total_confirmed} pesanan terkonfirmasi "
            f"pada {req.tanggal}."
        )

    if notes:
        shown_notes = "; ".join(notes[:MAX_DETAIL_NOTES])
        dapur_text = f"{dapur_base} Catatan khusus: {shown_notes}."
    else:
        dapur_text = f"{dapur_base} Tidak ada catatan khusus tambahan."

    pemilik_parts = [
        f"Pada {req.tanggal} tercatat {stats.total_confirmed} pesanan terkonfirmasi "
        f"({stats.total_porsi_terpesan} porsi)."
    ]
    if stats.total_needs_review > 0:
        pemilik_parts.append(f"Masih ada {stats.total_needs_review} pesanan berstatus needs_review untuk dicek.")
    if sold_out:
        pemilik_parts.append(f"Menu habis: {', '.join(sold_out)}.")
    if low_quota:
        pemilik_parts.append(f"Kuota menipis: {', '.join(low_quota)}.")
    if forecast_text:
        pemilik_parts.append(forecast_text)

    bullets = [
        f"Total {stats.total_porsi_terpesan} porsi terpesan dari {stats.total_confirmed} pesanan terkonfirmasi."
    ]
    if ordered_labels:
        bullets.append(f"Menu terbanyak: {ordered_labels[0]}.")
    if sold_out or low_quota:
        stock_alerts = []
        if sold_out:
            stock_alerts.append(f"habis: {', '.join(sold_out)}")
        if low_quota:
            stock_alerts.append(f"menipis: {', '.join(low_quota)}")
        bullets.append(f"Status kuota — {'; '.join(stock_alerts)}.")
    if stats.total_needs_review > 0:
        bullets.append(f"Ada {stats.total_needs_review} pesanan needs_review menunggu konfirmasi admin.")
    if notes:
        bullets.append(f"Catatan dapur utama: {'; '.join(notes[:3])}.")
    if forecast_text:
        bullets.append(forecast_text)

    return {
        "ringkasan_dapur": dapur_text,
        "ringkasan_pemilik": " ".join(pemilik_parts),
        "poin_penting": bullets,
    }


def _sanitized_prompt_payload(req: GenerateSummaryRequest) -> dict[str, Any]:
    """Menyiapkan payload JSON ringkas tanpa UUID internal untuk dikirim ke Gemini."""
    menus_clean = [
        {
            "nama_menu": m.nama_menu,
            **({"kuota_awal": m.kuota_awal} if m.kuota_awal is not None else {}),
            "sisa_kuota": m.sisa_kuota,
            "total_porsi_dipesan": m.total_porsi_dipesan,
        }
        for m in req.rekap_dapur_per_menu
    ]
    notes_clean = [n.model_dump(exclude_none=True) for n in req.catatan_khusus]
    forecast_clean = (
        req.forecast_besok.model_dump(exclude_none=True)
        if isinstance(req.forecast_besok, ForecastBesok)
        else req.forecast_besok
    )
    return {
        "tanggal": req.tanggal,
        "ringkasan_pesanan": req.ringkasan_pesanan.model_dump(),
        "rekap_dapur_per_menu": menus_clean,
        "catatan_khusus": notes_clean,
        "forecast_besok": forecast_clean,
    }


def build_summary_prompt(req: GenerateSummaryRequest) -> tuple[str, str]:
    """Menyusun system instruction dan prompt few-shot terstruktur untuk Gemini."""
    system_instruction = (
        "Kamu adalah asisten operasional Kantin Baiiq MBR (katering rumahan harian). "
        "Tugasmu membuat ringkasan harian yang ringkas, jelas, dan siap dibaca staf dapur maupun pemilik kantin "
        "berdasarkan data JSON terstruktur.\n\n"
        "ATURAN KETAT ANTI-HALUSINASI:\n"
        "1. Kembalikan HANYA JSON valid dengan tepat 3 key: "
        '"ringkasan_dapur" (string), "ringkasan_pemilik" (string), dan "poin_penting" (array of strings, 2-6 item).\n'
        "2. Gunakan HANYA angka, nama menu, nama pemesan, dan catatan yang benar-benar ada pada data input. "
        "DILARANG keras mengarang angka baru, menghitung persentase baru, atau menambah angka ambang batas yang tidak tertulis di input.\n"
        "3. Pada hari aktif (total_porsi_terpesan > 0), sebutkan angka pasti total_porsi_terpesan dan total_confirmed.\n"
        "4. ringkasan_dapur fokus ke jumlah porsi per menu yang harus disiapkan dan catatan khusus masak/antar.\n"
        "5. ringkasan_pemilik fokus ke performa pesanan hari ini, menu habis/sisa kuota sedikit, antrean needs_review, dan forecast_besok bila ada.\n"
        "6. poin_penting berisi kalimat singkat tanpa awalan nomor urut (1., 2., dst.)."
    )

    payload_json = json.dumps(_sanitized_prompt_payload(req), ensure_ascii=False)
    ex1_in = json.dumps(_FEW_SHOT_EXAMPLE_1_INPUT, ensure_ascii=False)
    ex1_out = json.dumps(_FEW_SHOT_EXAMPLE_1_OUTPUT, ensure_ascii=False)
    ex2_in = json.dumps(_FEW_SHOT_EXAMPLE_2_INPUT, ensure_ascii=False)
    ex2_out = json.dumps(_FEW_SHOT_EXAMPLE_2_OUTPUT, ensure_ascii=False)

    user_prompt = (
        "Berikut contoh format masukan dan keluaran yang diharapkan:\n\n"
        f"Contoh 1 Input:\n{ex1_in}\n"
        f"Contoh 1 Output:\n{ex1_out}\n\n"
        f"Contoh 2 Input:\n{ex2_in}\n"
        f"Contoh 2 Output:\n{ex2_out}\n\n"
        "Sekarang buat ringkasan untuk data aktual berikut (patuhi seluruh aturan anti-halusinasi):\n"
        f"Input:\n{payload_json}\n"
        "Output:"
    )
    return system_instruction, user_prompt


def _extract_ints_from_text(text: Optional[str]) -> set[int]:
    if not text:
        return set()
    return {int(tok) for tok in _INT_RE.findall(str(text))}


def _extract_ints_from_any(value: Any) -> set[int]:
    if value is None or isinstance(value, bool):
        return set()
    if isinstance(value, int):
        return {value} if value >= 0 else set()
    if isinstance(value, float):
        return {int(value)} if value >= 0 and value.is_integer() else set()
    if isinstance(value, str):
        return _extract_ints_from_text(value)
    if isinstance(value, ForecastBesok):
        return _extract_ints_from_any(value.model_dump(exclude_none=True))
    if isinstance(value, dict):
        nums: set[int] = set()
        for v in value.values():
            nums.update(_extract_ints_from_any(v))
        return nums
    if isinstance(value, (list, tuple, set)):
        nums = set()
        for v in value:
            nums.update(_extract_ints_from_any(v))
        return nums
    return set()


def _collect_allowed_numbers(req: GenerateSummaryRequest) -> set[int]:
    """Mengumpulkan seluruh bilangan bulat valid yang berasal dari input request."""
    stats = req.ringkasan_pesanan
    allowed: set[int] = {
        stats.total_confirmed,
        stats.total_needs_review,
        stats.total_porsi_terpesan,
        len(req.rekap_dapur_per_menu),
        len(req.catatan_khusus),
    }
    allowed.update(_extract_ints_from_text(req.tanggal))

    ordered_count = 0
    sold_out_count = 0
    total_sisa = 0
    total_dipesan = 0
    for item in req.rekap_dapur_per_menu:
        allowed.add(item.sisa_kuota)
        allowed.add(item.total_porsi_dipesan)
        total_sisa += item.sisa_kuota
        total_dipesan += item.total_porsi_dipesan
        if item.total_porsi_dipesan > 0:
            ordered_count += 1
        if item.sisa_kuota == 0:
            sold_out_count += 1
        if item.kuota_awal is not None:
            allowed.add(item.kuota_awal)
        allowed.update(_extract_ints_from_text(item.nama_menu))

    allowed.update({ordered_count, sold_out_count, total_sisa, total_dipesan})

    for note in req.catatan_khusus:
        if note.jumlah_porsi is not None:
            allowed.add(note.jumlah_porsi)
        for txt in (
            note.nama_pemesan,
            note.nama_menu,
            note.catatan_item,
            note.catatan_transaksi,
            note.metode_antar,
        ):
            allowed.update(_extract_ints_from_text(txt))

    allowed.update(_extract_ints_from_any(req.forecast_besok))
    return allowed


def validate_summary_numbers(req: GenerateSummaryRequest, generated: dict[str, Any]) -> tuple[bool, Optional[str]]:
    """Memvalidasi struktur output Gemini serta memastikan tidak ada angka halusinasi."""
    if not isinstance(generated, dict):
        return False, "invalid_json"

    dapur = generated.get("ringkasan_dapur")
    pemilik = generated.get("ringkasan_pemilik")
    poin = generated.get("poin_penting")

    if not isinstance(dapur, str) or not dapur.strip():
        return False, "invalid_json"
    if not isinstance(pemilik, str) or not pemilik.strip():
        return False, "invalid_json"
    if not isinstance(poin, list) or not poin or not all(isinstance(p, str) and p.strip() for p in poin):
        return False, "invalid_json"

    combined_text = "\n".join([dapur, pemilik, *poin])
    output_numbers = _extract_ints_from_text(combined_text)
    allowed_numbers = _collect_allowed_numbers(req)

    unexpected = output_numbers - allowed_numbers
    if unexpected:
        return False, "validation_mismatch"

    if req.ringkasan_pesanan.total_porsi_terpesan > 0:
        if req.ringkasan_pesanan.total_porsi_terpesan not in output_numbers:
            return False, "validation_mismatch"
    if req.ringkasan_pesanan.total_confirmed > 0:
        if req.ringkasan_pesanan.total_confirmed not in output_numbers:
            return False, "validation_mismatch"

    return True, None


def call_gemini_api(
    system_instruction: str,
    user_prompt: str,
    api_key: str,
    model: str,
    timeout_seconds: float,
) -> str:
    """Memanggil Google Gemini API menggunakan SDK google-genai dengan timeout terukur."""
    from google import genai
    from google.genai import types

    timeout_ms = max(1000, int(round(timeout_seconds * 1000)))
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=0.2,
        response_mime_type="application/json",
    )
    response = client.models.generate_content(
        model=model,
        contents=user_prompt,
        config=config,
    )
    text = getattr(response, "text", None)
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Gemini mengembalikan respons kosong.")
    return text


def _safe_status_code(exc: Exception) -> Any:
    """Mengambil status code HTTP/API dari exception bila tersedia."""
    return getattr(exc, "code", None) or getattr(exc, "status_code", None)


def _classify_exception(exc: Exception) -> str:
    """Mengklasifikasikan exception panggilan Gemini ke kode fallback_reason standar."""
    exc_name = type(exc).__name__.lower()
    msg = str(exc).lower()
    status_code = _safe_status_code(exc)

    if isinstance(exc, TimeoutError) or "timeout" in exc_name or "timed out" in msg or "timeout" in msg or "deadline_exceeded" in msg:
        return "timeout"
    if status_code == 429 or "429" in msg or "resource_exhausted" in msg or "quota" in msg or "rate limit" in msg:
        return "quota_exceeded"
    if status_code == 404 or "404" in msg or "not_found" in msg or "is no longer available" in msg:
        return "model_not_found"
    return "api_error"


def _parse_json_payload(raw_text: str) -> Optional[dict[str, Any]]:
    cleaned = _CODE_FENCE_RE.sub("", raw_text.strip()).strip()
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _fallback_response(req: GenerateSummaryRequest, reason: str) -> GenerateSummaryResponse:
    template = build_deterministic_summary(req)
    return GenerateSummaryResponse(
        tanggal=req.tanggal,
        ringkasan_dapur=template["ringkasan_dapur"],
        ringkasan_pemilik=template["ringkasan_pemilik"],
        poin_penting=template["poin_penting"],
        source="fallback",
        model_used=FALLBACK_MODEL_NAME,
        fallback_reason=reason,
    )


def generate_daily_summary(req: GenerateSummaryRequest) -> GenerateSummaryResponse:
    """Menghasilkan ringkasan harian via Gemini dengan validasi ketat & fallback deterministik."""
    api_key, model, timeout_seconds = get_gemini_config()
    if not api_key:
        logger.warning("[genai.summary] fallback dipicu (reason=missing_api_key)")
        return _fallback_response(req, "missing_api_key")

    system_instruction, user_prompt = build_summary_prompt(req)
    active_model = model
    try:
        raw_text = call_gemini_api(
            system_instruction=system_instruction,
            user_prompt=user_prompt,
            api_key=api_key,
            model=active_model,
            timeout_seconds=timeout_seconds,
        )
    except Exception as exc:
        reason = _classify_exception(exc)
        status_code = _safe_status_code(exc)
        if reason == "model_not_found" and active_model != DEFAULT_GEMINI_MODEL:
            logger.warning(
                "[genai.summary] model tidak tersedia (model=%s, status=%s, exc=%s); "
                "mencoba ulang dengan default=%s",
                active_model,
                status_code,
                type(exc).__name__,
                DEFAULT_GEMINI_MODEL,
            )
            active_model = DEFAULT_GEMINI_MODEL
            try:
                raw_text = call_gemini_api(
                    system_instruction=system_instruction,
                    user_prompt=user_prompt,
                    api_key=api_key,
                    model=active_model,
                    timeout_seconds=timeout_seconds,
                )
            except Exception as retry_exc:
                retry_reason = _classify_exception(retry_exc)
                logger.warning(
                    "[genai.summary] fallback dipicu (reason=%s, model=%s, status=%s, exc=%s)",
                    retry_reason,
                    active_model,
                    _safe_status_code(retry_exc),
                    type(retry_exc).__name__,
                )
                return _fallback_response(req, retry_reason)
        else:
            logger.warning(
                "[genai.summary] fallback dipicu (reason=%s, model=%s, status=%s, exc=%s)",
                reason,
                active_model,
                status_code,
                type(exc).__name__,
            )
            return _fallback_response(req, reason)

    parsed = _parse_json_payload(raw_text)
    if parsed is None:
        logger.warning("[genai.summary] fallback dipicu (reason=invalid_json, model=%s)", active_model)
        return _fallback_response(req, "invalid_json")

    is_valid, invalid_reason = validate_summary_numbers(req, parsed)
    if not is_valid:
        logger.warning(
            "[genai.summary] fallback dipicu (reason=%s, model=%s)",
            invalid_reason or "validation_mismatch",
            active_model,
        )
        return _fallback_response(req, invalid_reason or "validation_mismatch")

    return GenerateSummaryResponse(
        tanggal=req.tanggal,
        ringkasan_dapur=parsed["ringkasan_dapur"].strip(),
        ringkasan_pemilik=parsed["ringkasan_pemilik"].strip(),
        poin_penting=[p.strip() for p in parsed["poin_penting"]],
        source="gemini",
        model_used=active_model,
        fallback_reason=None,
    )
