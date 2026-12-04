# -*- coding: utf-8 -*-
"""Train both ticket classifiers (TextCNN and BiLSTM)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.nlp.classify import train_model


def main():
    for name in ("textcnn", "bilstm"):
        metrics = train_model(name, epochs=50, force_word2vec=True)
        print(f"{name}: val_acc={metrics['val_accuracy']:.4f} "
              f"acc={metrics['accuracy']:.4f} vocab={metrics['vocab_size']}")


if __name__ == "__main__":
    main()
