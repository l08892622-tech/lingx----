# -*- coding: utf-8 -*-
"""Retrieval-based FAQ QA and knowledge-base sentence answering."""

import csv
import json
import re
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .preprocess import clean_text, tokenize

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
FAQ_FILE = DATA_DIR / "faq.csv"
KNOWLEDGE_FILE = DATA_DIR / "knowledge.txt"


def _tokenizer(text):
    words = [w for w in tokenize(text) if len(w) > 1]
    return words or tokenize(text)


class QAService:
    def __init__(self):
        self.faqs = []
        self._vectorizer = TfidfVectorizer(
            tokenizer=_tokenizer, preprocessor=clean_text, lowercase=False, min_df=1
        )
        self._matrix = None
        self._knowledge_sentences = []
        self._knowledge_vectorizer = TfidfVectorizer(
            tokenizer=_tokenizer, preprocessor=clean_text, lowercase=False, min_df=1
        )
        self._knowledge_matrix = None
        self._history_items = []
        self._history_vectorizer = TfidfVectorizer(
            tokenizer=_tokenizer, preprocessor=clean_text, lowercase=False, min_df=1
        )
        self._history_matrix = None
        self.reload()

    def reload(self):
        self.faqs = []
        if FAQ_FILE.exists():
            with FAQ_FILE.open(encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    self.faqs.append({
                        "id": int(row["id"]),
                        "category": row.get("category", ""),
                        "question": row.get("question", ""),
                        "answer": row.get("answer", ""),
                        "source": row.get("source", ""),
                        "keywords": row.get("keywords", ""),
                    })
        questions = [f["question"] for f in self.faqs]
        self._matrix = self._vectorizer.fit_transform(questions) if questions else None
        self._load_knowledge()
        self._load_history()

    def _load_knowledge(self):
        self._knowledge_sentences = []
        if not KNOWLEDGE_FILE.exists():
            return
        passages = [p.strip() for p in KNOWLEDGE_FILE.read_text(encoding="utf-8").split("\n\n") if p.strip()]
        for passage in passages:
            sentences = [s.strip() for s in re.split(r"(?<=[。！？!?])", passage) if len(s.strip()) > 8]
            for sentence in sentences:
                self._knowledge_sentences.append({
                    "sentence": sentence,
                    "passage": passage,
                })
        if self._knowledge_sentences:
            docs = [s["sentence"] for s in self._knowledge_sentences]
            self._knowledge_matrix = self._knowledge_vectorizer.fit_transform(docs)
        else:
            self._knowledge_matrix = None

    def _load_history(self):
        self._history_items = []
        tickets_path = DATA_DIR / "tickets.csv"
        if not tickets_path.exists():
            return
        with tickets_path.open(encoding="utf-8-sig") as f:
            rows = [row for row in csv.DictReader(f)]
        for row in rows:
            if row.get("status") != "已解决" and row.get("resolved") != "是":
                continue
            replies = []
            try:
                replies = json.loads(row.get("replies", "[]") or "[]")
            except (TypeError, ValueError):
                pass
            resolution = ""
            for reply in replies:
                if reply.get("role") == "agent" and reply.get("content"):
                    content = reply["content"]
                    if content.startswith("工单已完成"):
                        continue
                    resolution = content
                    break
            text = row.get("text", "")
            if not text:
                continue
            category = row.get("category", "售后")
            sentence = text
            passage = f"历史工单 #{row.get('id')}（{category}）：{text}"
            if resolution:
                passage += f" 处理方案：{resolution}"
            self._history_items.append({
                "sentence": sentence,
                "passage": passage,
                "category": category,
                "resolution": resolution,
                "source": f"历史工单 #{row.get('id')}",
            })
        if self._history_items:
            docs = [s["sentence"] for s in self._history_items]
            self._history_matrix = self._history_vectorizer.fit_transform(docs)
        else:
            self._history_matrix = None

    def search_solutions(self, text, topk=3):
        matches = []
        if self._history_items and self._history_matrix is not None:
            q_vec = self._history_vectorizer.transform([text])
            sims = cosine_similarity(q_vec, self._history_matrix)[0]
            order = sims.argsort()[::-1][:topk]
            for idx in order:
                score = float(sims[idx])
                if score <= 0.02:
                    continue
                item = self._history_items[idx]
                matches.append({
                    "sentence": item["sentence"],
                    "passage": item["passage"],
                    "category": item["category"],
                    "resolution": item["resolution"],
                    "score": round(score, 4),
                    "source": item["source"],
                })
        return {"matches": matches, "best": matches[0] if matches else None}

    def _score(self, query):
        q_vec = self._vectorizer.transform([query])
        sims = cosine_similarity(q_vec, self._matrix)[0]
        query_words = set(_tokenizer(query))
        overlap = []
        for faq in self.faqs:
            q_words = set(_tokenizer(faq["question"]))
            score = len(query_words & q_words) / max(len(query_words), 1)
            overlap.append(score)
        return 0.75 * sims + 0.25 * np.array(overlap)

    def answer_faq(self, question, topk=3):
        if not self.faqs or self._matrix is None:
            return {"matches": [], "best": None}
        scores = self._score(question)
        order = scores.argsort()[::-1][:topk]
        matches = []
        for idx in order:
            score = float(scores[idx])
            if score <= 0.01:
                continue
            faq = self.faqs[idx]
            matches.append({
                **faq,
                "score": round(score, 4),
            })
        best = matches[0] if matches else None
        return {"matches": matches, "best": best}

    def answer_knowledge(self, question, topk=3):
        if not self._knowledge_sentences or self._knowledge_matrix is None:
            return {"matches": [], "best": None}
        q_vec = self._knowledge_vectorizer.transform([question])
        sims = cosine_similarity(q_vec, self._knowledge_matrix)[0]
        order = sims.argsort()[::-1][:topk]
        matches = []
        for idx in order:
            score = float(sims[idx])
            if score <= 0.01:
                continue
            item = self._knowledge_sentences[idx]
            matches.append({
                "sentence": item["sentence"],
                "passage": item["passage"],
                "score": round(score, 4),
            })
        best = matches[0] if matches else None
        return {"matches": matches, "best": best}

    def add_faq(self, category, question, answer, source, keywords):
        new_id = max([f["id"] for f in self.faqs], default=0) + 1
        self.faqs.append({
            "id": new_id,
            "category": category,
            "question": question,
            "answer": answer,
            "source": source,
            "keywords": keywords,
        })
        self._write_faqs()
        self.reload()
        return new_id

    def delete_faq(self, faq_id):
        before = len(self.faqs)
        self.faqs = [f for f in self.faqs if f["id"] != faq_id]
        if len(self.faqs) == before:
            return False
        self._write_faqs()
        self.reload()
        return True

    def _write_faqs(self):
        with FAQ_FILE.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["id", "category", "question", "answer", "source", "keywords"])
            for faq in self.faqs:
                writer.writerow([
                    faq["id"], faq["category"], faq["question"], faq["answer"],
                    faq["source"], faq["keywords"],
                ])
