"""Model 2 (Challenger Deep Learning): Fine-Tuned IndoBERT Two-Stage (Sequence + BIO-NER)."""

from __future__ import annotations

import gc
import json
import os
import random
import time
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.utils.class_weight import compute_class_weight
from torch.utils.data import DataLoader, Dataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoModelForTokenClassification,
    AutoTokenizer,
    get_linear_schedule_with_warmup,
)

from src.bio_aligner import BIO_LABELS, align_row_to_bio
from src.postprocess import decode_predictions_to_order
from src.preprocess import AKUN_STAF, clean_message_text, tokenize_message
from src.schema import OrderParseResponse

DEFAULT_BACKBONE = "indobenchmark/indobert-base-p1"
LABEL2ID = {lbl: idx for idx, lbl in enumerate(BIO_LABELS)}
ID2LABEL = {idx: lbl for idx, lbl in enumerate(BIO_LABELS)}


def _set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def _format_s1_text(pesan: str, pengirim: Optional[str]) -> str:
    role = "STAF" if (pengirim and str(pengirim).strip() in AKUN_STAF) else "PELANGGAN"
    return f"[{role}] {clean_message_text(pesan)}"


def _tokens_for_bert(tokens: list[str], pengirim: Optional[str] = None) -> list[str]:
    """Mengganti '<NL>' menjadi ';' agar WordPiece mempertahankan batas baris dengan 1-to-1 word_id."""
    role = "staf" if (pengirim and str(pengirim).strip() in AKUN_STAF) else "pelanggan"
    mapped = [";" if t == "<NL>" else t for t in tokens]
    return [role, ":"] + mapped


class _SeqClsDataset(Dataset):
    def __init__(self, texts: list[str], labels: list[int], tokenizer: Any, max_len: int) -> None:
        enc = tokenizer(
            texts,
            truncation=True,
            padding=False,
            max_length=max_len,
        )
        self.input_ids = enc["input_ids"]
        self.attention_mask = enc["attention_mask"]
        self.labels = labels

    def __len__(self) -> int:
        return len(self.labels)

    def __getitem__(self, idx: int) -> dict[str, Any]:
        return {
            "input_ids": self.input_ids[idx],
            "attention_mask": self.attention_mask[idx],
            "labels": self.labels[idx],
        }


def _collate_seq(batch: list[dict[str, Any]], pad_id: int) -> dict[str, torch.Tensor]:
    max_len = max(len(x["input_ids"]) for x in batch)
    input_ids, attn, labels = [], [], []
    for x in batch:
        pad_n = max_len - len(x["input_ids"])
        input_ids.append(x["input_ids"] + [pad_id] * pad_n)
        attn.append(x["attention_mask"] + [0] * pad_n)
        labels.append(x["labels"])
    return {
        "input_ids": torch.tensor(input_ids, dtype=torch.long),
        "attention_mask": torch.tensor(attn, dtype=torch.long),
        "labels": torch.tensor(labels, dtype=torch.long),
    }


class _TokenClsDataset(Dataset):
    def __init__(
        self,
        words_list: list[list[str]],
        bio_tags_list: list[list[str]],
        tokenizer: Any,
        max_len: int,
    ) -> None:
        self.items: list[dict[str, Any]] = []
        for words, tags in zip(words_list, bio_tags_list):
            enc = tokenizer(
                words,
                is_split_into_words=True,
                truncation=True,
                padding=False,
                max_length=max_len,
            )
            word_ids = enc.word_ids()
            aligned_labels: list[int] = []
            prev_word_id = None
            for wid in word_ids:
                if wid is None:
                    aligned_labels.append(-100)
                elif wid != prev_word_id:
                    aligned_labels.append(LABEL2ID.get(tags[wid], 0))
                else:
                    aligned_labels.append(-100)
                prev_word_id = wid

            self.items.append({
                "input_ids": enc["input_ids"],
                "attention_mask": enc["attention_mask"],
                "labels": aligned_labels,
            })

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, idx: int) -> dict[str, Any]:
        return self.items[idx]


def _collate_tok(batch: list[dict[str, Any]], pad_id: int) -> dict[str, torch.Tensor]:
    max_len = max(len(x["input_ids"]) for x in batch)
    input_ids, attn, labels = [], [], []
    for x in batch:
        pad_n = max_len - len(x["input_ids"])
        input_ids.append(x["input_ids"] + [pad_id] * pad_n)
        attn.append(x["attention_mask"] + [0] * pad_n)
        labels.append(x["labels"] + [-100] * pad_n)
    return {
        "input_ids": torch.tensor(input_ids, dtype=torch.long),
        "attention_mask": torch.tensor(attn, dtype=torch.long),
        "labels": torch.tensor(labels, dtype=torch.long),
    }


class IndoBERTOrderParser:
    """Model 2: Two-Stage Fine-Tuned IndoBERT (Sequence Classifier + BIO Token Classifier)."""

    def __init__(
        self,
        model_name: str = DEFAULT_BACKBONE,
        order_threshold: float = 0.5,
        s1_epochs: int = 5,
        s2_epochs: int = 8,
        batch_size: int = 16,
        s1_lr: float = 3e-5,
        s2_lr: float = 5e-5,
        s1_max_len: int = 128,
        s2_max_len: int = 160,
        random_state: int = 42,
        quantized: bool = False,
    ) -> None:
        self.model_name = model_name
        self.order_threshold = order_threshold
        self.s1_epochs = s1_epochs
        self.s2_epochs = s2_epochs
        self.batch_size = batch_size
        self.s1_lr = s1_lr
        self.s2_lr = s2_lr
        self.s1_max_len = s1_max_len
        self.s2_max_len = s2_max_len
        self.random_state = random_state
        self.quantized = quantized

        torch.set_num_threads(min(8, os.cpu_count() or 4))
        self.device = torch.device("cpu")
        self.tokenizer: Any = None
        self.s1_model: Any = None
        self.s2_model: Any = None

    def fit(self, df_train: pd.DataFrame) -> dict[str, Any]:
        """Melatih Stage 1 & Stage 2 IndoBERT pada df_train (CPU-friendly)."""
        _set_seed(self.random_state)
        t0 = time.perf_counter()

        self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)

        # --- Stage 1: Sequence Classification (is_order) ---
        texts_s1 = [
            _format_s1_text(str(r["Pesan_Gabungan"]), str(r["Pengirim_Bersih"]))
            for _, r in df_train.iterrows()
        ]
        labels_s1 = (df_train["Target_Menu"].astype(str).str.strip() != "-").astype(int).tolist()

        class_weights = compute_class_weight(
            class_weight="balanced",
            classes=np.array([0, 1]),
            y=np.array(labels_s1),
        )
        weight_tensor = torch.tensor(class_weights, dtype=torch.float, device=self.device)
        loss_fn_s1 = nn.CrossEntropyLoss(weight=weight_tensor)

        pad_id = self.tokenizer.pad_token_id or 0
        ds_s1 = _SeqClsDataset(texts_s1, labels_s1, self.tokenizer, self.s1_max_len)
        dl_s1 = DataLoader(
            ds_s1,
            batch_size=self.batch_size,
            shuffle=True,
            collate_fn=lambda b: _collate_seq(b, pad_id),
        )

        self.s1_model = AutoModelForSequenceClassification.from_pretrained(
            self.model_name,
            num_labels=2,
        ).to(self.device)
        opt_s1 = torch.optim.AdamW(self.s1_model.parameters(), lr=self.s1_lr, weight_decay=0.01)
        total_steps_s1 = len(dl_s1) * self.s1_epochs
        sched_s1 = get_linear_schedule_with_warmup(
            opt_s1, num_warmup_steps=max(1, int(0.1 * total_steps_s1)), num_training_steps=total_steps_s1
        )

        self.s1_model.train()
        for _ in range(self.s1_epochs):
            for batch in dl_s1:
                opt_s1.zero_grad()
                out = self.s1_model(
                    input_ids=batch["input_ids"].to(self.device),
                    attention_mask=batch["attention_mask"].to(self.device),
                )
                loss = loss_fn_s1(out.logits, batch["labels"].to(self.device))
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.s1_model.parameters(), 1.0)
                opt_s1.step()
                sched_s1.step()

        self.s1_model.eval()
        del opt_s1, sched_s1, ds_s1, dl_s1
        gc.collect()

        # --- Stage 2: Token Classification (BIO-NER) pada pesanan valid ---
        df_valid = df_train[df_train["Target_Menu"].astype(str).str.strip() != "-"]
        words_list: list[list[str]] = []
        tags_list: list[list[str]] = []
        for _, row in df_valid.iterrows():
            tokens, tags, _ = align_row_to_bio(row)
            if tokens:
                words_list.append(_tokens_for_bert(tokens, str(row["Pengirim_Bersih"])))
                # Tambah 2 tag 'O' untuk prefix role & ':'
                tags_list.append(["O", "O"] + tags)

        ds_s2 = _TokenClsDataset(words_list, tags_list, self.tokenizer, self.s2_max_len)
        dl_s2 = DataLoader(
            ds_s2,
            batch_size=self.batch_size,
            shuffle=True,
            collate_fn=lambda b: _collate_tok(b, pad_id),
        )

        self.s2_model = AutoModelForTokenClassification.from_pretrained(
            self.model_name,
            num_labels=len(BIO_LABELS),
            id2label=ID2LABEL,
            label2id=LABEL2ID,
        ).to(self.device)
        opt_s2 = torch.optim.AdamW(self.s2_model.parameters(), lr=self.s2_lr, weight_decay=0.01)
        total_steps_s2 = len(dl_s2) * self.s2_epochs
        sched_s2 = get_linear_schedule_with_warmup(
            opt_s2, num_warmup_steps=max(1, int(0.1 * total_steps_s2)), num_training_steps=total_steps_s2
        )

        self.s2_model.train()
        for _ in range(self.s2_epochs):
            for batch in dl_s2:
                opt_s2.zero_grad()
                out = self.s2_model(
                    input_ids=batch["input_ids"].to(self.device),
                    attention_mask=batch["attention_mask"].to(self.device),
                    labels=batch["labels"].to(self.device),
                )
                out.loss.backward()
                torch.nn.utils.clip_grad_norm_(self.s2_model.parameters(), 1.0)
                opt_s2.step()
                sched_s2.step()

        self.s2_model.eval()
        del opt_s2, sched_s2, ds_s2, dl_s2
        gc.collect()

        elapsed = time.perf_counter() - t0
        return {"train_seconds": round(elapsed, 3), "s1_samples": len(texts_s1), "s2_samples": len(words_list)}

    def quantize_for_cpu(self) -> None:
        """Menerapkan dynamic INT8 quantization pada Linear layers untuk mempercepat serving CPU."""
        if self.s1_model is not None:
            self.s1_model = torch.ao.quantization.quantize_dynamic(
                self.s1_model, {nn.Linear}, dtype=torch.qint8
            )
        if self.s2_model is not None:
            self.s2_model = torch.ao.quantization.quantize_dynamic(
                self.s2_model, {nn.Linear}, dtype=torch.qint8
            )
        self.quantized = True

    @torch.inference_mode()
    def predict_one(
        self,
        pesan: str,
        pengirim: Optional[str] = None,
        daily_active_menu: Optional[list[str]] = None,
        context_messages: Optional[list[dict[str, Any]]] = None,
    ) -> OrderParseResponse:
        """Memprediksi satu pesan WhatsApp menjadi kontrak OrderParseResponse."""
        s1_text = _format_s1_text(pesan, pengirim)
        enc1 = self.tokenizer(
            s1_text,
            truncation=True,
            max_length=self.s1_max_len,
            return_tensors="pt",
        )
        logits1 = self.s1_model(
            input_ids=enc1["input_ids"].to(self.device),
            attention_mask=enc1["attention_mask"].to(self.device),
        ).logits
        probs1 = torch.softmax(logits1, dim=-1)[0]
        prob_order = float(probs1[1].item())
        is_order_pred = prob_order >= self.order_threshold

        tokens = tokenize_message(pesan)
        if not is_order_pred or not tokens:
            tags = ["O"] * len(tokens)
        else:
            bert_words = _tokens_for_bert(tokens, pengirim)
            enc2 = self.tokenizer(
                bert_words,
                is_split_into_words=True,
                truncation=True,
                max_length=self.s2_max_len,
                return_tensors="pt",
            )
            logits2 = self.s2_model(
                input_ids=enc2["input_ids"].to(self.device),
                attention_mask=enc2["attention_mask"].to(self.device),
            ).logits[0]
            pred_ids = torch.argmax(logits2, dim=-1).tolist()
            word_ids = enc2.word_ids(batch_index=0)

            word_tags = ["O"] * len(bert_words)
            seen_wids: set[int] = set()
            for pos, wid in enumerate(word_ids):
                if wid is not None and wid not in seen_wids:
                    seen_wids.add(wid)
                    word_tags[wid] = ID2LABEL.get(pred_ids[pos], "O")

            # Buang 2 token prefix role & ':'
            tags = [
                "O" if tok == "<NL>" else tag
                for tok, tag in zip(tokens, word_tags[2:])
            ]

        return decode_predictions_to_order(
            pesan=pesan,
            pengirim=pengirim,
            is_order_pred=is_order_pred,
            is_order_prob=prob_order,
            tokens=tokens,
            tags=tags,
            daily_active_menu=daily_active_menu,
            context_messages=context_messages,
        )

    def predict_df(self, df: pd.DataFrame) -> tuple[list[OrderParseResponse], list[float]]:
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
        s1_dir = out / "stage1"
        s2_dir = out / "stage2"
        tok_dir = out / "tokenizer"
        s1_dir.mkdir(parents=True, exist_ok=True)
        s2_dir.mkdir(parents=True, exist_ok=True)
        tok_dir.mkdir(parents=True, exist_ok=True)

        self.tokenizer.save_pretrained(tok_dir)
        self.s1_model.save_pretrained(s1_dir)
        self.s2_model.save_pretrained(s2_dir)

        with open(out / "config_meta.json", "w", encoding="utf-8") as f:
            json.dump(
                {
                    "model_type": "indobert_two_stage",
                    "model_name": self.model_name,
                    "order_threshold": self.order_threshold,
                    "s1_max_len": self.s1_max_len,
                    "s2_max_len": self.s2_max_len,
                    "random_state": self.random_state,
                    "quantized": self.quantized,
                },
                f,
                indent=2,
            )

    @classmethod
    def load(cls, dir_path: str | Path, quantize_cpu: bool = False) -> "IndoBERTOrderParser":
        p = Path(dir_path)
        with open(p / "config_meta.json", "r", encoding="utf-8") as f:
            meta = json.load(f)
        inst = cls(
            model_name=meta.get("model_name", DEFAULT_BACKBONE),
            order_threshold=float(meta.get("order_threshold", 0.5)),
            s1_max_len=int(meta.get("s1_max_len", 128)),
            s2_max_len=int(meta.get("s2_max_len", 160)),
            random_state=int(meta.get("random_state", 42)),
            quantized=bool(meta.get("quantized", False)),
        )
        inst.tokenizer = AutoTokenizer.from_pretrained(p / "tokenizer")
        inst.s1_model = AutoModelForSequenceClassification.from_pretrained(p / "stage1").to(inst.device)
        inst.s2_model = AutoModelForTokenClassification.from_pretrained(p / "stage2").to(inst.device)
        inst.s1_model.eval()
        inst.s2_model.eval()
        if quantize_cpu and not inst.quantized:
            inst.quantize_for_cpu()
        return inst
