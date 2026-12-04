# -*- coding: utf-8 -*-
"""FastAPI backend for the Smart Ticket & QA System."""

import csv
import hashlib
import io
import json
import math
import secrets
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .nlp import (
    QAService,
    TicketClassifier,
    clean_text,
    extract_entities,
    extract_keywords,
    get_text_stats,
    tokenize,
)
from .nlp.classify import DATA_DIR, model_status, train_model

ROOT = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "static"
TICKETS_FILE = DATA_DIR / "tickets.csv"
USERS_FILE = DATA_DIR / "users.json"

STATUS_LIST = ["待处理", "处理中", "已解决"]
PRIORITY_LIST = ["普通", "紧急"]
PRIORITY_RULES = {
    "咨询": 0.15,
    "投诉": 0.9,
    "报修": 0.7,
    "售后": 0.45,
    "建议": 0.1,
    "催单": 0.85,
}
URGENT_WORDS = ["加急", "紧急", "很急", "急用", "尽快", "马上", "立刻", "今天", "明天", "投诉", "差评", "迟迟"]
DEPARTMENT_MAP = {
    "咨询": "产品咨询部",
    "投诉": "客户投诉部",
    "报修": "售后维修部",
    "售后": "售后维修部",
    "建议": "产品咨询部",
    "催单": "物流服务部",
}
AGENT_REGISTER_KEY = "LINGXI2026"
ADMIN_REGISTER_KEY = "ADMIN2026"
AGENT_CATEGORIES = ["咨询", "投诉", "报修", "售后", "建议", "催单"]
TICKET_FIELDS = [
    "id", "text", "category", "sentiment", "source", "created_at",
    "resolved", "created_by", "status", "priority", "assignee",
    "replies", "updated_at", "rating", "department",
]

app = FastAPI(title="智能工单客服问答系统")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

qa_service = QAService()
_classifiers = {}
_sessions = {}


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000
    ).hex()


def load_users():
    if not USERS_FILE.exists():
        return []
    return json.loads(USERS_FILE.read_text(encoding="utf-8"))


def save_users(users):
    USERS_FILE.write_text(json.dumps(users, ensure_ascii=False, indent=2), encoding="utf-8")


def find_user(username):
    username = (username or "").strip().lower()
    for user in load_users():
        if user["username"].lower() == username:
            return user
    return None


def ensure_security_fields(user):
    if user.get("security_question") and user.get("security_answer"):
        return
    user["security_question"] = "我的宠物名字是？"
    user["security_answer"] = "小花"
    users = load_users()
    for item in users:
        if item["username"].lower() == user["username"].lower():
            item.update(user)
            break
    save_users(users)


SEED_USERS = [
    {"username": "admin", "password": "123456", "role": "admin", "name": "系统管理员", "category": ""},
    {"username": "customer1", "password": "123456", "role": "customer", "name": "客户小王", "category": ""},
    {"username": "agent1", "password": "123456", "role": "agent", "name": "客服小李", "category": "咨询"},
    {"username": "agent2", "password": "123456", "role": "agent", "name": "客服王芳", "category": "投诉"},
    {"username": "agent3", "password": "123456", "role": "agent", "name": "客服陈伟", "category": "报修"},
    {"username": "agent4", "password": "123456", "role": "agent", "name": "客服刘敏", "category": "售后"},
    {"username": "agent5", "password": "123456", "role": "agent", "name": "客服赵静", "category": "建议"},
    {"username": "agent6", "password": "123456", "role": "agent", "name": "客服孙强", "category": "催单"},
]


def ensure_users():
    users = load_users() if USERS_FILE.exists() else []
    existing = {user["username"].lower(): user for user in users}
    changed = False
    for seed in SEED_USERS:
        user = existing.get(seed["username"].lower())
        if not user:
            salt = secrets.token_hex(8)
            user = {
                "username": seed["username"],
                "salt": salt,
                "password": hash_password(seed["password"], salt),
                "role": seed["role"],
                "name": seed["name"],
                "category": seed["category"],
                "security_question": "我的宠物名字是？",
                "security_answer": "小花",
            }
            users.append(user)
            changed = True
        else:
            if "category" not in user:
                user["category"] = seed.get("category", "")
                changed = True
            if "security_question" not in user:
                user["security_question"] = "我的宠物名字是？"
                user["security_answer"] = "小花"
                changed = True
    for user in users:
        if "category" not in user:
            user["category"] = ""
            changed = True
    if changed:
        save_users(users)


ensure_users()


class AnalyzeRequest(BaseModel):
    text: str
    model: str = "textcnn"


class QARequest(BaseModel):
    question: str


class FAQRequest(BaseModel):
    category: str
    question: str
    answer: str
    source: str = "人工维护"
    keywords: str = ""


class TicketRequest(BaseModel):
    text: str
    category: str = "咨询"
    sentiment: str = "中性"
    source: str = "在线客服"
    created_at: str = ""
    resolved: str = "否"
    created_by: str = ""
    priority: str = ""
    department: str = ""


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    password: str
    name: str
    security_question: str
    security_answer: str
    role: str = "customer"
    agent_key: str = ""
    category: str = ""


class SecurityQuestionRequest(BaseModel):
    username: str


class ResetPasswordRequest(BaseModel):
    username: str
    security_question: str
    security_answer: str
    new_password: str


class CustomerTicketRequest(BaseModel):
    text: str


class ReplyRequest(BaseModel):
    content: str


class StatusRequest(BaseModel):
    status: str
    priority: str = ""
    assignee: str = ""


class RatingRequest(BaseModel):
    rating: int


class TrainRequest(BaseModel):
    model: str = "textcnn"
    epochs: int = 30


def get_classifier(model_name):
    if model_name not in _classifiers:
        _classifiers[model_name] = TicketClassifier(model_name)
    return _classifiers[model_name]


def get_current_user(authorization: str = Header(default="")):
    token = authorization.removeprefix("Bearer ").strip()
    username = _sessions.get(token)
    if not username:
        raise HTTPException(status_code=401, detail="请先登录")
    user = find_user(username)
    if not user:
        raise HTTPException(status_code=401, detail="账号不存在")
    return user


def require_agent(user: dict = Depends(get_current_user)):
    if user.get("role") not in ("agent", "admin"):
        raise HTTPException(status_code=403, detail="该功能仅客服或管理员可用")
    return user


def require_admin(user: dict = Depends(get_current_user)):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="该功能仅管理员可用")
    return user


def ensure_agent_category(user, row):
    if user.get("role") == "agent" and user.get("category") and row.get("category") != user.get("category"):
        raise HTTPException(status_code=403, detail="该工单不属于你负责的分类")


def public_user(user):
    return {
        "username": user["username"],
        "role": user["role"],
        "name": user["name"],
        "category": user.get("category", ""),
    }


def read_tickets():
    rows = []
    if TICKETS_FILE.exists():
        with TICKETS_FILE.open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                row.setdefault("created_by", "")
                row.setdefault("status", "已解决" if row.get("resolved") == "是" else "待处理")
                row.setdefault("priority", "普通")
                row.setdefault("assignee", "")
                row.setdefault("replies", "[]")
                row.setdefault("updated_at", row.get("created_at", ""))
                row.setdefault("rating", "")
                row.setdefault("department", auto_department(row.get("category", "")))
                rows.append(row)
    return rows


def write_tickets(rows):
    with TICKETS_FILE.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=TICKET_FIELDS)
        writer.writeheader()
        for row in rows:
            row.setdefault("created_by", "")
            row.setdefault("status", "已解决" if row.get("resolved") == "是" else "待处理")
            row.setdefault("priority", "普通")
            row.setdefault("assignee", "")
            row.setdefault("replies", "[]")
            row.setdefault("updated_at", row.get("created_at", ""))
            row.setdefault("rating", "")
            row.setdefault("department", auto_department(row.get("category", "")))
            row["resolved"] = "是" if row.get("status") == "已解决" else "否"
            writer.writerow(row)


def parse_replies(row):
    try:
        value = row.get("replies", "[]") or "[]"
        return json.loads(value)
    except (TypeError, ValueError):
        return []


def find_ticket(ticket_id):
    for row in read_tickets():
        if int(row.get("id", 0)) == ticket_id:
            return row
    return None


def update_ticket(ticket_id, updater):
    rows = read_tickets()
    for row in rows:
        if int(row.get("id", 0)) == ticket_id:
            updater(row)
            write_tickets(rows)
            return row
    return None


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def auto_priority(category, text=""):
    score = PRIORITY_RULES.get(category, 0.2)
    if any(word in (text or "") for word in URGENT_WORDS):
        score = max(score, 0.75)
    return "紧急" if score >= 0.7 else "普通"


def auto_department(category):
    return DEPARTMENT_MAP.get(category, "客户服务部")


def suggested_reply(category, text):
    replies = {
        "咨询": "您好，已收到您的咨询。我们正在为您查询相关信息，稍后会给出准确答复，请您稍候。",
        "投诉": "非常抱歉给您带来不好的体验。您的投诉已记录并升级给专员处理，我们会尽快联系您核实并给出解决方案。",
        "报修": "已为您生成报修工单，我们会尽快安排工程师与您联系上门时间，请您保持电话畅通。",
        "售后": "您的售后申请已受理。我们会按流程为您处理退换货或退款，处理进度可在订单详情中查看。",
        "建议": "感谢您的宝贵建议。我们已将您的意见提交给产品团队，后续优化时会重点评估。",
        "催单": "已为您标记加急催单，我们会立即跟进仓库和物流，尽快给您反馈最新进度。",
    }
    return replies.get(category, "您好，您的工单已受理，我们会尽快为您处理。")


def sentiment_lexicon(text):
    positive = {"满意", "感谢", "方便", "好用", "不错", "优秀", "喜欢", "推荐", "快捷", "清晰", "顺利"}
    negative = {
        "差", "坏", "问题", "投诉", "失望", "糟糕", "崩溃", "故障", "漏水", "慢",
        "态度差", "虚假", "差评", "没人", "太差", "不行", "催", "急", "加急",
        "急用", "没发货", "没收到", "延迟", "黑屏", "裂痕", "噪音", "断网",
    }
    pos = sum(text.count(w) for w in positive)
    neg = sum(text.count(w) for w in negative)
    score = pos - neg
    if score > 0:
        label = "正面"
    elif score < 0:
        label = "负面"
    else:
        label = "中性"
    return {"label": label, "score": score}


def analyze_text(text, model_name="textcnn"):
    raw = text.strip()
    if not raw:
        raise HTTPException(status_code=400, detail="请输入待分析的文本")
    classifier = get_classifier(model_name)
    cleaned = clean_text(raw)
    classification = classifier.predict(raw)
    return {
        "raw": raw,
        "cleaned": cleaned,
        "tokens": tokenize(cleaned),
        "keywords": extract_keywords(cleaned, topk=8),
        "entities": extract_entities(raw),
        "classification": classification,
        "priority": auto_priority(classification["label"], raw),
        "department": auto_department(classification["label"]),
        "sentiment": sentiment_lexicon(raw),
        "stats": get_text_stats(raw),
        "suggested_reply": suggested_reply(classification["label"], raw),
        "model": model_name,
    }


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/auth/login")
def api_login(req: LoginRequest):
    user = find_user(req.username)
    if not user or user["password"] != hash_password(req.password, user["salt"]):
        raise HTTPException(status_code=401, detail="账号或密码错误")
    token = secrets.token_urlsafe(32)
    _sessions[token] = user["username"]
    return {"token": token, "user": public_user(user)}


@app.post("/api/auth/register")
def api_register(req: RegisterRequest):
    username = req.username.strip().lower()
    role = req.role if req.role in ("customer", "agent", "admin") else "customer"
    if not username or not req.password or not req.name.strip():
        raise HTTPException(status_code=400, detail="请填写完整注册信息")
    if len(username) < 3 or len(username) > 20:
        raise HTTPException(status_code=400, detail="账号长度需在 3-20 个字符之间")
    if len(req.password) < 6:
        raise HTTPException(status_code=400, detail="密码长度至少 6 位")
    if not req.security_question.strip() or not req.security_answer.strip():
        raise HTTPException(status_code=400, detail="请设置密保问题与答案")
    if role == "agent" and req.agent_key.strip() != AGENT_REGISTER_KEY:
        raise HTTPException(status_code=400, detail="客服注册密钥错误，无法注册客服账号")
    if role == "agent" and req.category not in AGENT_CATEGORIES:
        raise HTTPException(status_code=400, detail="客服注册必须选择负责的工单分类")
    if role == "admin" and req.agent_key.strip() != ADMIN_REGISTER_KEY:
        raise HTTPException(status_code=400, detail="管理员注册密钥错误，无法注册管理员账号")
    if find_user(username):
        raise HTTPException(status_code=400, detail="账号已存在")
    salt = secrets.token_hex(8)
    user = {
        "username": username,
        "salt": salt,
        "password": hash_password(req.password, salt),
        "role": role,
        "category": req.category if role == "agent" else "",
        "name": req.name.strip(),
        "security_question": req.security_question.strip(),
        "security_answer": req.security_answer.strip(),
    }
    users = load_users()
    users.append(user)
    save_users(users)
    token = secrets.token_urlsafe(32)
    _sessions[token] = username
    return {"token": token, "user": public_user(user)}


@app.post("/api/auth/security_question")
def api_security_question(req: SecurityQuestionRequest):
    user = find_user(req.username)
    if not user:
        raise HTTPException(status_code=404, detail="账号不存在")
    ensure_security_fields(user)
    return {
        "username": user["username"],
        "security_question": user.get("security_question", "我的宠物名字是？"),
    }


@app.post("/api/auth/reset")
def api_reset_password(req: ResetPasswordRequest):
    user = find_user(req.username)
    if not user:
        raise HTTPException(status_code=404, detail="账号不存在")
    question = (req.security_question or "").strip()
    answer = (req.security_answer or "").strip().lower()
    stored_answer = (user.get("security_answer") or "").strip().lower()
    if question != (user.get("security_question") or "").strip() or answer != stored_answer:
        raise HTTPException(status_code=400, detail="密保问题或答案不正确")
    if len(req.new_password) < 6:
        raise HTTPException(status_code=400, detail="新密码长度至少 6 位")
    user["salt"] = secrets.token_hex(8)
    user["password"] = hash_password(req.new_password, user["salt"])
    users = load_users()
    for item in users:
        if item["username"].lower() == user["username"].lower():
            item.update(user)
            break
    save_users(users)
    return {"ok": True}


@app.post("/api/auth/logout")
def api_logout(authorization: str = Header(default="")):
    token = authorization.removeprefix("Bearer ").strip()
    _sessions.pop(token, None)
    return {"ok": True}


@app.get("/api/auth/me")
def api_me(user: dict = Depends(get_current_user)):
    return {"user": public_user(user)}


@app.post("/api/analyze")
def api_analyze(req: AnalyzeRequest, user: dict = Depends(require_admin)):
    return analyze_text(req.text, req.model)


@app.post("/api/analyze_batch")
def api_analyze_batch(file: UploadFile = File(...), user: dict = Depends(require_admin)):
    content = file.file.read()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="请上传 UTF-8 编码的 CSV 文件")
    reader = csv.DictReader(io.StringIO(text))
    if "text" not in (reader.fieldnames or []):
        raise HTTPException(status_code=400, detail="CSV 必须包含 text 列")
    results = []
    for row in reader:
        body = row.get("text", "").strip()
        if not body:
            continue
        result = analyze_text(body, "textcnn")
        result["row"] = row
        results.append(result)
    summary = Counter(r["classification"]["label"] for r in results)
    return {
        "total": len(results),
        "summary": dict(summary),
        "results": results,
    }


@app.post("/api/qa")
def api_qa(req: QARequest, user: dict = Depends(get_current_user)):
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="请输入问题")
    faq = qa_service.answer_faq(question)
    knowledge = qa_service.answer_knowledge(question)
    faq_best = faq.get("best")
    knowledge_best = knowledge.get("best")
    faq_score = faq_best.get("score", 0) if faq_best else 0
    knowledge_score = knowledge_best.get("score", 0) if knowledge_best else 0
    answered = (faq_best is not None and faq_score >= 0.55) or (
        knowledge_best is not None and knowledge_score >= 0.40
    )
    return {
        "question": question,
        "faq": faq,
        "knowledge": knowledge,
        "answered": answered,
        "answer_source": "知识库" if knowledge_score >= faq_score else "FAQ",
    }


@app.get("/api/dashboard")
def api_dashboard(scope: str = "all", user: dict = Depends(require_agent)):
    rows = read_tickets()
    category = user.get("category", "")
    if scope == "mine" and category and user.get("role") == "agent":
        rows = [r for r in rows if r.get("category") == category]
    category_counter = Counter(r.get("category", "未知") for r in rows)
    sentiment_counter = Counter(r.get("sentiment", "中性") for r in rows)
    source_counter = Counter(r.get("source", "在线客服") for r in rows)
    resolved = sum(1 for r in rows if r.get("resolved") == "是")
    date_counter = Counter(r.get("created_at", "2026-08-01")[:10] for r in rows)
    dates = sorted(date_counter)
    ratings = []
    for r in rows:
        if r.get("rating"):
            try:
                ratings.append(int(r["rating"]))
            except ValueError:
                pass
    rating_counts = dict(sorted(Counter(ratings).items()))
    rating_avg = round(sum(ratings) / len(ratings), 2) if ratings else None

    token_counter = Counter()
    for r in rows:
        token_counter.update(tokenize(r.get("text", "")))
    top_keywords = [{"name": w, "value": c} for w, c in token_counter.most_common(15)]

    recent = sorted(rows, key=lambda r: int(r.get("id", 0)), reverse=True)[:8]
    scope_label = f"{category}工单" if scope == "mine" and category else "全量工单"
    return {
        "scope_label": scope_label,
        "total": len(rows),
        "resolved": resolved,
        "unresolved": len(rows) - resolved,
        "categories": [{"name": k, "value": v} for k, v in category_counter.items()],
        "sentiments": [{"name": k, "value": v} for k, v in sentiment_counter.items()],
        "sources": [{"name": k, "value": v} for k, v in source_counter.items()],
        "trend": {
            "dates": dates,
            "values": [date_counter[d] for d in dates],
        },
        "top_keywords": top_keywords,
        "rating_avg": rating_avg,
        "rating_counts": rating_counts,
        "rated_count": len(ratings),
        "recent": recent,
    }


@app.get("/api/tickets")
def api_tickets(page: int = 1, page_size: int = 10, q: str = "", scope: str = "all",
                user: dict = Depends(require_agent)):
    rows = read_tickets()
    query = q.strip().lower()
    if query:
        rows = [r for r in rows if query in r.get("text", "").lower()]
    category = user.get("category", "")
    if scope == "mine" and category:
        rows = [r for r in rows if r.get("category") == category]
    if scope != "mine" and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可查看全量工单")
    total = len(rows)
    page_size = max(1, min(page_size, 100))
    pages = max(1, math.ceil(total / page_size)) if total else 1
    page = max(1, min(page, pages))
    rows = sorted(rows, key=lambda r: int(r.get("id", 0)), reverse=True)
    start = (page - 1) * page_size
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": pages,
        "tickets": rows[start:start + page_size],
    }


@app.post("/api/tickets")
def api_add_ticket(req: TicketRequest, user: dict = Depends(require_admin)):
    rows = read_tickets()
    new_id = max([int(r.get("id", 0)) for r in rows], default=0) + 1
    created_at = req.created_at or "2026-08-28"
    category = req.category
    priority = req.priority or auto_priority(category, req.text)
    rows.append({
        "id": new_id,
        "text": req.text.strip(),
        "category": req.category,
        "sentiment": req.sentiment,
        "source": req.source,
        "created_at": created_at,
        "resolved": req.resolved,
        "created_by": req.created_by or user["username"],
        "status": "已解决" if req.resolved == "是" else "待处理",
        "priority": priority,
        "assignee": "",
        "replies": "[]",
        "updated_at": now_str(),
        "rating": "",
        "department": req.department or auto_department(category),
    })
    write_tickets(rows)
    return {"id": new_id, "ok": True}


@app.delete("/api/tickets/{ticket_id}")
def api_delete_ticket(ticket_id: int, user: dict = Depends(require_admin)):
    rows = read_tickets()
    remaining = [r for r in rows if int(r.get("id", 0)) != ticket_id]
    if len(remaining) == len(rows):
        raise HTTPException(status_code=404, detail="工单不存在")
    write_tickets(remaining)
    return {"ok": True, "id": ticket_id}


@app.get("/api/users/agents")
def api_agents(user: dict = Depends(require_admin)):
    agents = [
        {"username": u["username"], "name": u["name"], "category": u.get("category", "")}
        for u in load_users() if u.get("role") == "agent"
    ]
    return {"agents": agents}


@app.get("/api/tickets/export")
def api_tickets_export(q: str = "", user: dict = Depends(require_admin)):
    rows = read_tickets()
    query = q.strip().lower()
    if query:
        rows = [r for r in rows if query in r.get("text", "").lower()]
    rows = sorted(rows, key=lambda r: int(r.get("id", 0)), reverse=True)
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=TICKET_FIELDS, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({field: row.get(field, "") for field in TICKET_FIELDS})
    filename = "tickets_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".csv"
    return Response(
        output.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/tickets/import")
def api_tickets_import(file: UploadFile = File(...), user: dict = Depends(require_admin)):
    content = file.file.read()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="请上传 UTF-8 编码的 CSV 文件")
    reader = csv.DictReader(io.StringIO(text))
    if "text" not in (reader.fieldnames or []) and "内容" not in (reader.fieldnames or []):
        raise HTTPException(status_code=400, detail="CSV 必须包含 text 或 内容 列")
    rows = read_tickets()
    imported = 0
    summary = Counter()
    for row in reader:
        body = (row.get("text") or row.get("内容") or "").strip()
        if not body:
            continue
        new_id = max([int(r.get("id", 0)) for r in rows], default=0) + 1
        category = (row.get("category") or "").strip()
        if not category:
            result = analyze_text(body, "textcnn")
            category = result["classification"]["label"]
            sentiment = result["sentiment"]["label"]
        else:
            sentiment = (row.get("sentiment") or "").strip() or "中性"
        priority = (row.get("priority") or "").strip() or auto_priority(category, body)
        department = (row.get("department") or "").strip() or auto_department(category)
        status = (row.get("status") or "").strip() or "待处理"
        created_at = (row.get("created_at") or "").strip() or "2026-08-28"
        source = (row.get("source") or "").strip() or "CSV导入"
        rows.append({
            "id": new_id,
            "text": body,
            "category": category,
            "sentiment": sentiment,
            "source": source,
            "created_at": created_at,
            "resolved": "是" if status == "已解决" else "否",
            "created_by": user["username"],
            "status": status if status in STATUS_LIST else "待处理",
            "priority": priority if priority in PRIORITY_LIST else "普通",
            "assignee": (row.get("assignee") or "").strip(),
            "replies": "[]",
            "updated_at": now_str(),
            "rating": (row.get("rating") or "").strip(),
            "department": department,
        })
        summary[category] += 1
        imported += 1
    if imported:
        write_tickets(rows)
    return {"ok": True, "imported": imported, "summary": dict(summary)}


@app.get("/api/tickets/{ticket_id}")
def api_ticket_detail(ticket_id: int, user: dict = Depends(require_agent)):
    row = find_ticket(ticket_id)
    if not row:
        raise HTTPException(status_code=404, detail="工单不存在")
    ensure_agent_category(user, row)
    row["replies"] = parse_replies(row)
    return row


@app.get("/api/tickets/{ticket_id}/ai_suggestion")
def api_ai_suggestion(ticket_id: int, user: dict = Depends(require_agent)):
    row = find_ticket(ticket_id)
    if not row:
        raise HTTPException(status_code=404, detail="工单不存在")
    ensure_agent_category(user, row)
    result = analyze_text(row["text"], "textcnn")
    knowledge = qa_service.answer_knowledge(row["text"], topk=2)
    history = qa_service.search_solutions(row["text"], topk=3)
    faq = qa_service.answer_faq(row["text"], topk=1)
    lines = []
    lines.append(f"建议类别：{result['classification']['label']}（置信度 {round(result['classification']['confidence'] * 100, 1)}%）")
    lines.append(f"建议优先级：{result['priority']}")
    lines.append(f"建议部门：{result['department']}")
    if history.get("best"):
        history_best = history["best"]
        if history_best.get("resolution"):
            lines.append(f"历史参考：{history_best['resolution']}")
        else:
            lines.append(f"历史参考：{history_best['passage']}")
    if knowledge.get("best"):
        lines.append(f"知识库依据：{knowledge['best']['sentence']}")
    if faq.get("best"):
        lines.append(f"FAQ 答案：{faq['best']['answer']}")
    if not history.get("best") and not knowledge.get("best") and not faq.get("best"):
        lines.append("暂未检索到强相关历史方案，建议转人工核实。")
    suggestion = "\n".join(lines)
    return {
        "ticket_id": ticket_id,
        "analysis": {
            "category": result["classification"]["label"],
            "confidence": result["classification"]["confidence"],
            "priority": result["priority"],
            "department": result["department"],
        },
        "rag": {
            "history": history,
            "knowledge": knowledge,
            "faq": faq,
        },
        "suggestion": suggestion,
        "reply_template": suggested_reply(result["classification"]["label"], row["text"]),
    }


@app.post("/api/tickets/{ticket_id}/reply")
def api_ticket_reply(ticket_id: int, req: ReplyRequest, user: dict = Depends(require_agent)):
    content = req.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="回复内容不能为空")
    current = find_ticket(ticket_id)
    if not current:
        raise HTTPException(status_code=404, detail="工单不存在")
    ensure_agent_category(user, current)
    def update(row):
        replies = parse_replies(row)
        replies.append({
            "author": user["name"],
            "role": "agent",
            "content": content,
            "time": now_str(),
        })
        row["replies"] = json.dumps(replies, ensure_ascii=False)
        if row.get("status") == "待处理":
            row["status"] = "处理中"
        row["updated_at"] = now_str()
    row = update_ticket(ticket_id, update)
    if not row:
        raise HTTPException(status_code=404, detail="工单不存在")
    return {"ok": True, "replies": parse_replies(row)}


@app.post("/api/tickets/{ticket_id}/status")
def api_ticket_status(ticket_id: int, req: StatusRequest, user: dict = Depends(require_agent)):
    if req.status not in STATUS_LIST:
        raise HTTPException(status_code=400, detail="无效的工单状态")
    if req.priority and req.priority not in PRIORITY_LIST:
        raise HTTPException(status_code=400, detail="无效的优先级")
    current = find_ticket(ticket_id)
    if not current:
        raise HTTPException(status_code=404, detail="工单不存在")
    ensure_agent_category(user, current)
    def update(row):
        row["status"] = req.status
        row["resolved"] = "是" if req.status == "已解决" else "否"
        if req.priority:
            row["priority"] = req.priority
        if req.assignee:
            row["assignee"] = req.assignee
        row["updated_at"] = now_str()
    row = update_ticket(ticket_id, update)
    if not row:
        raise HTTPException(status_code=404, detail="工单不存在")
    return {"ok": True, "ticket": row}


@app.post("/api/customer/tickets")
def api_customer_submit(req: CustomerTicketRequest, user: dict = Depends(get_current_user)):
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="请输入工单内容")
    result = analyze_text(text, "textcnn")
    rows = read_tickets()
    new_id = max([int(r.get("id", 0)) for r in rows], default=0) + 1
    rows.append({
        "id": new_id,
        "text": text,
        "category": result["classification"]["label"],
        "sentiment": result["sentiment"]["label"],
        "source": "客户自助",
        "created_at": "2026-08-28",
        "resolved": "否",
        "created_by": user["username"],
        "status": "待处理",
        "priority": result["priority"],
        "assignee": "",
        "replies": "[]",
        "updated_at": now_str(),
        "rating": "",
        "department": auto_department(result["classification"]["label"]),
    })
    write_tickets(rows)
    return {
        "id": new_id,
        "category": result["classification"]["label"],
        "sentiment": result["sentiment"]["label"],
        "confidence": result["classification"]["confidence"],
        "priority": result["priority"],
        "department": result["department"],
        "message": "工单已提交，系统已自动识别工单类别。",
    }


@app.get("/api/my/tickets")
def api_my_tickets(user: dict = Depends(get_current_user)):
    rows = [r for r in read_tickets() if r.get("created_by") == user["username"]]
    rows = sorted(rows, key=lambda r: int(r.get("id", 0)), reverse=True)
    return {"total": len(rows), "tickets": rows}


@app.get("/api/my/tickets/{ticket_id}")
def api_my_ticket_detail(ticket_id: int, user: dict = Depends(get_current_user)):
    row = find_ticket(ticket_id)
    if not row:
        raise HTTPException(status_code=404, detail="工单不存在")
    if row.get("created_by") != user["username"]:
        raise HTTPException(status_code=403, detail="无权查看该工单")
    row["replies"] = parse_replies(row)
    return row


@app.post("/api/my/tickets/{ticket_id}/reply")
def api_my_ticket_reply(ticket_id: int, req: ReplyRequest, user: dict = Depends(get_current_user)):
    content = req.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="回复内容不能为空")
    row = find_ticket(ticket_id)
    if not row:
        raise HTTPException(status_code=404, detail="工单不存在")
    if row.get("created_by") != user["username"]:
        raise HTTPException(status_code=403, detail="无权操作该工单")
    def update(row):
        replies = parse_replies(row)
        replies.append({
            "author": user["name"],
            "role": "customer",
            "content": content,
            "time": now_str(),
        })
        row["replies"] = json.dumps(replies, ensure_ascii=False)
        if row.get("status") == "已解决":
            row["status"] = "处理中"
        row["updated_at"] = now_str()
    update_ticket(ticket_id, update)
    updated = find_ticket(ticket_id)
    return {"ok": True, "replies": parse_replies(updated)}


@app.post("/api/my/tickets/{ticket_id}/rating")
def api_my_ticket_rating(ticket_id: int, req: RatingRequest, user: dict = Depends(get_current_user)):
    if req.rating < 1 or req.rating > 5:
        raise HTTPException(status_code=400, detail="评分需在 1-5 之间")
    row = find_ticket(ticket_id)
    if not row:
        raise HTTPException(status_code=404, detail="工单不存在")
    if row.get("created_by") != user["username"]:
        raise HTTPException(status_code=403, detail="无权操作该工单")
    if row.get("status") != "已解决":
        raise HTTPException(status_code=400, detail="工单尚未解决，暂不能评价")
    def update(target):
        target["rating"] = str(req.rating)
        target["updated_at"] = now_str()
    update_ticket(ticket_id, update)
    return {"ok": True, "rating": req.rating}


@app.get("/api/performance")
def api_performance(scope: str = "all", user: dict = Depends(require_agent)):
    rows = read_tickets()
    category = user.get("category", "")
    if scope == "mine" and category and user.get("role") == "agent":
        rows = [r for r in rows if r.get("category") == category]
    name_map = {u["username"]: u["name"] for u in load_users()}
    stats = {}
    for row in rows:
        replies = parse_replies(row)
        agent_names = [r["author"] for r in replies if r.get("role") == "agent"]
        assignee = row.get("assignee")
        name = name_map.get(assignee, assignee) if assignee else (agent_names[0] if agent_names else None)
        if not name:
            continue
        item = stats.setdefault(name, {"total": 0, "resolved": 0, "open": 0, "rating_sum": 0, "rating_count": 0})
        item["total"] += 1
        if row.get("status") == "已解决":
            item["resolved"] += 1
        else:
            item["open"] += 1
        if row.get("rating"):
            try:
                item["rating_sum"] += int(row["rating"])
                item["rating_count"] += 1
            except ValueError:
                pass
    result = []
    for name, item in stats.items():
        result.append({
            "name": name,
            "total": item["total"],
            "resolved": item["resolved"],
            "open": item["open"],
            "avg_rating": round(item["rating_sum"] / item["rating_count"], 2) if item["rating_count"] else None,
        })
    result.sort(key=lambda x: (-x["total"], -x["resolved"]))
    return {"items": result}


@app.get("/api/faq")
def api_faq(user: dict = Depends(require_admin)):
    return {"faqs": qa_service.faqs}


@app.post("/api/faq")
def api_add_faq(req: FAQRequest, user: dict = Depends(require_admin)):
    qa_service.add_faq(
        category=req.category,
        question=req.question,
        answer=req.answer,
        source=req.source,
        keywords=req.keywords,
    )
    return {"ok": True}


@app.delete("/api/faq/{faq_id}")
def api_delete_faq(faq_id: int, user: dict = Depends(require_admin)):
    return {"ok": qa_service.delete_faq(faq_id)}


@app.get("/api/model/status")
def api_model_status(user: dict = Depends(require_admin)):
    return {"models": model_status()}


@app.post("/api/model/train")
def api_train(req: TrainRequest, user: dict = Depends(require_admin)):
    if req.model not in ("textcnn", "bilstm"):
        raise HTTPException(status_code=400, detail="不支持的模型")
    if req.epochs < 5 or req.epochs > 200:
        raise HTTPException(status_code=400, detail="训练轮次需在 5-200 之间")
    metrics = train_model(req.model, epochs=req.epochs)
    _classifiers.pop(req.model, None)
    return metrics
