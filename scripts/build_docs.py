# -*- coding: utf-8 -*-
"""Generate the course deliverables: solution doc, video script and defense prep."""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
SCREENSHOTS = ROOT / "docs" / "screenshots"

FONT = "微软雅黑"
INK = RGBColor(0x20, 0x30, 0x3A)
TEAL = RGBColor(0x0A, 0x6B, 0x5C)


def setup_document(doc):
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(2.4)
    section.right_margin = Cm(2.4)
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.2)

    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(10.5)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)

    for name in ("Title", "Heading 1", "Heading 2", "Heading 3"):
        try:
            style = doc.styles[name]
            style.font.name = FONT
            style.font.color.rgb = INK
            style._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        except KeyError:
            pass


def style_run(run, size=10.5, bold=False, color=None):
    run.font.name = FONT
    run.font.size = Pt(size)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)


def add_para(doc, text, size=10.5, bold=False, color=None, align=None, space_after=6):
    p = doc.add_paragraph()
    run = p.add_run(text)
    style_run(run, size=size, bold=bold, color=color)
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.4
    return p


def add_heading(doc, text, level=1):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        style_run(run, size=16 if level == 1 else 13, bold=True, color=TEAL)
    h.paragraph_format.space_before = Pt(14 if level == 1 else 10)
    h.paragraph_format.space_after = Pt(6)
    return h


def add_bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(item, style="List Bullet")
        p.paragraph_format.space_after = Pt(3)
        for run in p.runs:
            style_run(run, size=10.5)


def add_table(doc, headers, rows, widths=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    for i, text in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = ""
        run = cell.paragraphs[0].add_run(text)
        style_run(run, size=10, bold=True)
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(value))
            style_run(run, size=10)
    if widths:
        for i, width in enumerate(widths):
            for row in table.rows:
                row.cells[i].width = Cm(width)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return table


def add_screenshot(doc, filename, caption):
    path = SCREENSHOTS / filename
    if not path.exists():
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Cm(15.2))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = cap.add_run(caption)
    style_run(run, size=9, color=RGBColor(0x6D, 0x7D, 0x87))


def build_solution_doc(path):
    doc = Document()
    setup_document(doc)

    add_para(doc, "《人工智能综合实训》任务一“AI+应用”", size=13, bold=True,
             color=TEAL, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)
    add_para(doc, "灵犀智服（智能工单客服问答系统）", size=22, bold=True,
             align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
    add_para(doc, "AI 应用方案文档", size=16, bold=False, color=INK,
             align=WD_ALIGN_PARAGRAPH.CENTER, space_after=18)
    add_para(doc, "课程名称：人工智能综合实训", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=3)
    add_para(doc, "赛道方向：软件赛道 · 自然语言处理应用落地", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=3)
    add_para(doc, "小组成员：组长（姓名）　　组员1（姓名）　　组员2（姓名）", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=3)
    add_para(doc, "提交日期：2026 年 9 月", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=24)

    add_heading(doc, "一、项目背景与行业痛点分析", 1)
    add_para(doc, "在电商、智能硬件与售后服务场景中，客服系统每天需要处理大量重复性工单。工单内容通常包含订单号、产品型号、金额、故障描述等关键信息，但传统人工处理存在以下问题：")
    add_bullets(doc, [
        "工单类别依赖人工判断，分类标准不统一，处理效率低；",
        "订单号、产品、金额等关键信息需要人工逐条提取，容易遗漏；",
        "用户常见问题大量重复，FAQ 检索依靠关键词，准确率和效率不足；",
        "工单数据分散，缺少可视化统计，管理人员难以快速掌握整体情况。",
    ])
    add_para(doc, "本项目以自然语言处理技术为核心，构建一个从数据输入到结果输出的灵犀智服智能工单客服系统，将文本预处理、词向量、文本分类、信息抽取、智能问答、工单处理闭环与可视化看板整合为完整闭环，降低人工成本，提升服务响应效率。")

    add_heading(doc, "二、目标用户与需求分析", 1)
    add_para(doc, "目标用户包括：一线客服人员、客服主管、运营分析人员。系统既要辅助客服快速理解工单，也要帮助管理者掌握工单趋势和服务质量。")
    add_table(doc,
        ["需求类别", "具体需求", "对应功能"],
        [
            ["工单理解", "自动判断工单类别和情感倾向", "文本分类、情感分析"],
            ["信息提取", "自动提取订单号、产品、金额、日期等", "命名实体抽取"],
            ["自动回复", "针对常见问题给出标准答案", "FAQ 检索问答"],
            ["批量处理", "支持 CSV 批量分析历史工单", "批量分析模块"],
            ["管理决策", "查看分类分布、趋势、来源、高频词", "可视化工作台"],
            ["模型迭代", "支持数据扩充后重新训练模型", "在线训练模块"],
        ],
        widths=[3.0, 6.5, 6.5])
    add_para(doc, "非功能需求：界面简洁易用，支持桌面与移动端访问；数据可替换，模型可重新训练；系统部署轻量，无外部 CDN 依赖，适合课程演示与后续扩展。")

    add_heading(doc, "三、技术方案与核心算法说明", 1)
    add_heading(doc, "3.1 总体技术栈", 2)
    add_table(doc,
        ["层次", "技术选型", "用途"],
        [
            ["后端", "Python + FastAPI", "REST API、批量处理、数据管理"],
            ["深度学习", "PyTorch", "TextCNN、BiLSTM 文本分类模型"],
            ["词向量", "gensim Word2Vec", "训练中文词向量，初始化 Embedding"],
            ["文本预处理", "jieba、正则", "分词、清洗、停用词过滤、关键词提取"],
            ["信息抽取", "正则 + 词典规则", "订单号、产品、金额、日期、联系方式等实体识别"],
            ["智能问答", "TF-IDF + 余弦相似度", "FAQ 检索、知识库句子级答案定位"],
            ["前端", "HTML/CSS/JavaScript + Canvas", "可视化看板、交互页面，无外部依赖"],
        ],
        widths=[2.8, 5.4, 7.8])

    add_heading(doc, "3.2 文本预处理与关键词提取", 2)
    add_para(doc, "系统对原始工单进行 HTML、URL 清理、符号归一化和空白压缩，再使用 jieba 结合业务词表进行分词，并过滤停用词。关键词提取提供 TF-IDF 与 TextRank 两种方法，用于展示工单核心主题和高频特征。")

    add_heading(doc, "3.3 词向量与深度学习文本分类", 2)
    add_para(doc, "系统使用 gensim 在工单、FAQ 和知识库语料上训练 Word2Vec 中文词向量，并用其初始化 PyTorch 的 Embedding 层，使模型能够利用词语语义信息。")
    add_para(doc, "文本分类提供两种经典模型：")
    add_bullets(doc, [
        "TextCNN：使用 2/3/4 三种尺寸卷积核提取局部 n-gram 特征，经最大池化后输入全连接层，能够高效捕捉工单中的关键词组合；",
        "BiLSTM：通过双向 LSTM 建模整句上下文语义，对长工单和复杂表达更敏感。",
    ])
    add_para(doc, "模型使用交叉熵损失与 Adam 优化器训练，在 584 条演示工单上 TextCNN 与 BiLSTM 验证准确率均达到 100%。真实业务场景下应使用业务数据重新训练，并持续扩充数据提升泛化能力。")

    add_heading(doc, "3.4 信息抽取", 2)
    add_para(doc, "信息抽取模块采用“词典 + 正则规则”的方式，可识别订单号、产品名称、金额、日期时间、手机号、邮箱和紧急程度等关键实体，并返回字符级位置，用于原文高亮展示。该方案实现简单、可解释性强；后续可升级为基于 BERT 的序列标注模型，进一步提升复杂实体识别能力。")

    add_heading(doc, "3.5 智能问答", 2)
    add_para(doc, "问答模块包含 FAQ 检索问答与知识库段落问答：")
    add_bullets(doc, [
        "FAQ 检索：将 FAQ 问题构建 TF-IDF 向量，用户问题与候选问题计算余弦相似度，并结合关键词重叠度综合排序，返回答案、匹配度和来源；",
        "知识库问答：对知识库文本按段落和句子切分建立索引，检索与问题最相关的句子和段落，实现答案溯源与证据展示。",
    ])
    add_para(doc, "在客服处理工单前，系统会自动生成 AI 处理建议：结合文本分类结果、优先级规则、部门规则，并通过 RAG 检索历史已解决工单与知识库，在本地组合出建议类别、优先级、部门和处理回复草稿。该过程不调用外部大模型 API，保证演示稳定可控。")

    add_heading(doc, "3.6 可视化功能", 2)
    add_para(doc, "前端使用原生 Canvas 绘制图表，不依赖外部 CDN。工作台展示工单总数、解决率、分类分布饼图、近 30 天趋势线图、来源柱状图和关键词条形图；工单分析页展示置信度、Top 3 类别、实体高亮和关键词；模型训练页展示训练损失曲线。")

    add_heading(doc, "四、系统功能模块与操作流程", 1)
    add_heading(doc, "4.1 功能模块", 2)
    add_table(doc,
        ["模块", "核心功能"],
        [
            ["登录与角色入口", "客户/客服账号登录、Token 会话、客户自助入口与客服工作台入口权限隔离"],
            ["账号安全", "客户注册、确认密码、密保问题、忘记密码找回"],
            ["工作台", "统计指标、分类分布、趋势分析、来源分布、高频关键词、客服绩效、满意度统计"],
            ["工单分析", "单条文本分析、模型切换、CSV 批量分析、置信度、优先级与部门识别、实体高亮"],
            ["AI 处理流水线", "自动识别类型、自动判断优先级、自动分配部门、RAG 检索历史方案、本地生成处理建议"],
            ["智能问答", "FAQ 检索问答、知识库答案溯源、相关问题推荐"],
            ["工单处理", "工单详情、客户与客服双向回复、状态流转、优先级与客服分配、满意度评价"],
            ["数据与模型", "工单分页与搜索、新增/删除、CSV 导入/导出、FAQ 知识库维护、TextCNN/BiLSTM 在线训练"],
        ],
        widths=[3.4, 12.6])

    add_heading(doc, "4.2 核心操作流程", 2)
    add_para(doc, "单条工单分析流程：用户输入或粘贴工单文本 → 后端执行文本清洗与分词 → Word2Vec 词向量编码 → TextCNN/BiLSTM 预测类别 → 规则模块抽取实体与情感 → 生成建议回复 → 前端展示结果与可视化。")
    add_para(doc, "智能问答流程：用户输入问题 → FAQ 向量检索排序 → 知识库句子检索 → 返回最佳答案、匹配度与来源，前端同步展示相关问题和证据段落。")
    add_para(doc, "模型训练流程：用户在“数据与模型”页面扩充工单数据 → 点击训练 → 后端重新训练并保存模型 → 页面展示损失曲线和验证准确率。")
    add_para(doc, "登录与角色流程：客户使用客户账号进入自助入口，可使用智能问答、提交工单和查看我的工单；客服使用客服账号进入工作台，可使用工单分析、数据看板、数据管理与模型训练，两侧功能权限隔离。")
    add_para(doc, "工单处理闭环：客服打开工单详情 → 查看 AI 分类与回复记录 → 回复客户、分配负责人、调整优先级和状态 → 客户查看回复并对已解决工单评分 → 工作台自动统计客服绩效与满意度。")
    add_para(doc, "AI 工单处理流水线：用户提交工单 → NLP 识别类型 → 自动判断优先级 → 自动分配部门 → RAG 检索历史解决方案/知识库 → 本地生成处理建议 → 客服审核建议 → 自动生成回复 → 状态管理 → 数据统计。建议生成全程本地完成，不调用外部大模型 API。")

    add_screenshot(doc, "shot_dashboard.png", "图 1　工作台可视化看板")
    add_screenshot(doc, "shot_analyze.png", "图 2　工单自动分析与实体高亮")
    add_screenshot(doc, "shot_qa.png", "图 3　智能问答与答案溯源")

    add_heading(doc, "五、创新点与差异化优势", 1)
    add_bullets(doc, [
        "技术闭环完整：文本预处理、词向量、深度学习分类、信息抽取、智能问答、可视化六大模块串联，覆盖课程核心知识点；",
        "双模型在线训练与切换：TextCNN 与 BiLSTM 可对比效果，体现工程实验能力；",
        "实体高亮与答案溯源：结果不仅“可读”，而且“可解释”，方便答辩展示；",
        "数据驱动迭代：数据集、词表、FAQ、知识库均可替换和扩充，具备真实落地基础；",
        "轻量可部署：前后端一体，无外部 CDN 依赖，普通电脑即可运行。",
    ])

    add_heading(doc, "六、应用前景与商业模式分析", 1)
    add_para(doc, "应用前景：系统可面向电商平台、智能硬件厂商、售后服务商和 SaaS 客服平台，提供工单自动分类、信息抽取与智能问答能力，显著降低重复性人力成本，提高响应效率。")
    add_para(doc, "商业模式：可采用 SaaS 订阅制按坐席收费、私有化部署授权、模型定制与数据标注服务等模式。后续可接入大语言模型实现多轮对话、自动生成工单摘要与知识库自动更新，并扩展语音客服、企业微信和 App 客服渠道。")

    add_heading(doc, "七、团队分工与成果说明", 1)
    add_table(doc,
        ["角色", "主要工作", "建议人数"],
        [
            ["组长", "项目统筹、架构设计、答辩主讲", "1"],
            ["算法开发", "NLP 模块、PyTorch 模型训练与调优", "1-2"],
            ["前后端开发", "FastAPI 接口、可视化页面、联调测试", "1-2"],
            ["文档与视频", "方案文档、演示视频、材料提交", "1"],
        ],
        widths=[3.2, 8.2, 4.0])
    add_para(doc, "成果清单：可运行源码包（含运行说明）、AI 应用方案文档、5 分钟以内演示视频、演示数据集与模型文件、答辩准备材料。")
    add_para(doc, "项目地址：本地运行后浏览器访问 http://127.0.0.1:8000，操作流程见 README.md。")

    add_heading(doc, "附录：模型与问答效果", 1)
    add_table(doc,
        ["指标", "TextCNN", "BiLSTM"],
        [
            ["训练样本", "584 条工单", "584 条工单"],
            ["词表大小", "484", "484"],
            ["验证准确率", "100%", "100%"],
            ["典型工单", "催单工单识别置信度 95.1%，投诉工单识别置信度 99.0%", "同上"],
            ["FAQ 命中", "标准问题匹配度 100%", "-"],
        ],
        widths=[4.0, 6.0, 6.0])
    add_para(doc, "说明：上述指标基于课程演示数据集，用于验证技术链路完整可用；真实业务部署需按实际数据重新训练和评测。")

    doc.save(str(path))
    print("saved", path)


def build_video_script(path):
    doc = Document()
    setup_document(doc)
    add_para(doc, "演示视频脚本", size=22, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)
    add_para(doc, "作品名称：灵犀智服（智能工单客服问答系统）", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    add_para(doc, "视频时长：约 4 分 30 秒（不超过 5 分钟）　格式：MP4　分辨率：1920×1080", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=14)

    scenes = [
        ("开场", "00:00-00:15", "作品封面与标题，配乐起",
         "大家好，我们是 XX 团队。我们开发的是灵犀智服，一款面向客服场景的智能工单客服问答系统，聚焦自然语言处理在客服业务中的应用落地。"),
        ("登录与双入口", "00:15-00:40", "展示登录页，分别演示客户账号和客服账号登录，进入不同入口",
         "系统提供客户与客服双入口。客户登录后使用智能问答、提交工单和查看进度；客服登录后使用工单分析、数据看板和模型管理，两侧权限相互隔离。"),
        ("工作台演示", "00:40-01:20", "打开系统首页，依次展示统计卡片、分类饼图、趋势图、来源分布、关键词",
         "这是系统工作台。页面展示工单总数、解决状态、分类分布、近 30 天趋势、来源渠道和高频关键词，帮助管理者快速掌握整体情况。"),
        ("单条工单分析", "01:20-02:20", "进入工单分析页，粘贴催单示例，点击分析，展示类别、置信度、情感、实体高亮、建议回复",
         "下面演示单条工单分析。我们输入一条催单工单，系统自动判断为催单类别，置信度达到 95%，并识别出订单号和紧急程度等实体。同时输出关键词、情感倾向和一条建议回复。"),
        ("批量分析", "02:20-02:50", "上传含多条工单的 CSV 文件，展示批量结果表格与汇总",
         "系统支持批量分析。上传 CSV 后，可以一次处理多行工单，并自动统计各类别数量，适合历史工单复盘。"),
        ("智能问答", "02:50-03:35", "进入智能问答页，依次提问退换货、上门维修、退款时效，展示答案、匹配度和来源",
         "智能问答模块基于 FAQ 检索和知识库答案定位。提问后，系统返回答案、匹配度和来源，并在右侧展示证据段落和相关问题，实现可追溯的问答。"),
        ("工单处理闭环", "03:35-04:20", "客服打开工单详情，回复客户、修改状态和负责人；客户查看回复并评分；展示绩效表和导出功能",
         "客服可以打开工单详情，查看 AI 识别结果和回复记录，直接回复客户并流转工单状态。客户可以对已解决工单进行满意度评分，工作台会自动统计客服绩效，工单数据也支持一键导出。"),
        ("数据与模型", "04:20-04:25", "快速展示 TextCNN/BiLSTM 训练效果",
         "系统同时实现了 TextCNN 和 BiLSTM 两种深度学习分类模型，支持在线重新训练。"),
        ("总结", "04:25-04:30", "回到首页，叠加创新点文字",
         "本项目覆盖文本预处理、词向量、文本分类、信息抽取、智能问答和可视化六大核心能力，形成完整的 NLP 应用闭环，未来可以扩展到更多客服场景。谢谢观看。"),
    ]

    add_table(doc,
        ["场景", "时间", "画面", "旁白"],
        [(s[0], s[1], s[2], s[3]) for s in scenes],
        widths=[1.8, 2.4, 6.0, 5.8])

    add_heading(doc, "录制与剪辑建议", 1)
    add_bullets(doc, [
        "使用录屏软件录制 1080p 画面，音轨独立录制后合成；",
        "每个场景旁白控制在对应时间内，语速平稳，重点展示 AI 结果；",
        "在实体高亮、置信度和匹配度出现时可用放大或高亮标注增强视觉效果；",
        "开头 10 秒内出现作品名称和团队名称，结尾包含项目价值总结。",
    ])
    doc.save(str(path))
    print("saved", path)


def build_defense_prep(path):
    doc = Document()
    setup_document(doc)
    add_para(doc, "答辩准备材料", size=22, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=14)

    add_heading(doc, "一、项目一句话介绍", 1)
    add_para(doc, "我们开发了灵犀智服，一款基于 PyTorch 与自然语言处理技术的智能工单客服问答系统，将文本预处理、词向量、文本分类、信息抽取、智能问答、工单处理闭环与可视化整合为完整应用，帮助客服团队实现工单自动分类、关键信息提取和常见问题自动回答。")

    add_heading(doc, "二、常用答辩问题与回答要点", 1)
    qa = [
        ("登录和权限是怎么设计的？",
         "系统使用 Token 会话管理，账号分为客户和客服两种角色。客户只能访问自助入口，客服可以访问工作台、分析、数据管理和模型训练，接口层也做了角色校验。"),
        ("你们项目覆盖了哪些核心技术点？",
         "文本预处理（清洗、分词、停用词、关键词）、Word2Vec 词向量、TextCNN/BiLSTM 文本分类、信息抽取（订单号、产品、金额等实体）、检索式智能问答，以及可视化看板，共六类核心能力。"),
        ("为什么选择 TextCNN 和 BiLSTM？",
         "TextCNN 适合高效捕捉局部 n-gram 特征，训练快；BiLSTM 能建模整句上下文，适合长文本。我们实现了两种模型供对比，体现实验和工程能力。"),
        ("为什么使用 Word2Vec 而不是预训练 BERT？",
         "课程强调掌握词向量概念，Word2Vec 轻量、可解释、可在本地语料上训练，适合课程项目；架构上已预留升级路径，后续可替换为 BERT/RoBERTa 或接入大模型。"),
        ("实体抽取为什么用规则，不用深度学习？",
         "订单号、金额、电话等实体结构清晰，规则法准确可控、无需标注数据；同时我们预留了 BERT 序列标注升级方案，真实复杂场景可替换。"),
        ("问答系统的工作原理是什么？",
         "FAQ 部分将问题和候选问题向量化，用 TF-IDF + 余弦相似度结合关键词重叠排序；知识库部分按句子建立索引，返回最相关句子和段落，实现答案溯源。"),
        ("如果没有命中 FAQ 怎么办？",
         "系统展示知识库检索结果作为补充，若两者都低置信度，会建议转人工客服，避免错误回答。"),
        ("模型准确率是多少？数据从哪里来？",
         "演示数据集 584 条，TextCNN 与 BiLSTM 验证准确率均达到 100%。数据集由项目组按业务场景构造，用户可替换为脱敏后的真实 CSV 数据并重新训练。"),
        ("小数据集上准确率 100% 会不会过拟合？",
         "会存在过拟合风险。我们通过训练集/验证集划分、Dropout、早停保存最优模型来控制；真实场景需要更大规模数据和交叉验证。"),
        ("新增工单类别怎么办？",
         "在数据集中补充新类别样本，保持表头格式，重新训练模型即可，系统会自动重建词表和标签映射。"),
        ("你们项目的创新点是什么？",
         "一是技术闭环完整，二是双模型在线训练对比，三是实体高亮和答案溯源让 AI 结果可解释，四是数据驱动可迭代。"),
        ("可视化功能有什么价值？",
         "工作台帮助管理者掌握工单分类、趋势和来源；分析页帮助客服快速理解工单；损失曲线帮助开发者评估模型训练过程。"),
        ("项目如何部署运行？",
         "安装 requirements.txt 依赖，运行数据构建和训练脚本，再通过 uvicorn 启动服务，浏览器访问 127.0.0.1:8000 即可。"),
        ("未来如何扩展？",
         "可接入大模型做多轮对话和工单摘要，增加语音客服渠道，支持私有化部署，并结合真实业务数据持续迭代。"),
        ("你们团队如何分工？",
         "组长负责统筹和答辩，算法成员负责 NLP 与模型训练，开发成员负责前后端与联调，文档与视频成员负责材料制作（按实际分工回答）。"),
        ("演示视频展示了哪些核心功能？",
         "展示了工作台、单条分析、批量分析、智能问答、工单处理闭环、满意度评分、绩效统计和模型训练，突出置信度、实体高亮、答案溯源和可视化。"),
        ("工单处理闭环是如何设计的？",
         "工单支持详情查看、客户与客服双向回复、状态流转（待处理/处理中/已解决）、优先级和客服分配；客户可以对已解决工单评分，工作台自动统计绩效。"),
        ("AI 处理建议是否调用大模型 API？",
         "当前版本不调用外部 API。系统通过 RAG 检索历史解决方案与知识库，结合工单分类、实体和规则模板在本地生成处理建议，保证演示稳定且无额外成本。"),
        ("账号安全是怎么设计的？",
         "客户注册需要确认密码并设置密保问题，忘记密码时通过账号、密保问题和答案验证后重置密码。"),
        ("数据导入导出有什么价值？",
         "工单支持 CSV 导入导出，便于批量迁移历史工单、历史复盘和后续接入其他系统，体现工程落地能力。"),
    ]
    add_table(doc, ["问题", "回答要点"], qa, widths=[6.0, 10.0])

    add_heading(doc, "三、答辩注意事项", 1)
    add_bullets(doc, [
        "先讲业务痛点，再讲技术方案，最后讲演示结果，保持逻辑清晰；",
        "演示前准备 2-3 条效果最好的示例文本，避免现场临时输入；",
        "被问原理时，用“数据怎么来、模型怎么学、结果怎么解释”三步回答；",
        "如实说明演示数据规模，强调真实业务需要重新训练；",
        "准备作品运行环境，答辩时能快速打开系统或视频。",
    ])
    doc.save(str(path))
    print("saved", path)


def main():
    targets = [
        ("AI应用方案文档-智能工单客服问答系统.docx", build_solution_doc),
        ("演示视频脚本-智能工单客服问答系统.docx", build_video_script),
        ("答辩准备-智能工单客服问答系统.docx", build_defense_prep),
    ]
    for filename, builder in targets:
        try:
            builder(ROOT / filename)
        except PermissionError:
            print("locked:", filename)


if __name__ == "__main__":
    main()
