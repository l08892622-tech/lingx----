# -*- coding: utf-8 -*-
"""PyTorch TextCNN / BiLSTM ticket classification with gensim word vectors."""

import csv
import json
import random
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from gensim.models import Word2Vec
from sklearn.model_selection import train_test_split

from .preprocess import tokenize

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
MODEL_DIR = DATA_DIR / "models"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

MAX_LEN = 40
EMBED_DIM = 64
PAD_IDX = 0
UNK_IDX = 1

torch.manual_seed(42)
np.random.seed(42)
random.seed(42)


def _corpus():
    texts = []
    tickets_path = DATA_DIR / "tickets.csv"
    if tickets_path.exists():
        with tickets_path.open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                if row.get("text"):
                    texts.append(row["text"])
    faq_path = DATA_DIR / "faq.csv"
    if faq_path.exists():
        with faq_path.open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                if row.get("question"):
                    texts.append(row["question"])
                if row.get("answer"):
                    texts.append(row["answer"])
    knowledge_path = DATA_DIR / "knowledge.txt"
    if knowledge_path.exists():
        texts.append(knowledge_path.read_text(encoding="utf-8"))
    return [tokenize(t) for t in texts]


def ensure_word2vec(force=False):
    model_path = MODEL_DIR / "word2vec.model"
    if model_path.exists() and not force:
        return Word2Vec.load(str(model_path))
    sentences = _corpus()
    model = Word2Vec(
        sentences=sentences,
        vector_size=EMBED_DIM,
        window=5,
        min_count=1,
        sg=0,
        epochs=25,
        seed=42,
    )
    model.save(str(model_path))
    return model


def _load_tickets():
    rows = []
    path = DATA_DIR / "tickets.csv"
    if not path.exists():
        return rows
    with path.open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row.get("text"):
                rows.append(row)
    return rows


def _build_vocab(corpus, w2v):
    freq = {}
    for words in corpus:
        for word in words:
            freq[word] = freq.get(word, 0) + 1
    words = sorted(freq, key=lambda w: (-freq[w], w))
    vocab = {"<PAD>": PAD_IDX, "<UNK>": UNK_IDX}
    for word in words:
        if word not in vocab and word in w2v.wv:
            vocab[word] = len(vocab)
    return vocab


def _embedding_matrix(vocab, w2v):
    matrix = np.random.normal(0, 0.1, (len(vocab), EMBED_DIM)).astype(np.float32)
    matrix[PAD_IDX] = 0
    for word, idx in vocab.items():
        if word in w2v.wv:
            matrix[idx] = w2v.wv[word]
    return matrix


def _encode(words, vocab, max_len=MAX_LEN):
    ids = [vocab.get(w, UNK_IDX) for w in words[:max_len]]
    return ids + [PAD_IDX] * (max_len - len(ids))


class TextCNN(nn.Module):
    def __init__(self, vocab_size, embed_dim, num_filters, filter_sizes, num_classes,
                 dropout=0.3, pretrained=None, pad_idx=PAD_IDX):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, embed_dim, padding_idx=pad_idx)
        if pretrained is not None:
            self.embedding.weight.data.copy_(torch.from_numpy(pretrained))
        self.convs = nn.ModuleList([
            nn.Conv1d(embed_dim, num_filters, size, padding=size // 2)
            for size in filter_sizes
        ])
        self.dropout = nn.Dropout(dropout)
        self.fc = nn.Linear(num_filters * len(filter_sizes), num_classes)

    def forward(self, x):
        emb = self.embedding(x).transpose(1, 2)
        pooled = [torch.max(torch.relu(conv(emb)), dim=2).values for conv in self.convs]
        out = torch.cat(pooled, dim=1)
        return self.fc(self.dropout(out))


class BiLSTM(nn.Module):
    def __init__(self, vocab_size, embed_dim, hidden_size, num_classes,
                 num_layers=1, dropout=0.3, pretrained=None, pad_idx=PAD_IDX):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, embed_dim, padding_idx=pad_idx)
        if pretrained is not None:
            self.embedding.weight.data.copy_(torch.from_numpy(pretrained))
        self.lstm = nn.LSTM(embed_dim, hidden_size, num_layers,
                            batch_first=True, bidirectional=True)
        self.dropout = nn.Dropout(dropout)
        self.fc = nn.Linear(hidden_size * 2, num_classes)

    def forward(self, x, lengths):
        emb = self.embedding(x)
        packed = nn.utils.rnn.pack_padded_sequence(
            emb, lengths.cpu(), batch_first=True, enforce_sorted=False
        )
        _, (hidden, _) = self.lstm(packed)
        out = torch.cat((hidden[-2], hidden[-1]), dim=1)
        return self.fc(self.dropout(out))


def _make_model(model_name, vocab_size, num_classes, pretrained):
    if model_name == "bilstm":
        return BiLSTM(
            vocab_size=vocab_size,
            embed_dim=EMBED_DIM,
            hidden_size=64,
            num_classes=num_classes,
            pretrained=pretrained,
        )
    return TextCNN(
        vocab_size=vocab_size,
        embed_dim=EMBED_DIM,
        num_filters=128,
        filter_sizes=[2, 3, 4],
        num_classes=num_classes,
        pretrained=pretrained,
    )


def _batches(X, Y, lengths, batch_size):
    indices = list(range(len(X)))
    random.shuffle(indices)
    for i in range(0, len(indices), batch_size):
        batch = indices[i:i + batch_size]
        yield (
            torch.tensor(X[batch], dtype=torch.long),
            torch.tensor(Y[batch], dtype=torch.long),
            torch.tensor(lengths[batch], dtype=torch.long),
        )


def train_model(model_name="textcnn", epochs=30, batch_size=32, lr=1e-3, force_word2vec=False):
    rows = _load_tickets()
    labels = sorted({r["category"] for r in rows})
    label_to_id = {label: i for i, label in enumerate(labels)}
    corpus = [tokenize(r["text"]) for r in rows]
    w2v = ensure_word2vec(force=force_word2vec)
    vocab = _build_vocab(corpus, w2v)
    matrix = _embedding_matrix(vocab, w2v)

    X = [_encode(words, vocab) for words in corpus]
    Y = [label_to_id[r["category"]] for r in rows]
    lengths = [min(len(words), MAX_LEN) for words in corpus]
    X = np.array(X, dtype=np.int64)
    Y = np.array(Y, dtype=np.int64)
    lengths = np.array(lengths, dtype=np.int64)

    X_train, X_val, Y_train, Y_val, L_train, L_val = train_test_split(
        X, Y, lengths, test_size=0.2, stratify=Y, random_state=42
    )

    model = _make_model(model_name, len(vocab), len(labels), matrix)
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=lr)
    loss_history = []
    val_loss_history = []
    best_acc = 0.0
    start = time.time()

    for epoch in range(1, epochs + 1):
        model.train()
        total_loss = 0.0
        correct = 0
        total = 0
        for xb, yb, lb in _batches(X_train, Y_train, L_train, batch_size):
            optimizer.zero_grad()
            if isinstance(model, BiLSTM):
                logits = model(xb, lb)
            else:
                logits = model(xb)
            loss = criterion(logits, yb)
            loss.backward()
            optimizer.step()
            total_loss += loss.item() * len(yb)
            correct += (logits.argmax(1) == yb).sum().item()
            total += len(yb)

        model.eval()
        with torch.no_grad():
            val_loss = 0.0
            val_correct = 0
            val_total = 0
            for xb, yb, lb in _batches(X_val, Y_val, L_val, batch_size):
                if isinstance(model, BiLSTM):
                    logits = model(xb, lb)
                else:
                    logits = model(xb)
                val_loss += criterion(logits, yb).item() * len(yb)
                val_correct += (logits.argmax(1) == yb).sum().item()
                val_total += len(yb)

        acc = correct / total
        val_acc = val_correct / val_total
        loss_history.append(round(total_loss / total, 4))
        val_loss_history.append(round(val_loss / val_total, 4))
        if val_acc > best_acc:
            best_acc = val_acc
            checkpoint = {
                "state_dict": model.state_dict(),
                "vocab": vocab,
                "labels": labels,
                "model_name": model_name,
                "config": {
                    "embed_dim": EMBED_DIM,
                    "max_len": MAX_LEN,
                    "vocab_size": len(vocab),
                    "num_classes": len(labels),
                },
            }

    path = MODEL_DIR / f"model_{model_name}.pt"
    torch.save(checkpoint, path)
    metrics = {
        "model_name": model_name,
        "epochs": epochs,
        "accuracy": round(acc, 4),
        "val_accuracy": round(best_acc, 4),
        "loss_history": loss_history,
        "val_loss_history": val_loss_history,
        "train_time": round(time.time() - start, 2),
        "num_samples": len(rows),
        "vocab_size": len(vocab),
        "labels": labels,
    }
    (MODEL_DIR / f"metrics_{model_name}.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return metrics


class TicketClassifier:
    def __init__(self, model_name="textcnn"):
        self.model_name = model_name
        self.path = MODEL_DIR / f"model_{model_name}.pt"
        if not self.path.exists():
            train_model(model_name)
        data = torch.load(self.path, map_location="cpu", weights_only=False)
        self.vocab = data["vocab"]
        self.labels = data["labels"]
        self.model = _make_model(
            model_name, len(self.vocab), len(self.labels), None
        )
        self.model.load_state_dict(data["state_dict"])
        self.model.eval()

    def predict(self, text, topk=3):
        words = tokenize(text)
        x = torch.tensor([_encode(words, self.vocab)], dtype=torch.long)
        length = torch.tensor([min(len(words), MAX_LEN)], dtype=torch.long)
        with torch.no_grad():
            if isinstance(self.model, BiLSTM):
                logits = self.model(x, length)
            else:
                logits = self.model(x)
            probs = torch.softmax(logits, dim=1)[0]
        top = torch.topk(probs, min(topk, len(self.labels)))
        return {
            "label": self.labels[top.indices[0].item()],
            "confidence": round(probs[top.indices[0].item()].item(), 4),
            "top": [
                {
                    "label": self.labels[idx.item()],
                    "confidence": round(probs[idx.item()].item(), 4),
                }
                for idx in top.indices
            ],
        }


def model_status():
    result = []
    for name in ("textcnn", "bilstm"):
        metrics_path = MODEL_DIR / f"metrics_{name}.json"
        model_path = MODEL_DIR / f"model_{name}.pt"
        metrics = None
        if metrics_path.exists():
            metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        result.append({
            "name": name,
            "ready": model_path.exists(),
            "metrics": metrics,
        })
    return result
