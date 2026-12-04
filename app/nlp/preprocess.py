# -*- coding: utf-8 -*-
"""Text preprocessing: cleaning, segmentation, stopwords, keyword extraction."""

import re
from pathlib import Path

import jieba
import jieba.analyse

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
LEXICON_FILE = DATA_DIR / "lexicon.txt"
STOPWORDS_FILE = DATA_DIR / "stopwords.txt"

_stopwords = None
_lexicon_loaded = False


def load_stopwords():
    global _stopwords
    if _stopwords is None:
        words = {
            "的", "了", "和", "是", "在", "我", "你", "他", "她", "它", "我们",
            "你们", "他们", "这个", "那个", "有", "就", "都", "也", "很", "吗",
            "呢", "吧", "啊", "哦", "请", "请问", "您好", "你好", "一下", "一个",
            "什么", "怎么", "为什么", "可以", "不能", "没有", "还是", "但是",
            "因为", "所以", "如果", "然后", "非常", "特别", "真的", "已经",
            "有点", "些", "个", "让", "把", "被", "对", "给", "跟", "与", "及",
            "等", "麻烦", "需要", "希望", "想", "要", "能", "会",
        }
        if STOPWORDS_FILE.exists():
            for line in STOPWORDS_FILE.read_text(encoding="utf-8").splitlines():
                word = line.strip()
                if word:
                    words.add(word)
        _stopwords = words
    return _stopwords


def _load_lexicon():
    global _lexicon_loaded
    if _lexicon_loaded:
        return
    if LEXICON_FILE.exists():
        for word in LEXICON_FILE.read_text(encoding="utf-8").splitlines():
            word = word.strip()
            if word:
                jieba.add_word(word)
    _lexicon_loaded = True


def clean_text(text):
    """Normalize raw user input while keeping useful numbers and Chinese text."""
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"https?://\S+|www\.\S+", " ", text)
    text = re.sub(r"[@#]\S+", " ", text)
    text = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9￥¥元月日时分秒%]+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def tokenize(text, remove_stopwords=True):
    """Segment Chinese text with jieba and optionally remove stopwords."""
    _load_lexicon()
    words = [w.strip() for w in jieba.cut(clean_text(text)) if w.strip()]
    if remove_stopwords:
        stopwords = load_stopwords()
        words = [w for w in words if w not in stopwords]
    return words


def extract_keywords(text, topk=8, method="tfidf"):
    """Extract keywords with TF-IDF or TextRank."""
    _load_lexicon()
    if method == "textrank":
        return jieba.analyse.textrank(text, topK=topk, withWeight=False)
    return jieba.analyse.extract_tags(text, topK=topk, withWeight=False)


def get_text_stats(text):
    raw_len = len(text)
    sentences = [s for s in re.split(r"[。！？!?；;]", text) if s.strip()]
    tokens = tokenize(text)
    unique = set(tokens)
    return {
        "char_count": raw_len,
        "sentence_count": max(len(sentences), 1),
        "token_count": len(tokens),
        "unique_token_count": len(unique),
        "avg_token_len": round(len(tokens) / max(len(sentences), 1), 1),
    }
