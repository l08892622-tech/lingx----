# -*- coding: utf-8 -*-
"""Rule-based named entity and key-info extraction with character offsets."""

import re
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
LEXICON_FILE = DATA_DIR / "lexicon.txt"
PRODUCTS_FILE = DATA_DIR / "products.txt"


def _product_pattern():
    if not PRODUCTS_FILE.exists():
        return None
    words = [w.strip() for w in PRODUCTS_FILE.read_text(encoding="utf-8").splitlines() if w.strip()]
    words = sorted(set(words), key=len, reverse=True)
    return re.compile("|".join(re.escape(w) for w in words))


def _patterns():
    return [
        ("订单号", re.compile(r"(?:订单号|单号)[:：]?\s*([A-Za-z0-9]{6,20})", re.I), 1),
        ("订单号", re.compile(r"([A-Z]{2,4}[-]?\d{6,14})", re.I), 1),
        ("手机号", re.compile(r"(1[3-9]\d{9})"), 1),
        ("邮箱", re.compile(r"([\w.\-]+@[\w\-]+(?:\.[\w\-]+)+)"), 1),
        ("金额", re.compile(r"([￥¥]\s?\d+(?:\.\d+)?|\d+(?:\.\d+)?\s*(?:元|块钱|人民币))"), 1),
        ("日期", re.compile(r"(\d{4}[-/年]\d{1,2}(?:[-/月]\d{1,2}日?)?|\d{1,2}月\d{1,2}日|今天|明天|后天|昨天)"), 1),
        ("时间", re.compile(r"(\d{1,2}[:：]\d{2}|\d{1,2}点(?:半|钟)?)"), 1),
        ("紧急程度", re.compile(r"(加急|紧急|尽快|马上|立刻|很急|急用)"), 1),
    ]


def _merge(entities):
    entities.sort(key=lambda e: (e["start"], -(e["end"] - e["start"])))
    merged = []
    for ent in entities:
        if merged and ent["start"] < merged[-1]["end"]:
            prev = merged[-1]
            if (ent["end"] - ent["start"]) > (prev["end"] - prev["start"]):
                merged[-1] = ent
            continue
        merged.append(ent)
    return merged


def extract_entities(text):
    """Return entities with type, value and character offsets for highlighting."""
    if not text:
        return []
    entities = []
    for label, pattern, group in _patterns():
        for match in pattern.finditer(text):
            start, end = match.span(group)
            value = match.group(group)
            if not value:
                continue
            entities.append({
                "type": label,
                "value": value,
                "start": start,
                "end": end,
            })
    product_pattern = _product_pattern()
    if product_pattern:
        for match in product_pattern.finditer(text):
            start, end = match.span()
            value = match.group()
            entities.append({
                "type": "产品",
                "value": value,
                "start": start,
                "end": end,
            })
    return _merge(entities)
