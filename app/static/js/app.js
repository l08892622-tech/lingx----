(function () {
  "use strict";

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));

  const SAMPLES = [
    "我的订单ORD202688888还没发货，已经三天了，请帮我催一下，很急。",
    "刚买的笔记本电脑开机就黑屏，要求退货并赔偿，太差了。",
    "请问蓝牙耳机的保修期是多久？支持以旧换新吗？",
    "家里空调不制冷了，麻烦尽快安排师傅上门维修。",
    "订单SO202611122需要退款，金额1899元，请尽快处理。",
  ];

  const QUICK_QUESTIONS = [
    "商品支持7天无理由退货吗？",
    "订单什么时候发货？",
    "如何预约上门维修？",
    "退款需要多久到账？",
    "会员积分怎么使用？",
  ];

  const VIEW_TITLES = {
    dashboard: "工作台",
    analyze: "工单分析",
    handling: "工单处理",
    qa: "智能问答",
    "customer-submit": "提交工单",
    "customer-tickets": "我的工单",
    manage: "数据与模型",
  };

  let dashboardData = null;
  let lastMetrics = null;
  let ticketSearchQuery = "";
  let ticketPage = 1;
  const TICKET_PAGE_SIZE = 10;
  let handlingSearchQuery = "";
  let handlingPage = 1;
  const TICKET_STATUSES = ["待处理", "处理中", "已解决"];
  const TICKET_PRIORITIES = ["普通", "紧急"];
  let authToken = localStorage.getItem("auth_token") || "";
  let currentUser = null;
  let regRole = "customer";

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
  }

  function toast(message) {
    let node = $(".toast");
    if (!node) {
      node = document.createElement("div");
      node.className = "toast";
      document.body.appendChild(node);
    }
    node.textContent = message;
    node.classList.add("show");
    clearTimeout(node._timer);
    node._timer = setTimeout(() => node.classList.remove("show"), 2600);
  }

  async function api(path, options) {
    options = options || {};
    options.headers = Object.assign({}, options.headers || {});
    if (authToken) options.headers["Authorization"] = "Bearer " + authToken;
    const resp = await fetch(path, options);
    if (resp.status === 401 && authToken) {
      clearAuth();
      showLogin();
      throw new Error("登录已失效，请重新登录");
    }
    if (!resp.ok) {
      let detail = resp.statusText;
      try {
        const body = await resp.json();
        detail = body.detail || detail;
      } catch (e) { /* ignore */ }
      throw new Error(detail);
    }
    return resp.json();
  }

  function clearAuth() {
    authToken = "";
    currentUser = null;
    localStorage.removeItem("auth_token");
  }

  function showLogin() {
    resetSessionUI();
    document.body.classList.remove("role-agent", "role-customer");
    $("#view-login").classList.add("active");
    $("#view-register").classList.remove("active");
    $("#appShell").style.display = "none";
    $("#loginError").hidden = true;
  }

  function showRegister() {
    $("#view-login").classList.remove("active");
    $("#view-register").classList.add("active");
    $("#appShell").style.display = "none";
    $("#registerError").hidden = true;
  }

  function hideLogin() {
    $("#view-login").classList.remove("active");
    $("#appShell").style.display = "";
  }

  function showLoginError(message) {
    const box = $("#loginError");
    box.textContent = message;
    box.hidden = false;
  }

  function showRegisterError(message) {
    const box = $("#registerError");
    box.textContent = message;
    box.hidden = false;
  }

  function applyUser(user) {
    resetSessionUI();
    currentUser = user;
    document.body.classList.remove("role-agent", "role-customer");
    document.body.classList.add(user.role === "agent" ? "role-agent" : "role-customer");
    const roleLabel = user.role === "agent"
      ? (user.category ? `客服 · ${user.category}` : "客服")
      : user.role === "admin"
        ? "管理员"
        : "客户";
    $("#userName").textContent = `${user.name} · ${roleLabel}`;
    $$(".nav-item").forEach((btn) => {
      const roles = (btn.dataset.roles || "").split(",").filter(Boolean);
      btn.style.display = !roles.length || roles.includes(user.role) ? "" : "none";
    });
    hideLogin();
    switchView(user.role === "customer" ? "qa" : "dashboard");
  }

  function resetSessionUI() {
    const chat = $("#chatBody");
    if (chat) chat.innerHTML = "";
    const quick = $("#quickRow");
    if (quick) delete quick.dataset.ready;
    const myTable = $("#myTicketTable");
    if (myTable) myTable.innerHTML = "";
    const submitResult = $("#customerSubmitResult");
    if (submitResult) submitResult.hidden = true;
    const customerText = $("#customerTicketText");
    if (customerText) customerText.value = "";
    $("#knowledgeCard").innerHTML = "暂无知识库命中";
    $("#knowledgeCard").className = "qa-card empty";
    $("#relatedCard").innerHTML = "暂无相关问题";
    $("#relatedCard").className = "qa-card empty";
  }

  function categoryBadge(label) {
    const colors = {
      "咨询": "teal",
      "投诉": "coral",
      "报修": "amber",
      "售后": "indigo",
      "建议": "plum",
      "催单": "cyan",
    };
    return `<span class="badge ${colors[label] || "gray"}">${escapeHtml(label)}</span>`;
  }

  function sentimentBadge(label) {
    const colors = { "正面": "green", "负面": "coral", "中性": "gray" };
    return `<span class="badge ${colors[label] || "gray"}">${escapeHtml(label)}</span>`;
  }

  function statusBadge(value) {
    return value === "是"
      ? `<span class="badge green">已解决</span>`
      : `<span class="badge amber">处理中</span>`;
  }

  function ticketStatusBadge(status) {
    const colors = { "待处理": "amber", "处理中": "cyan", "已解决": "green" };
    return `<span class="badge ${colors[status] || "gray"}">${escapeHtml(status || "待处理")}</span>`;
  }

  function priorityBadge(priority) {
    return priority === "紧急"
      ? `<span class="badge coral">紧急</span>`
      : `<span class="badge gray">普通</span>`;
  }

  function progressText(status) {
    const map = {
      "待处理": "已收到，等待客服处理",
      "处理中": "客服正在处理中",
      "已解决": "已解决",
    };
    return escapeHtml(map[status] || status || "处理中");
  }

  function highlightEntities(raw, entities) {
    const box = document.createElement("div");
    box.className = "entity-text";
    const sorted = (entities || []).slice().sort((a, b) => a.start - b.start);
    let pos = 0;
    sorted.forEach((ent) => {
      if (ent.start > raw.length) return;
      const start = Math.max(pos, ent.start);
      if (start > pos) box.appendChild(document.createTextNode(raw.slice(pos, start)));
      const mark = document.createElement("mark");
      mark.className = "ent-" + ent.type;
      mark.textContent = raw.slice(start, Math.min(ent.end, raw.length));
      mark.title = ent.type + "：" + ent.value;
      box.appendChild(mark);
      pos = Math.max(pos, ent.end);
    });
    box.appendChild(document.createTextNode(raw.slice(pos)));
    return box;
  }

  function entityLegend() {
    const types = [
      ["订单号", "#e76f51"],
      ["产品", "#0f8f7a"],
      ["金额", "#e0a13d"],
      ["日期/时间", "#5b7bb4"],
      ["手机号/邮箱", "#8d5d9c"],
      ["紧急程度", "#d9822b"],
    ];
    return `<div class="legend-row">${types.map(([name, color]) =>
      `<span class="legend"><i style="background:${color}"></i>${name}</span>`
    ).join("")}</div>`;
  }

  function switchView(view) {
    const agentViews = ["dashboard", "analyze", "handling", "manage"];
    if (currentUser && currentUser.role === "customer" && agentViews.includes(view)) return;
    $$(".view").forEach((v) => v.classList.toggle("active", v.id === "view-" + view));
    $$(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.view === view));
    $("#topbarTitle").textContent = VIEW_TITLES[view] || "";
    $("#sidebar").classList.remove("open");
    if (view === "dashboard") loadDashboard();
    if (view === "analyze") initSamples();
    if (view === "handling") loadHandling();
    if (view === "qa") initQA();
    if (view === "manage") loadManage();
    if (view === "customer-tickets") loadCustomerTickets();
  }

  $$(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  $$("[data-goto]").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.goto));
  });

  $("#menuToggle").addEventListener("click", () => {
    $("#sidebar").classList.toggle("open");
  });

  async function loadDashboard() {
    try {
      const scope = currentUser && currentUser.role === "agent" && currentUser.category ? "mine" : "all";
      const [dashboard, performance] = await Promise.all([
        api("/api/dashboard?scope=" + scope),
        api("/api/performance?scope=" + scope),
      ]);
      dashboardData = dashboard;
      $("#dashboardScope").textContent = dashboard.scope_label === "全量工单"
        ? "全平台工单概览"
        : `当前视图：${dashboard.scope_label}`;
      renderStats(dashboardData);
      renderRecentTable(dashboardData.recent);
      renderPerformance(performance.items);
      drawDashboardCharts();
    } catch (err) {
      toast("看板加载失败：" + err.message);
    }
  }

  function renderPerformance(items) {
    $("#perfSummary").textContent = items.length ? `共 ${items.length} 位客服` : "暂无绩效数据";
    $("#perfTable").innerHTML = items.map((it) => `
      <tr>
        <td>${escapeHtml(it.name)}</td>
        <td>${it.total}</td>
        <td>${it.resolved}</td>
        <td>${it.open}</td>
        <td>${it.avg_rating != null ? it.avg_rating + " 分" : "-"}</td>
      </tr>`).join("") || `<tr><td colspan="5" style="color:var(--muted)">暂无绩效数据，工单分配或回复后自动统计</td></tr>`;
  }

  function renderStats(data) {
    const cards = [
      { label: "工单总数", value: data.total, icon: "total", cls: "teal" },
      { label: "已解决", value: data.resolved, icon: "ok", cls: "green" },
      { label: "处理中", value: data.unresolved, icon: "clock", cls: "coral" },
      { label: "工单类别", value: data.categories.length, icon: "tag", cls: "indigo" },
    ];
    const icons = {
      total: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M8 10h8M8 14h5"/>',
      ok: '<path d="m5 12 4 4 10-10"/><circle cx="12" cy="12" r="9"/>',
      clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/>',
      tag: '<path d="M3 5v5l11 11 5-5L13 5H3Z"/><circle cx="7" cy="9" r="1.5"/>',
    };
    $("#statGrid").innerHTML = cards.map((c) => `
      <div class="stat-card">
        <div class="stat-icon ${c.cls}"><svg viewBox="0 0 24 24" aria-hidden="true">${icons[c.icon]}</svg></div>
        <div>
          <div class="stat-value">${c.value}</div>
          <div class="stat-label">${c.label}</div>
        </div>
      </div>
    `).join("");
  }

  function drawDashboardCharts() {
    if (!dashboardData) return;
    Charts.drawPie($("#categoryPie"), dashboardData.categories, { centerText: "工单数" });
    Charts.drawLine(
      $("#trendLine"),
      dashboardData.trend.dates,
      [{ name: "工单量", values: dashboardData.trend.values }]
    );
    Charts.drawBar(
      $("#sourceBar"),
      dashboardData.sources.map((s) => s.name),
      dashboardData.sources.map((s) => s.value),
      { horizontal: false }
    );
    Charts.drawBar(
      $("#keywordBar"),
      dashboardData.top_keywords.map((k) => k.name),
      dashboardData.top_keywords.map((k) => k.value),
      { horizontal: true }
    );
  }

  function renderRecentTable(rows) {
    $("#recentTable").innerHTML = rows.map((r) => `
      <tr>
        <td>#${escapeHtml(r.id)}</td>
        <td class="cell-main" title="${escapeHtml(r.text)}">${escapeHtml(r.text)}</td>
        <td>${categoryBadge(r.category)}</td>
        <td>${sentimentBadge(r.sentiment)}</td>
        <td>${escapeHtml(r.source)}</td>
        <td>${statusBadge(r.resolved)}</td>
      </tr>
    `).join("");
  }

  function initSamples() {
    if ($("#sampleRow").dataset.ready) return;
    $("#sampleRow").dataset.ready = "1";
    SAMPLES.forEach((text) => {
      const btn = document.createElement("button");
      btn.className = "chip";
      btn.textContent = text.slice(0, 16) + "…";
      btn.title = text;
      btn.addEventListener("click", () => {
        $("#analyzeInput").value = text;
        $("#analyzeBtn").click();
      });
      $("#sampleRow").appendChild(btn);
    });
  }

  $("#analyzeBtn").addEventListener("click", doAnalyze);

  async function doAnalyze() {
    const text = $("#analyzeInput").value.trim();
    if (!text) {
      toast("请输入工单内容");
      return;
    }
    const model = $("#modelSelect").value;
    $("#analyzeBtn").disabled = true;
    $("#analyzeBtn").textContent = "分析中…";
    try {
      const result = await api("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, model }),
      });
      renderResult(result);
    } catch (err) {
      toast("分析失败：" + err.message);
    } finally {
      $("#analyzeBtn").disabled = false;
      $("#analyzeBtn").textContent = "开始分析";
    }
  }

  function renderResult(result) {
    $("#resultEmpty").hidden = true;
    const body = $("#resultBody");
    body.hidden = false;
    const cls = result.classification;
    const conf = Math.round(cls.confidence * 1000) / 10;
    const top3 = cls.top.slice(0, 3);
    const maxTop = Math.max(...top3.map((t) => t.confidence), 0.01);
    const entitiesBox = document.createElement("div");
    entitiesBox.appendChild(highlightEntities(result.raw, result.entities));
    body.innerHTML = "";

    const head = document.createElement("div");
    head.className = "result-head";
    head.innerHTML = `${categoryBadge(cls.label)}
      <div class="result-title">${escapeHtml(cls.label)}工单</div>
      <span class="panel-hint" style="margin-left:auto">模型：${escapeHtml(result.model)}</span>`;
    body.appendChild(head);

    const confRow = document.createElement("div");
    confRow.className = "conf-row";
    confRow.innerHTML = `
      <div class="conf-label"><span>预测置信度</span><span>${conf}%</span></div>
      <div class="conf-bar"><div class="conf-fill" style="width:${conf}%"></div></div>`;
    body.appendChild(confRow);

    const grid = document.createElement("div");
    grid.className = "result-grid";
    grid.innerHTML = `
      <div class="mini-box">
        <h4>关键词提取</h4>
        <div class="kw-row">${(result.keywords || []).map((k) => `<span class="kw">${escapeHtml(k)}</span>`).join("") || "无"}</div>
      </div>
      <div class="mini-box">
        <h4>情感与统计</h4>
        <div style="display:flex;gap:10px;align-items:center;margin-bottom:8px">
          ${sentimentBadge(result.sentiment.label)}
          <span style="font-size:12px;color:var(--muted)">得分 ${result.sentiment.score}</span>
        </div>
        <div style="font-size:12px;color:var(--muted);line-height:1.8">
          字符 ${result.stats.char_count} · 句子 ${result.stats.sentence_count} · 词数 ${result.stats.token_count}
        </div>
      </div>
      <div class="mini-box" style="grid-column:1 / -1">
        <h4>Top 3 类别</h4>
        <div class="top3-row">
          ${top3.map((t) => `
            <div class="top3-item">
              <span class="top3-label">${escapeHtml(t.label)}</span>
              <div class="top3-bar"><div class="top3-fill" style="width:${Math.max(4, t.confidence / maxTop * 100)}%"></div></div>
              <span class="top3-pct">${Math.round(t.confidence * 1000) / 10}%</span>
            </div>`).join("")}
        </div>
      </div>`;
    body.appendChild(grid);

    const entityBlock = document.createElement("div");
    entityBlock.className = "entity-block";
    const title = document.createElement("h4");
    title.textContent = `信息抽取（识别 ${result.entities.length} 个实体）`;
    entityBlock.appendChild(title);
    entityBlock.appendChild(entitiesBox);
    entityBlock.insertAdjacentHTML("beforeend", entityLegend());
    body.appendChild(entityBlock);

    const reply = document.createElement("div");
    reply.className = "reply-box";
    reply.innerHTML = `<h4>建议回复</h4><p>${escapeHtml(result.suggested_reply)}</p>`;
    body.appendChild(reply);
    requestAnimationFrame(() => {
      const panel = document.getElementById("resultPanel");
      if (panel) panel.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  $("#batchFile").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    try {
      toast("正在批量分析…");
      const data = await fetch("/api/analyze_batch", { method: "POST", body: form }).then((r) => r.json());
      if (data.detail) throw new Error(data.detail);
      $("#batchPanel").hidden = false;
      const summary = Object.entries(data.summary).map(([k, v]) => `${k} ${v}`).join(" · ");
      $("#batchSummary").textContent = `共 ${data.total} 条 · ${summary}`;
      $("#batchTable").innerHTML = data.results.map((r) => `
        <tr>
          <td class="cell-main" title="${escapeHtml(r.raw)}">${escapeHtml(r.raw)}</td>
          <td>${categoryBadge(r.classification.label)}</td>
          <td>${Math.round(r.classification.confidence * 1000) / 10}%</td>
          <td>${sentimentBadge(r.sentiment.label)}</td>
          <td>${(r.entities || []).map((e) => `${e.type}:${escapeHtml(e.value)}`).join("<br>") || "-"}</td>
        </tr>`).join("");
      toast("批量分析完成");
    } catch (err) {
      toast("批量分析失败：" + err.message);
    }
    event.target.value = "";
  });

  function initQA() {
    if ($("#quickRow").dataset.ready) return;
    $("#quickRow").dataset.ready = "1";
    QUICK_QUESTIONS.forEach((q) => {
      const btn = document.createElement("button");
      btn.className = "chip";
      btn.textContent = q;
      btn.addEventListener("click", () => {
        $("#qaInput").value = q;
        sendQA();
      });
      $("#quickRow").appendChild(btn);
    });
    appendBot("你好，我是智能客服助手。你可以直接问我退换货、物流、维修等问题。", false);
  }

  function appendUser(text) {
    const node = document.createElement("div");
    node.className = "msg user";
    node.textContent = text;
    $("#chatBody").appendChild(node);
  }

  function appendBot(text, showMeta) {
    const node = document.createElement("div");
    node.className = "msg bot";
    node.innerHTML = `<div class="msg-label">智能助手</div>${escapeHtml(text)}`;
    $("#chatBody").appendChild(node);
    if (showMeta) node.classList.add("has-meta");
  }

  $("#qaSend").addEventListener("click", sendQA);
  $("#qaInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") sendQA();
  });

  async function sendQA() {
    const question = $("#qaInput").value.trim();
    if (!question) return;
    appendUser(question);
    $("#qaInput").value = "";
    $("#chatBody").scrollTop = $("#chatBody").scrollHeight;
    try {
      const data = await api("/api/qa", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      const faq = data.faq.best;
      const knowledge = data.knowledge.best;
      const useFaq = data.answered && data.answer_source === "FAQ" && faq;
      const useKnowledge = data.answered && data.answer_source === "知识库" && knowledge;
      const answer = useFaq
        ? faq.answer
        : useKnowledge
          ? knowledge.sentence
          : "这个问题我暂时处理不了。你可以提交工单，我们会安排人工客服跟进处理。";
      const source = useFaq ? faq.source : useKnowledge ? "知识库检索" : "智能助手";
      const score = useFaq ? faq.score : useKnowledge ? knowledge.score : 0;

      const node = document.createElement("div");
      node.className = "msg bot";
      node.innerHTML = `
        <div class="msg-label">智能助手</div>
        <div>${escapeHtml(answer)}</div>
        <span class="score">匹配度 ${Math.round(score * 1000) / 10}%</span>
        <span class="source">来源：${escapeHtml(source)}</span>
        ${!data.answered && currentUser && currentUser.role === "customer"
          ? `<div class="quick-row" style="margin-top:8px"><button class="chip" id="goSubmitAfterQA">去提交工单</button></div>`
          : ""}`;
      $("#chatBody").appendChild(node);
      if (!data.answered) {
        const submitBtn = node.querySelector("#goSubmitAfterQA");
        if (submitBtn) {
          submitBtn.addEventListener("click", () => {
            $("#customerTicketText").value = question;
            $("#customerSubmitResult").hidden = true;
            switchView("customer-submit");
          });
        }
      }
      $("#chatBody").scrollTop = $("#chatBody").scrollHeight;
      renderQASide(faq, knowledge);
    } catch (err) {
      appendBot("回答失败：" + err.message, true);
    }
  }

  function renderQASide(faq, knowledge) {
    const knowledgeCard = $("#knowledgeCard");
    if (knowledge) {
      knowledgeCard.className = "qa-card";
      knowledgeCard.innerHTML = `
        <strong>${escapeHtml(knowledge.sentence)}</strong>
        <div class="qa-meta">
          <span class="badge teal">匹配 ${Math.round(knowledge.score * 1000) / 10}%</span>
          <span class="badge gray">知识库</span>
        </div>
        <div style="color:var(--muted);font-size:12px;line-height:1.7">${escapeHtml(knowledge.passage)}</div>`;
    } else {
      knowledgeCard.className = "qa-card empty";
      knowledgeCard.innerHTML = "暂无知识库命中";
    }

    const relatedCard = $("#relatedCard");
    const matches = faq ? [faq] : [];
    if (matches.length) {
      relatedCard.className = "qa-card";
      relatedCard.innerHTML = matches.map((m) => `
        <div class="related-item">
          <div class="related-q">${escapeHtml(m.question)}</div>
          <div class="related-s">${escapeHtml(m.source)} · 匹配 ${Math.round(m.score * 1000) / 10}%</div>
        </div>`).join("");
    } else {
      relatedCard.className = "qa-card empty";
      relatedCard.innerHTML = "暂无相关问题";
    }
  }

  $$(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      $$(".tab").forEach((t) => t.classList.toggle("active", t === tab));
      $$(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === "tab-" + tab.dataset.tab));
    });
  });

  async function loadManage() {
    try {
      const [tickets, faq, models] = await Promise.all([
        api("/api/tickets?page=" + ticketPage + "&page_size=" + TICKET_PAGE_SIZE + "&q=" + encodeURIComponent(ticketSearchQuery)),
        api("/api/faq"),
        api("/api/model/status"),
      ]);
      renderTicketTable(tickets);
      renderFaqTable(faq.faqs);
      renderModels(models.models);
    } catch (err) {
      toast("数据加载失败：" + err.message);
    }
  }

  function renderTicketTable(data) {
    ticketPage = data.page;
    $("#ticketCount").textContent = `共 ${data.total} 条，第 ${data.page} / ${data.pages} 页`;
    $("#ticketTable").innerHTML = data.tickets.map((r) => `
      <tr>
        <td>#${escapeHtml(r.id)}</td>
        <td class="cell-main" title="${escapeHtml(r.text)}">${escapeHtml(r.text)}</td>
        <td>${categoryBadge(r.category)}</td>
        <td>${sentimentBadge(r.sentiment)}</td>
        <td>${escapeHtml(r.source)}</td>
        <td>${escapeHtml(r.created_at)}</td>
        <td>${ticketStatusBadge(r.status)}</td>
        <td>
          <button class="secondary-button small" data-detail-id="${r.id}">详情</button>
          <button class="icon-button danger" data-ticket-id="${r.id}" aria-label="删除">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/></svg>
          </button>
        </td>
      </tr>`).join("");
    $$("#ticketTable [data-detail-id]").forEach((btn) => {
      btn.addEventListener("click", () => openAgentTicket(Number(btn.dataset.detailId)));
    });
    $$("#ticketTable [data-ticket-id]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await api("/api/tickets/" + btn.dataset.ticketId, { method: "DELETE" });
          toast("工单已删除");
          loadManage();
        } catch (err) {
          toast("删除失败：" + err.message);
        }
      });
    });
    renderPagination(data);
  }

  function renderPagination(data) {
    const box = $("#ticketPagination");
    const pageNumbers = [];
    const from = Math.max(1, data.page - 2);
    const to = Math.min(data.pages, data.page + 2);
    for (let i = from; i <= to; i++) pageNumbers.push(i);
    box.innerHTML = `
      <span class="page-info">共 ${data.total} 条</span>
      <button class="page-button" data-page="${data.page - 1}" ${data.page <= 1 ? "disabled" : ""}>上一页</button>
      ${pageNumbers.map((p) => `<button class="page-button ${p === data.page ? "active" : ""}" data-page="${p}">${p}</button>`).join("")}
      <button class="page-button" data-page="${data.page + 1}" ${data.page >= data.pages ? "disabled" : ""}>下一页</button>`;
    $$("#ticketPagination .page-button").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (btn.disabled) return;
        ticketPage = Number(btn.dataset.page);
        loadManage();
      });
    });
  }

  async function loadHandling() {
    try {
      const scope = currentUser && currentUser.role === "agent" && currentUser.category ? "mine" : "all";
      const data = await api("/api/tickets?scope=" + scope + "&page=" + handlingPage + "&page_size=" + TICKET_PAGE_SIZE + "&q=" + encodeURIComponent(handlingSearchQuery));
      handlingPage = data.page;
      $("#handlingCount").textContent = `共 ${data.total} 条 · 第 ${data.page} / ${data.pages} 页`;
      $("#handlingTable").innerHTML = data.tickets.map((r) => `
        <tr>
          <td>#${escapeHtml(r.id)}</td>
          <td class="cell-main" title="${escapeHtml(r.text)}">${escapeHtml(r.text)}</td>
          <td>${categoryBadge(r.category)}</td>
          <td>${priorityBadge(r.priority)}</td>
          <td>${escapeHtml(r.department || "客户服务部")}</td>
          <td>${escapeHtml(r.source)}</td>
          <td>${ticketStatusBadge(r.status)}</td>
          <td><button class="secondary-button small" data-handling-id="${r.id}">处理</button></td>
        </tr>`).join("");
      Array.from(document.querySelectorAll("#handlingTable [data-handling-id]")).forEach((btn) => {
        btn.addEventListener("click", () => openAgentTicket(Number(btn.dataset.handlingId)));
      });
      renderHandlingPagination(data);
    } catch (err) {
      toast("工单加载失败：" + err.message);
    }
  }

  function renderHandlingPagination(data) {
    const box = $("#handlingPagination");
    const pages = [];
    const from = Math.max(1, data.page - 2);
    const to = Math.min(data.pages, data.page + 2);
    for (let i = from; i <= to; i++) pages.push(i);
    box.innerHTML = `
      <button class="page-button" data-page="${data.page - 1}" ${data.page <= 1 ? "disabled" : ""}>上一页</button>
      ${pages.map((p) => `<button class="page-button ${p === data.page ? "active" : ""}" data-page="${p}">${p}</button>`).join("")}
      <button class="page-button" data-page="${data.page + 1}" ${data.page >= data.pages ? "disabled" : ""}>下一页</button>`;
    Array.from(box.querySelectorAll(".page-button")).forEach((btn) => {
      btn.addEventListener("click", () => {
        if (btn.disabled) return;
        handlingPage = Number(btn.dataset.page);
        loadHandling();
      });
    });
  }

  $("#handlingSearchBtn").addEventListener("click", () => {
    handlingSearchQuery = $("#handlingSearch").value.trim();
    handlingPage = 1;
    loadHandling();
  });
  $("#handlingSearch").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      handlingSearchQuery = $("#handlingSearch").value.trim();
      handlingPage = 1;
      loadHandling();
    }
  });
  $("#handlingSearchClear").addEventListener("click", () => {
    handlingSearchQuery = "";
    $("#handlingSearch").value = "";
    handlingPage = 1;
    loadHandling();
  });

  function openModal(title, html) {
    $("#modalTitle").textContent = title;
    $("#modalBody").innerHTML = html;
    $("#ticketModal").hidden = false;
  }

  function closeModal() {
    $("#ticketModal").hidden = true;
    $("#modalBody").innerHTML = "";
  }

  $("#modalClose").addEventListener("click", closeModal);
  $("#ticketModal").addEventListener("click", (e) => {
    if (e.target && e.target.id === "ticketModal") closeModal();
  });

  function replyListHtml(replies) {
    if (!replies || !replies.length) {
      return `<div class="reply-item" style="color:var(--muted)">暂无回复记录</div>`;
    }
    return replies.map((r) => `
      <div class="reply-item ${r.role === "agent" ? "agent" : "customer"}">
        <div class="reply-meta">${escapeHtml(r.author)} · ${r.role === "agent" ? "客服" : "客户"} · ${escapeHtml(r.time)}</div>
        <div class="reply-content">${escapeHtml(r.content)}</div>
      </div>`).join("");
  }

  function conversationHtml(replies) {
    if (!replies || !replies.length) {
      return `<div class="reply-item" style="color:var(--muted)">暂无沟通记录</div>`;
    }
    return `<div class="conversation">${replies.map((r) => `
      <div class="conv-row ${r.role === "customer" ? "right" : "left"}">
        <div class="conv-bubble ${r.role}">
          <div class="conv-meta">${escapeHtml(r.author)} · ${r.role === "agent" ? "客服" : "客户"} · ${escapeHtml(r.time)}</div>
          <div class="conv-content">${escapeHtml(r.content)}</div>
        </div>
      </div>`).join("")}</div>`;
  }

  function ticketFieldsHtml(row, conversationMode = false) {
    const rating = row.rating ? row.rating + " 分" : "-";
    return `
      <div class="modal-grid">
        <div class="modal-field"><div class="k">类别</div><div class="v">${categoryBadge(row.category)}</div></div>
        <div class="modal-field"><div class="k">情感</div><div class="v">${sentimentBadge(row.sentiment)}</div></div>
        <div class="modal-field"><div class="k">状态</div><div class="v">${ticketStatusBadge(row.status)}</div></div>
        <div class="modal-field"><div class="k">优先级</div><div class="v">${escapeHtml(row.priority || "普通")}</div></div>
        <div class="modal-field"><div class="k">部门</div><div class="v">${escapeHtml(row.department || "客户服务部")}</div></div>
        <div class="modal-field"><div class="k">来源</div><div class="v">${escapeHtml(row.source)}</div></div>
        <div class="modal-field"><div class="k">创建人</div><div class="v">${escapeHtml(row.created_by || "系统导入")}</div></div>
        <div class="modal-field"><div class="k">提交时间</div><div class="v">${escapeHtml(row.created_at)}</div></div>
        <div class="modal-field"><div class="k">更新时间</div><div class="v">${escapeHtml(row.updated_at || "-")}</div></div>
        <div class="modal-field"><div class="k">满意度</div><div class="v">${rating}</div></div>
      </div>
      <div class="section-title">工单内容</div>
      <div class="ticket-full-text">${escapeHtml(row.text)}</div>
      <div class="section-title">${conversationMode ? "沟通记录" : "回复记录"}</div>
      <div class="${conversationMode ? "" : "reply-list"}">${conversationMode ? conversationHtml(row.replies) : replyListHtml(row.replies)}</div>`;
  }

  function customerTicketHtml(row) {
    return `
      <div class="customer-ticket-info">
        <div><span>工单编号</span><strong>#${escapeHtml(row.id)}</strong></div>
        <div><span>提交时间</span><strong>${escapeHtml(row.created_at)}</strong></div>
        <div><span>处理进度</span><strong>${progressText(row.status)}</strong></div>
      </div>
      <div class="section-title">你的问题</div>
      <div class="ticket-full-text">${escapeHtml(row.text)}</div>
      <div class="section-title">沟通记录</div>
      <div>${conversationHtml(row.replies)}</div>`;
  }

  async function openAgentTicket(id) {
    try {
      const row = await api("/api/tickets/" + id);
      let options = "";
      if (currentUser && currentUser.role === "admin") {
        const agentsResp = await api("/api/users/agents");
        options = agentsResp.agents.map((a) =>
          `<option value="${escapeHtml(a.username)}" ${row.assignee === a.username ? "selected" : ""}>${escapeHtml(a.name)}（${escapeHtml(a.category || "全部")}）</option>`
        ).join("");
      } else if (currentUser && currentUser.role === "agent") {
        options = `<option value="${escapeHtml(currentUser.username)}" selected>${escapeHtml(currentUser.name)}</option>`;
      }
      const html = ticketFieldsHtml(row) + `
        <div id="aiSuggestionPanel"></div>
        <div class="section-title">处理流转</div>
        <div class="modal-actions">
          <select id="ticketStatus" class="select">${TICKET_STATUSES.map((s) => `<option>${s}</option>`).join("")}</select>
          <select id="ticketPriority" class="select">${TICKET_PRIORITIES.map((p) => `<option>${p}</option>`).join("")}</select>
          <select id="ticketAssignee" class="select"><option value="">未分配</option>${options}</select>
          <button class="secondary-button" id="saveTicketStatus">保存</button>
        </div>
        <div class="section-title">回复客户</div>
        <div class="modal-actions">
          <input id="ticketReplyInput" class="text-input" placeholder="输入回复内容">
          <button class="secondary-button" id="sendTicketReply">发送回复</button>
        </div>`;
      openModal("工单 #" + id, html);
      $("#ticketStatus").value = row.status || "待处理";
      $("#ticketPriority").value = row.priority || "普通";
      $("#ticketAssignee").value = row.assignee || "";
      loadAiSuggestion(id);

      $("#saveTicketStatus").addEventListener("click", async () => {
        try {
          await api("/api/tickets/" + id + "/status", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              status: $("#ticketStatus").value,
              priority: $("#ticketPriority").value,
              assignee: $("#ticketAssignee").value,
            }),
          });
          toast("工单状态已更新");
          openAgentTicket(id);
          loadManage();
        } catch (err) {
          toast("保存失败：" + err.message);
        }
      });

      $("#sendTicketReply").addEventListener("click", async () => {
        const content = $("#ticketReplyInput").value.trim();
        if (!content) {
          toast("请输入回复内容");
          return;
        }
        try {
          await api("/api/tickets/" + id + "/reply", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ content }),
          });
          toast("回复已发送");
          openAgentTicket(id);
          loadManage();
        } catch (err) {
          toast("回复失败：" + err.message);
        }
      });
    } catch (err) {
      toast("工单详情加载失败：" + err.message);
    }
  }

  async function loadAiSuggestion(id) {
    const panel = document.querySelector("#aiSuggestionPanel");
    if (!panel) return;
    panel.innerHTML = `<div class="ai-card"><h4>AI 处理建议</h4><div style="color:var(--muted)">正在生成…</div></div>`;
    try {
      const data = await api("/api/tickets/" + id + "/ai_suggestion");
      const steps = [
        "1 用户提交", "2 类型识别", "3 优先级", "4 分配部门",
        "5 RAG检索", "6 生成建议", "7 客服审核", "8 自动回复", "9 状态管理", "10 数据统计",
      ];
      const aiLine = data.rag && data.rag.history && data.rag.history.best
        ? "已检索到历史解决方案"
        : "知识库/FAQ 兜底生成";
      panel.innerHTML = `
        <div class="ai-card">
          <h4>AI 处理建议 · ${escapeHtml(aiLine)} · 本地生成</h4>
          <div class="ai-pipeline">${steps.map((s) => `<span class="ai-step">${escapeHtml(s)}</span>`).join("")}</div>
          <div class="ai-suggestion-text">${escapeHtml(data.suggestion)}</div>
          <div class="ai-actions">
            <button class="secondary-button" id="useAiReply">一键填入回复</button>
          </div>
        </div>`;
      $("#useAiReply").addEventListener("click", () => {
        const input = document.querySelector("#ticketReplyInput");
        if (input) {
          input.value = data.reply_template || "";
          toast("已填入回复草稿，可修改后发送");
        }
      });
    } catch (err) {
      panel.innerHTML = `<div class="ai-card"><h4>AI 处理建议</h4><div style="color:var(--muted)">生成失败：${escapeHtml(err.message)}</div></div>`;
    }
  }

  async function openCustomerTicket(id) {
    try {
      const row = await api("/api/my/tickets/" + id);
      const ratingHtml = row.status === "已解决"
        ? `
          <div class="section-title">服务评价</div>
          <div class="modal-actions">
            <div class="star-row">
              ${[1, 2, 3, 4, 5].map((n) => `<button class="star-btn" data-rating="${n}">${n} 星</button>`).join("")}
            </div>
            <button class="secondary-button" id="submitRating">提交评价</button>
          </div>`
        : "";
      const html = customerTicketHtml(row) + `
        <div class="section-title">发送消息</div>
        <div class="modal-actions">
          <input id="customerReplyInput" class="text-input" placeholder="输入补充内容">
          <button class="secondary-button" id="sendCustomerReply">发送</button>
        </div>
        ${ratingHtml}`;
      openModal("与客服沟通 · 工单 #" + id, html);

      let selectedRating = 0;
      $$("#modalBody .star-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          selectedRating = Number(btn.dataset.rating);
          $$("#modalBody .star-btn").forEach((b) => b.classList.toggle("active", b === btn));
        });
      });

      $("#sendCustomerReply").addEventListener("click", async () => {
        const content = $("#customerReplyInput").value.trim();
        if (!content) {
          toast("请输入回复内容");
          return;
        }
        try {
          await api("/api/my/tickets/" + id + "/reply", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ content }),
          });
          toast("已发送，等待客服处理");
          openCustomerTicket(id);
        } catch (err) {
          toast("发送失败：" + err.message);
        }
      });

      $("#submitRating").addEventListener("click", async () => {
        if (!selectedRating) {
          toast("请选择评分");
          return;
        }
        try {
          await api("/api/my/tickets/" + id + "/rating", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ rating: selectedRating }),
          });
          toast("评价成功，感谢反馈");
          openCustomerTicket(id);
        } catch (err) {
          toast("评价失败：" + err.message);
        }
      });
    } catch (err) {
      toast("工单详情加载失败：" + err.message);
    }
  }

  $("#ticketAdd").addEventListener("click", async () => {
    const text = $("#ticketText").value.trim();
    if (!text) return;
    try {
      await api("/api/tickets", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text,
          category: $("#ticketCategory").value,
          source: $("#ticketSource").value,
          created_at: "2026-08-28",
          resolved: "否",
        }),
      });
      $("#ticketText").value = "";
      toast("工单已添加");
      ticketPage = 1;
      loadManage();
    } catch (err) {
      toast("添加失败：" + err.message);
    }
  });

  $("#ticketSearchBtn").addEventListener("click", () => {
    ticketSearchQuery = $("#ticketSearch").value.trim();
    ticketPage = 1;
    loadManage();
  });

  $("#ticketSearch").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      ticketSearchQuery = $("#ticketSearch").value.trim();
      ticketPage = 1;
      loadManage();
    }
  });

  $("#ticketSearchClear").addEventListener("click", () => {
    ticketSearchQuery = "";
    $("#ticketSearch").value = "";
    ticketPage = 1;
    loadManage();
  });

  $("#ticketExport").addEventListener("click", async () => {
    try {
      const resp = await fetch("/api/tickets/export?q=" + encodeURIComponent(ticketSearchQuery), {
        headers: { Authorization: "Bearer " + authToken },
      });
      if (!resp.ok) {
        const body = await resp.json().catch(() => ({}));
        throw new Error(body.detail || "导出失败");
      }
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "tickets.csv";
      link.click();
      URL.revokeObjectURL(url);
      toast("导出成功");
    } catch (err) {
      toast("导出失败：" + err.message);
    }
  });

  $("#ticketImport").addEventListener("click", () => $("#ticketImportFile").click());

  $("#ticketImportFile").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    try {
      toast("正在导入…");
      const data = await fetch("/api/tickets/import", {
        method: "POST",
        headers: { Authorization: "Bearer " + authToken },
        body: form,
      }).then((resp) => resp.json());
      if (data.detail) throw new Error(data.detail);
      const summary = Object.entries(data.summary || {}).map(([k, v]) => `${k} ${v}`).join(" · ");
      toast(`导入成功 ${data.imported} 条${summary ? "，类别：" + summary : ""}`);
      ticketPage = 1;
      loadManage();
    } catch (err) {
      toast("导入失败：" + err.message);
    }
    event.target.value = "";
  });

  function renderFaqTable(faqs) {
    $("#faqTable").innerHTML = faqs.map((f) => `
      <tr>
        <td>${f.id}</td>
        <td class="cell-main" title="${escapeHtml(f.question)}">${escapeHtml(f.question)}</td>
        <td>${categoryBadge(f.category)}</td>
        <td>${escapeHtml(f.source)}</td>
        <td>
          <button class="icon-button danger" data-faq-id="${f.id}" aria-label="删除">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/></svg>
          </button>
        </td>
      </tr>`).join("");
    $$("#faqTable [data-faq-id]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await api("/api/faq/" + btn.dataset.faqId, { method: "DELETE" });
        toast("FAQ 已删除");
        loadManage();
      });
    });
  }

  $("#faqAdd").addEventListener("click", async () => {
    const question = $("#faqQuestion").value.trim();
    const answer = $("#faqAnswer").value.trim();
    const category = $("#faqCategory").value.trim() || "咨询";
    if (!question || !answer) return;
    try {
      await api("/api/faq", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ category, question, answer, source: "人工维护", keywords: "" }),
      });
      $("#faqQuestion").value = "";
      $("#faqAnswer").value = "";
      $("#faqCategory").value = "";
      toast("FAQ 已添加");
      loadManage();
    } catch (err) {
      toast("添加失败：" + err.message);
    }
  });

  function renderModels(models) {
    const names = { textcnn: "TextCNN", bilstm: "BiLSTM" };
    const desc = {
      textcnn: "多尺寸卷积核 + 最大池化",
      bilstm: "双向 LSTM + 词向量",
    };
    $("#modelGrid").innerHTML = models.map((m) => {
      const metrics = m.metrics;
      const acc = metrics ? Math.round(metrics.val_accuracy * 1000) / 10 : "-";
      return `
        <div class="model-card">
          <div class="model-head">
            <div>
              <div class="model-name">${names[m.name]}</div>
              <div style="font-size:12px;color:var(--muted)">${desc[m.name]}</div>
            </div>
            <span class="badge ${m.ready ? "teal" : "coral"}" style="margin-left:auto">${m.ready ? "已训练" : "未训练"}</span>
          </div>
          <div class="model-meta">
            <div class="meta-item"><div class="k">验证准确率</div><div class="v">${acc}%</div></div>
            <div class="meta-item"><div class="k">词表大小</div><div class="v">${metrics ? metrics.vocab_size : "-"}</div></div>
            <div class="meta-item"><div class="k">训练样本</div><div class="v">${metrics ? metrics.num_samples : "-"}</div></div>
            <div class="meta-item"><div class="k">训练耗时</div><div class="v">${metrics ? metrics.train_time + "s" : "-"}</div></div>
          </div>
          <button class="secondary-button" data-train="${m.name}">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12a8 8 0 1 0 2.3-5.6M4 4v4h4"/></svg>
            重新训练
          </button>
        </div>`;
    }).join("");

    $$("#modelGrid [data-train]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const name = btn.dataset.train;
        btn.disabled = true;
        btn.textContent = "训练中…";
        try {
          const metrics = await api("/api/model/train", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ model: name, epochs: 30 }),
          });
          lastMetrics = metrics;
          renderLossChart(metrics);
          toast(names[name] + " 训练完成，验证准确率 " + Math.round(metrics.val_accuracy * 1000) / 10 + "%");
          loadManage();
        } catch (err) {
          toast("训练失败：" + err.message);
        }
      });
    });

    const trained = models.find((m) => m.ready && m.metrics);
    if (trained) {
      lastMetrics = trained.metrics;
      renderLossChart(trained.metrics);
    }
  }

  function renderLossChart(metrics) {
    if (!metrics) return;
    Charts.drawLine(
      $("#lossChart"),
      metrics.loss_history.map((_, i) => String(i + 1)),
      [
        { name: "训练损失", values: metrics.loss_history },
        { name: "验证损失", values: metrics.val_loss_history },
      ]
    );
  }

  $$(".login-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      $$(".login-tab").forEach((t) => t.classList.toggle("active", t === tab));
    });
  });

  async function doLogin() {
    const username = $("#loginUsername").value.trim();
    const password = $("#loginPassword").value;
    if (!username || !password) {
      showLoginError("请输入账号和密码");
      return;
    }
    try {
      const data = await api("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      authToken = data.token;
      localStorage.setItem("auth_token", authToken);
      applyUser(data.user);
      toast("欢迎，" + data.user.name);
    } catch (err) {
      showLoginError(err.message);
    }
  }

  $("#loginBtn").addEventListener("click", doLogin);
  $("#loginPassword").addEventListener("keydown", (e) => {
    if (e.key === "Enter") doLogin();
  });

  $$("[data-demo]").forEach((btn) => {
    btn.addEventListener("click", () => {
      $("#loginUsername").value = btn.dataset.demo;
      $("#loginPassword").value = "123456";
      doLogin();
    });
  });

  async function doRegister() {
    const name = $("#regName").value.trim();
    const username = $("#regUsername").value.trim();
    const password = $("#regPassword").value;
    const password2 = $("#regPassword2").value;
    const securityQuestion = $("#regSecurityQuestion").value.trim();
    const securityAnswer = $("#regSecurityAnswer").value.trim();
    const agentKey = regRole === "agent" || regRole === "admin" ? $("#regRoleKey").value.trim() : "";
    const agentCategory = regRole === "agent" ? $("#regAgentCategory").value : "";
    if (!name || !username || !password || !password2 || !securityAnswer) {
      showRegisterError("请填写完整注册信息");
      return;
    }
    if (password !== password2) {
      showRegisterError("两次输入的密码不一致");
      return;
    }
    if (password.length < 6) {
      showRegisterError("密码长度至少 6 位");
      return;
    }
    if (!securityQuestion) {
      showRegisterError("请填写自定义密保问题");
      return;
    }
    if (regRole === "agent" && !agentKey) {
      showRegisterError("请填写客服注册密钥");
      return;
    }
    if (regRole === "agent" && !agentCategory) {
      showRegisterError("请选择客服负责的工单分类");
      return;
    }
    try {
      const data = await api("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username,
          password,
          name,
          security_question: securityQuestion,
          security_answer: securityAnswer,
          role: regRole,
          agent_key: agentKey,
          category: agentCategory,
        }),
      });
      authToken = data.token;
      localStorage.setItem("auth_token", authToken);
      applyUser(data.user);
      toast("注册成功，欢迎，" + data.user.name);
    } catch (err) {
      showRegisterError(err.message);
    }
  }

  $("#registerBtn").addEventListener("click", doRegister);
  $("#regPassword").addEventListener("keydown", (e) => {
    if (e.key === "Enter") doRegister();
  });

  $("#goRegisterBtn").addEventListener("click", () => {
    $("#loginError").hidden = true;
    showRegister();
  });
  $("#backToLoginBtn").addEventListener("click", () => {
    $("#registerError").hidden = true;
    showLogin();
  });

  $$("[data-reg-role]").forEach((btn) => {
    btn.addEventListener("click", () => {
      regRole = btn.dataset.regRole;
      $$("[data-reg-role]").forEach((b) => b.classList.toggle("active", b === btn));
      const needsKey = regRole === "agent" || regRole === "admin";
      $("#roleKeyRow").hidden = !needsKey;
      $("#regRoleKey").placeholder = regRole === "admin" ? "管理员注册密钥" : "客服注册密钥";
      $("#agentCategoryRow").hidden = regRole !== "agent";
      $("#registerError").hidden = true;
    });
  });

  function toggleForgot(show) {
    $("#forgotPanel").hidden = !show;
    if (show) {
      $("#loginUsername").value = "";
      $("#loginPassword").value = "";
    }
  }

  $("#forgotBtn").addEventListener("click", () => toggleForgot(true));
  $("#backLoginBtn").addEventListener("click", () => toggleForgot(false));

  $("#resetUsername").addEventListener("change", async () => {
    const username = $("#resetUsername").value.trim();
    if (!username) return;
    try {
      const data = await api("/api/auth/security_question", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username }),
      });
      $("#resetQuestion").value = data.security_question;
    } catch (err) {
      showLoginError(err.message);
      $("#resetQuestion").value = "";
    }
  });

  $("#resetBtn").addEventListener("click", async () => {
    const username = $("#resetUsername").value.trim();
    const question = $("#resetQuestion").value;
    const answer = $("#resetAnswer").value.trim();
    const newPassword = $("#resetNewPassword").value;
    if (!username || !question || !answer || !newPassword) {
      showLoginError("请填写完整的找回信息");
      return;
    }
    try {
      await api("/api/auth/reset", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, security_question: question, security_answer: answer, new_password: newPassword }),
      });
      toast("密码已重置，请使用新密码登录");
      toggleForgot(false);
      $("#resetUsername").value = "";
      $("#resetQuestion").value = "";
      $("#resetAnswer").value = "";
      $("#resetNewPassword").value = "";
    } catch (err) {
      showLoginError(err.message);
    }
  });

  $("#logoutBtn").addEventListener("click", async () => {
    try {
      await api("/api/auth/logout", { method: "POST" });
    } catch (e) { /* ignore */ }
    clearAuth();
    showLogin();
  });

  $("#customerTicketSubmit").addEventListener("click", async () => {
    const text = $("#customerTicketText").value.trim();
    if (!text) {
      toast("请输入问题内容");
      return;
    }
    const btn = $("#customerTicketSubmit");
    btn.disabled = true;
    btn.textContent = "提交中…";
    try {
      const result = await api("/api/customer/tickets", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      renderCustomerSubmitResult(result);
      $("#customerTicketText").value = "";
    } catch (err) {
      toast("提交失败：" + err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "提交工单";
    }
  });

  function renderCustomerSubmitResult(result) {
    const body = $("#customerSubmitResult");
    body.hidden = false;
    body.innerHTML = `
      <div style="margin-top:18px;padding-top:16px;border-top:1px solid var(--line)">
        <div style="display:flex;align-items:center;gap:10px;margin-bottom:10px">
          <span class="badge green">提交成功</span>
          <strong>工单编号：#${result.id}</strong>
        </div>
        <p style="font-size:14px;line-height:1.8;color:var(--muted)">
          你的问题已提交，我们会尽快安排人工客服处理。处理进度可在“我的工单”中查看。
        </p>
        <button class="secondary-button wide" id="gotoMyTickets" style="margin-top:14px">查看我的工单</button>
      </div>
    `;
    $("#gotoMyTickets").addEventListener("click", () => switchView("customer-tickets"));
  }

  async function loadCustomerTickets() {
    try {
      const data = await api("/api/my/tickets");
      $("#myTicketCount").textContent = `共 ${data.total} 条`;
      $("#myTicketTable").innerHTML = data.tickets.map((r) => `
        <tr>
          <td>#${escapeHtml(r.id)}</td>
          <td class="cell-main" title="${escapeHtml(r.text)}">${escapeHtml(r.text)}</td>
          <td>${escapeHtml(r.created_at)}</td>
          <td>${progressText(r.status)}</td>
          <td><button class="secondary-button small" data-my-id="${r.id}">查看</button></td>
        </tr>`).join("") || `<tr><td colspan="5" style="color:var(--muted)">暂无工单</td></tr>`;
      $$("#myTicketTable [data-my-id]").forEach((btn) => {
        btn.addEventListener("click", () => openCustomerTicket(Number(btn.dataset.myId)));
      });
    } catch (err) {
      toast("工单加载失败：" + err.message);
    }
  }

  async function initAuth() {
    if (!authToken) {
      showLogin();
      return;
    }
    try {
      const data = await api("/api/auth/me");
      applyUser(data.user);
    } catch (err) {
      showLogin();
    }
  }

  let resizeTimer = null;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (dashboardData) drawDashboardCharts();
      if (lastMetrics) renderLossChart(lastMetrics);
    }, 180);
  });

  initAuth();
})();
