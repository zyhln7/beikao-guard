"""
《面向考公考研群体的压力画像与心理预警系统的设计与实现》答辩 PPT 自动生成脚本。

输出路径：docs/开题答辩PPT.pptx（16:9 宽屏，共 14 页，全可编辑原生形状/表格/图表）
品牌规范：备考守护 · 考公考研压力管理平台（嵌入 3D 低多边形暖色几何心形透明底 PNG 图标）
视觉风格：温暖纸感学术风（暖深炭灰 + 鼠尾草绿 + 暖杏 + 燕麦纸感浅底），四级预警采用最终高辨识色板。
"""

from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

# ==================== 统一品牌与温暖纸感设计令牌 ====================
FONT_FAMILY = "Microsoft YaHei"
BRAND_NAME = "备考守护"
BRAND_SUB = "考公考研压力管理平台"
SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

SLATE_DARK = RGBColor(0x2B, 0x35, 0x38)    # 封面/主标题深炭青
SLATE_DEEP = RGBColor(0x20, 0x29, 0x2C)    # 封面右侧深底
SAGE = RGBColor(0x5D, 0x8A, 0x7B)          # 主题鼠尾草绿（平稳 #5D8A7B）
SAGE_DEEP = RGBColor(0x45, 0x69, 0x5C)     # 深鼠尾草绿
SAGE_SOFT = RGBColor(0xEA, 0xF2, 0xEE)     # 浅鼠尾草底
SAGE_LIGHT = RGBColor(0x95, 0xBC, 0xAE)    # 浅绿高亮
APRICOT = RGBColor(0xDD, 0xA1, 0x7E)       # 暖杏强调色
APRICOT_SOFT = RGBColor(0xF6, 0xEB, 0xE1)  # 浅暖杏底
NOTE_TINT = RGBColor(0xF2, 0xE3, 0xD8)     # 日常小记专属浅底（#F2E3D8）
BLUE_ACCENT = RGBColor(0x4C, 0x74, 0x86)   # 柔和雾蓝青（区分角色与层次）
BLUE_SOFT = RGBColor(0xEA, 0xF0, 0xF2)

BG_PAPER = RGBColor(0xFA, 0xF7, 0xF2)      # 燕麦纸感浅底（#FAF7F2）
WHITE = RGBColor(0xFF, 0xFD, 0xF9)         # 温润暖白卡片（#FFFDF9）
BORDER = RGBColor(0xE6, 0xDE, 0xD3)        # 极淡暖灰分隔
TEXT_MAIN = RGBColor(0x3F, 0x3A, 0x36)     # 暖深褐灰（禁用纯黑）
TEXT_MUTED = RGBColor(0x7C, 0x73, 0x69)    # 暖灰说明文字
TEXT_LIGHT = RGBColor(0xF0, 0xEC, 0xE5)

# 四级预警高辨识度定稿配色
RISK_GREEN = RGBColor(0x5D, 0x8A, 0x7B)       # 平稳 (1-4)：#5D8A7B 鼠尾草绿
RISK_GREEN_BG = RGBColor(0xEA, 0xF2, 0xEE)
RISK_YELLOW = RGBColor(0xD9, 0xA4, 0x41)      # 轻度关注 (5-6)：#D9A441 暖琥珀黄
RISK_YELLOW_TEXT = RGBColor(0x9E, 0x71, 0x1C)
RISK_YELLOW_BG = RGBColor(0xFB, 0xF3, 0xDF)
RISK_ORANGE = RGBColor(0xE6, 0x6E, 0x2E)      # 中度预警 (7-8)：#E66E2E 落日暖橙
RISK_ORANGE_TEXT = RGBColor(0xC4, 0x53, 0x18)
RISK_ORANGE_BG = RGBColor(0xFD, 0xEE, 0xE5)
RISK_RED = RGBColor(0xC0, 0x39, 0x2B)         # 高风险 (9-10)：#C0392B 深朱红
RISK_RED_BG = RGBColor(0xFB, 0xEA, 0xE8)

TOTAL_SLIDES = 14


def set_run_font(run, size_pt: float, bold: bool = False, color: RGBColor = TEXT_MAIN, name: str = FONT_FAMILY) -> None:
    """统一设置西文与中文字体，确保 PowerPoint 与 WPS 无缺字或回退宋体。"""
    run.font.name = name
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = OxmlElement(tag)
            rPr.append(el)
        el.set("typeface", name)


def set_slide_bg(slide, color: RGBColor) -> None:
    """设置幻灯片纯色背景。"""
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    fill_color: RGBColor,
    line_color: RGBColor | None = None,
    line_pt: float = 0.75,
    rounded: bool = False,
):
    """添加矩形或圆角矩形形状。"""
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    if rounded:
        try:
            shape.adjustments[0] = 0.06
        except Exception:
            pass
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    if line_color is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(line_pt)
    shape.shadow.inherit = False
    return shape


def add_text(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str,
    size_pt: float = 13,
    bold: bool = False,
    color: RGBColor = TEXT_MAIN,
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
    line_spacing: float = 1.25,
):
    """添加支持自动换行的单段/多行文本框。"""
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)

    lines = text.split("\n")
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        r = p.add_run()
        r.text = line
        set_run_font(r, size_pt=size_pt, bold=bold, color=color)
    return tb


def add_bullets(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    items: list[str],
    size_pt: float = 12.5,
    color: RGBColor = TEXT_MAIN,
    space_after_pt: float = 6,
    bullet_char: str = "• ",
    bullet_color: RGBColor = SAGE,
):
    """添加带彩色项目符号的短句要点列表。"""
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)

    for idx, item in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after_pt)
        p.line_spacing = 1.28
        rb = p.add_run()
        rb.text = bullet_char
        set_run_font(rb, size_pt=size_pt, bold=True, color=bullet_color)
        rt = p.add_run()
        rt.text = item
        set_run_font(rt, size_pt=size_pt, bold=False, color=color)
    return tb


def add_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    accent_color: RGBColor | None = SAGE,
    bg_color: RGBColor = WHITE,
    border_color: RGBColor = BORDER,
    accent_top: bool = True,
):
    """绘制柔和圆角暖白卡片。"""
    card = add_rect(slide, left, top, width, height, bg_color, border_color, line_pt=0.75, rounded=True)
    if accent_color is not None:
        if accent_top:
            add_rect(slide, left + 0.16, top, width - 0.32, 0.065, accent_color)
        else:
            add_rect(slide, left, top + 0.14, 0.075, height - 0.28, accent_color)
    return card


def add_logo(slide, left: float, top: float, size: float, logo_path: Path) -> None:
    """按 1:1 自然比例插入透明底 3D 几何心形 Logo PNG，不拉伸变形。"""
    if logo_path.exists():
        slide.shapes.add_picture(str(logo_path), Inches(left), Inches(top), width=Inches(size), height=Inches(size))


def add_chrome(slide, page_no: int, section_label: str, title_text: str, logo_path: Path) -> None:
    """绘制统一的内页页眉、温暖饰条与含品牌 Logo 的页脚。"""
    set_slide_bg(slide, BG_PAPER)
    # 顶部三段柔和品牌饰条
    add_rect(slide, 0, 0, 8.8, 0.085, SAGE)
    add_rect(slide, 8.8, 0, 2.5, 0.085, APRICOT)
    add_rect(slide, 11.3, 0, 2.033, 0.085, SLATE_DARK)

    # 章节小标签
    badge = add_rect(slide, 0.55, 0.24, 1.98, 0.30, SAGE_SOFT, None, rounded=True)
    tf = badge.text_frame
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = section_label
    set_run_font(r, 10.5, bold=True, color=SAGE_DEEP)

    # 主标题
    add_text(slide, 0.55, 0.58, 11.4, 0.48, title_text, size_pt=23.5, bold=True, color=SLATE_DARK)

    # 右上页码徽章
    add_text(slide, 11.95, 0.28, 0.85, 0.30, f"{page_no:02d} / {TOTAL_SLIDES:02d}", size_pt=12, bold=True, color=TEXT_MUTED, align=PP_ALIGN.RIGHT)

    # 分隔线
    add_rect(slide, 0.55, 1.12, 12.23, 0.018, BORDER)

    # 页脚（左侧附带迷你 3D 心形 Logo）
    add_rect(slide, 0.55, 7.00, 12.23, 0.012, BORDER)
    add_logo(slide, 0.55, 7.05, 0.28, logo_path)
    add_text(
        slide,
        0.90,
        7.06,
        9.4,
        0.28,
        f"{BRAND_NAME} · {BRAND_SUB}  ｜  中北大学 · 软件学院 · 软件工程",
        size_pt=9.5,
        color=TEXT_MUTED,
        valign=MSO_ANCHOR.MIDDLE,
    )
    add_text(
        slide,
        10.5,
        7.06,
        2.28,
        0.28,
        f"第 {page_no} 页 / 共 {TOTAL_SLIDES} 页",
        size_pt=9.5,
        color=TEXT_MUTED,
        align=PP_ALIGN.RIGHT,
        valign=MSO_ANCHOR.MIDDLE,
    )


def build_table_cell(
    cell,
    text: str,
    bg_color: RGBColor,
    text_color: RGBColor = TEXT_MAIN,
    size_pt: float = 11,
    bold: bool = False,
    align=PP_ALIGN.LEFT,
) -> None:
    """统一美化原生表格单元格。"""
    cell.fill.solid()
    cell.fill.fore_color.rgb = bg_color
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = Inches(0.08)
    cell.margin_right = Inches(0.08)
    cell.margin_top = Inches(0.05)
    cell.margin_bottom = Inches(0.05)
    tf = cell.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    set_run_font(r, size_pt=size_pt, bold=bold, color=text_color)


def generate_ppt(output_path: Path, logo_path: Path) -> None:
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]

    # ================================================================
    # 第 1 页：封面（统一品牌「备考守护」+ 3D 低多边形暖色几何心形 Logo）
    # ================================================================
    s1 = prs.slides.add_slide(blank)
    set_slide_bg(s1, SLATE_DARK)
    # 右侧暖深面板与柔光几何圆环
    add_rect(s1, 9.05, 0, 4.283, 7.5, SLATE_DEEP)
    halo1 = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(9.52), Inches(0.95), Inches(3.34), Inches(3.34))
    halo1.fill.solid()
    halo1.fill.fore_color.rgb = RGBColor(0x32, 0x3F, 0x42)
    halo1.line.fill.background()
    halo2 = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(9.92), Inches(1.35), Inches(2.54), Inches(2.54))
    halo2.fill.solid()
    halo2.fill.fore_color.rgb = RGBColor(0x3C, 0x4B, 0x49)
    halo2.line.color.rgb = RGBColor(0x6D, 0x8F, 0x82)
    halo2.line.width = Pt(1.0)

    # 3D 暖色几何心形 PNG（透明底，自然 1:1 比例）
    add_logo(s1, 10.17, 1.60, 2.04, logo_path)

    add_text(s1, 9.35, 3.88, 3.68, 0.44, BRAND_NAME, size_pt=24, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    add_text(s1, 9.35, 4.34, 3.68, 0.30, BRAND_SUB, size_pt=12.5, color=SAGE_LIGHT, align=PP_ALIGN.CENTER)

    # 右侧 3 个核心亮点徽章
    for idx, kw in enumerate(["温暖纸感 · 去评判化 UI", "高频打卡 · 回顾小记闭环", "PC 全栈 + 手机独立网页版"]):
        pill = add_rect(
            s1,
            9.62,
            4.96 + idx * 0.60,
            3.14,
            0.44,
            RGBColor(0x2F, 0x3B, 0x3E),
            SAGE_LIGHT,
            line_pt=0.9,
            rounded=True,
        )
        p = pill.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = kw
        set_run_font(r, 12, bold=True, color=TEXT_LIGHT)

    # 左侧主标题与元数据
    add_rect(s1, 0.78, 1.32, 1.25, 0.075, APRICOT)
    add_text(s1, 0.78, 1.50, 7.6, 0.38, f"{BRAND_NAME} · 本科毕业设计（论文）答辩汇报", size_pt=15, bold=True, color=APRICOT)
    add_text(
        s1,
        0.78,
        2.06,
        7.9,
        1.72,
        "面向考公考研群体的\n压力画像与心理预警系统的设计与实现",
        size_pt=32,
        bold=True,
        color=WHITE,
        line_spacing=1.28,
    )
    add_text(
        s1,
        0.78,
        3.92,
        7.9,
        0.50,
        "Vue 3  ·  FastAPI  ·  MySQL 5.7/8.0 + SQLite 双模  ·  纯前端独立部署版",
        size_pt=13.5,
        color=SAGE_LIGHT,
    )

    add_rect(s1, 0.78, 4.92, 7.55, 1.72, RGBColor(0x34, 0x40, 0x43), RGBColor(0x52, 0x67, 0x63), line_pt=0.9, rounded=True)
    add_text(
        s1,
        1.08,
        5.12,
        3.6,
        1.32,
        "学    校：中北大学\n学    院：软件学院\n专    业：软件工程",
        size_pt=13.5,
        color=TEXT_LIGHT,
        line_spacing=1.65,
    )
    add_text(
        s1,
        4.65,
        5.12,
        3.5,
        1.32,
        "汇报人：[学生姓名]（暂定）\n指导教师：[指导教师]（暂定）\n日    期：[2026年12月]（暂定）",
        size_pt=13.5,
        color=TEXT_LIGHT,
        line_spacing=1.65,
    )

    # ================================================================
    # 第 2 页：汇报目录
    # ================================================================
    s2 = prs.slides.add_slide(blank)
    add_chrome(s2, 2, "CONTENTS", "汇报目录", logo_path)

    toc_items = [
        ("01", "选题背景与研究现状", "考公考研痛点 · 研究意义 · 国内外现状与切入点", "第 3 - 5 页", SLATE_DARK),
        ("02", "核心功能与体验升级", "三端 23 项蓝图 · 默认打卡与回顾小记 · 呼吸球与双纯音乐", "第 6 页", SAGE),
        ("03", "业务流程与多端架构", "PC 全栈版（Vue 3 + FastAPI）+ 手机端独立网页版双覆盖", "第 7 页", BLUE_ACCENT),
        ("04", "重点难点与设计亮点", "五维压力画像 · 四级预警与页内引导 · 温暖纸感 UI 与隐私安全", "第 8 - 10 页", SAGE),
        ("05", "工程进度与预期成果", "24 表 / 92 API / 24 视图页面 · 16 周计划 · 多端成果与创新", "第 11 - 14 页", APRICOT),
    ]
    for i, (num, title, desc, pages, col) in enumerate(toc_items):
        y = 1.52 + i * 1.02
        add_card(s2, 1.05, y, 11.23, 0.84, accent_color=col, accent_top=False)
        badge = add_rect(s2, 1.32, y + 0.16, 0.72, 0.52, col, None, rounded=True)
        p = badge.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = num
        set_run_font(r, 17, bold=True, color=WHITE)
        add_text(s2, 2.25, y + 0.12, 4.6, 0.34, title, size_pt=17, bold=True, color=SLATE_DARK)
        add_text(s2, 2.25, y + 0.48, 7.8, 0.28, desc, size_pt=12, color=TEXT_MUTED)
        add_text(s2, 10.45, y + 0.25, 1.55, 0.34, pages, size_pt=12.5, bold=True, color=SAGE_DEEP, align=PP_ALIGN.RIGHT)

    # ================================================================
    # 第 3 页：选题背景与考公考研群体痛点
    # ================================================================
    s3 = prs.slides.add_slide(blank)
    add_chrome(s3, 3, "01 选题背景", "选题背景：考公考研群体面临的四大心理痛点", logo_path)

    pains = [
        ("01", "备考周期漫长 · 负荷累积", "备考普遍跨越 6～18 个月\n长期处于自习室与宿舍两点一线封闭状态，易诱发慢性学业倦怠。", SLATE_DARK),
        ("02", "录取不确定 · 期望失衡", "竞争激烈、模考分数起伏波动\n二战/三战沉没成本递增，引发强烈时间焦虑与自我效能滑坡。", BLUE_ACCENT),
        ("03", "躯体化明显 · 求助隐匿", "常见失眠、早醒、心悸、疲惫等反应\n受“唯努力论”与病耻感影响，多数考生隐瞒情绪、不愿主动求助。", RISK_ORANGE),
        ("04", "传统干预滞后 · 被动等待", "现有平台多为一年一度通识普查\n无法在模考滑坡、冲刺失眠等高危节点做到动态捕捉与即时响应。", RISK_RED),
    ]
    coords = [(0.55, 1.48), (6.80, 1.48), (0.55, 3.68), (6.80, 3.68)]
    for (num, heading, body, col), (x, y) in zip(pains, coords):
        add_card(s3, x, y, 5.98, 1.92, accent_color=col)
        nb = add_rect(s3, x + 0.26, y + 0.28, 0.62, 0.44, col, None, rounded=True)
        p = nb.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = num
        set_run_font(r, 15, bold=True, color=WHITE)
        add_text(s3, x + 1.02, y + 0.29, 4.6, 0.42, heading, size_pt=17, bold=True, color=SLATE_DARK)
        add_text(s3, x + 0.28, y + 0.90, 5.42, 0.88, body, size_pt=13, color=TEXT_MAIN, line_spacing=1.42)

    add_rect(s3, 0.55, 5.92, 12.23, 0.82, SLATE_DARK, None, rounded=True)
    add_text(
        s3,
        0.85,
        6.08,
        11.6,
        0.52,
        f"核心驱动：打造「{BRAND_NAME}」——垂直于考公考研场景、温暖低门槛、支持多端随手记录与闭环预警的压力管理平台。",
        size_pt=14,
        bold=True,
        color=WHITE,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )

    # ================================================================
    # 第 4 页：研究意义与建设目标
    # ================================================================
    s4 = prs.slides.add_slide(blank)
    add_chrome(s4, 4, "01 研究意义", "研究意义：从“被动冷漠筛查”迈向“温暖高频觉察与闭环守护”", logo_path)

    add_card(s4, 0.55, 1.48, 5.92, 4.25, accent_color=SLATE_DARK)
    add_text(s4, 0.88, 1.78, 5.2, 0.42, "理论与方法学意义", size_pt=18, bold=True, color=SLATE_DARK)
    add_bullets(
        s4,
        0.88,
        2.38,
        5.25,
        3.1,
        [
            "垂类多源心理建模：融合备考阶段、学习时长、睡眠节律、模考波动与标准化量表主观指标。",
            "区分备考心理亚型：刻画“高负荷高掌控”与“低负荷重焦虑”差异，提升画像解释力。",
            "动态分级预警范式：结合滑动时间窗口、连续偏高温和引导与高危熔断规则实现早发现。",
        ],
        size_pt=13.5,
        space_after_pt=12,
        bullet_color=SLATE_DARK,
    )

    add_card(s4, 6.86, 1.48, 5.92, 4.25, accent_color=SAGE)
    add_text(s4, 7.19, 1.78, 5.2, 0.42, "工程与多端应用价值", size_pt=18, bold=True, color=SAGE_DEEP)
    add_bullets(
        s4,
        7.19,
        2.38,
        5.25,
        3.1,
        [
            "低阻力自助觉察：温暖纸感去评判化界面、默认高频打卡+回顾小记，配呼吸球与纯音乐减压。",
            "咨询端闭环运转：打通“触发 → 派单 → 排班 → 访谈 → 降级/结案/转介”，杜绝台账脱节。",
            "PC + 手机随时可用：全栈版支撑完整管理治理，独立网页版让考生手机浏览器点开即用。",
        ],
        size_pt=13.5,
        space_after_pt=12,
        bullet_color=SAGE,
    )

    add_rect(s4, 0.55, 6.02, 4.65, 0.72, RGBColor(0xEE, 0xE8, 0xDE), BORDER, rounded=True)
    add_text(s4, 0.75, 6.13, 4.25, 0.5, "传统模式：年度普查 · 冰冷表格 · 被动等挂号", size_pt=12, bold=True, color=TEXT_MUTED, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_text(s4, 5.32, 6.12, 0.55, 0.5, "➜", size_pt=20, bold=True, color=SAGE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_rect(s4, 5.95, 6.02, 6.83, 0.72, SAGE_SOFT, SAGE, line_pt=1.2, rounded=True)
    add_text(s4, 6.15, 6.13, 6.43, 0.5, f"{BRAND_NAME}：温暖纸感 · 高频打卡 · 动态预警 · 闭环干预 · 多端可达", size_pt=12.5, bold=True, color=SLATE_DARK, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # ================================================================
    # 第 5 页：国内外研究现状与切入点
    # ================================================================
    s5 = prs.slides.add_slide(blank)
    add_chrome(s5, 5, "01 研究现状", "国内外研究现状综述与本课题切入点", logo_path)

    cols = [
        (
            "心理量表测评信息化",
            SLATE_DARK,
            "国外：广泛使用 PSS-10 / GAD-7 / PHQ-9 在线施测与生态瞬时评估（EMA）捕捉日常情绪波动。",
            "国内：高校普及 SCL-90 / UPI 在线普查系统，但题目偏冗长且多以“学期/年”为周期。",
            "缺口：缺少低负担日常打卡与量表温和联动。",
        ),
        (
            "用户画像与特征建模",
            BLUE_ACCENT,
            "国外：结合 LMS 学习时长与论坛文本情感进行学业倦怠建模。",
            "国内：多依托一卡通就餐、门禁等校园行为反演生活规律度。",
            "缺口：缺少备考阶段、模考波动等特异性融合。",
        ),
        (
            "心理危机预警与闭环",
            SAGE,
            "国外：推行 MTSS 多层级支持体系，配套工单分流与预约调度工具。",
            "国内：高校构建四级防控体系，但信息化常止步于“生成名单台账”。",
            "缺口：预警、干预、隐私与手机端易用性割裂。",
        ),
    ]
    for i, (heading, col, abroad, domestic, gap) in enumerate(cols):
        x = 0.55 + i * 4.18
        add_card(s5, x, 1.48, 3.88, 3.82, accent_color=col)
        add_text(s5, x + 0.24, 1.74, 3.4, 0.38, heading, size_pt=15.5, bold=True, color=col)
        add_text(s5, x + 0.24, 2.26, 3.4, 0.98, abroad, size_pt=12, color=TEXT_MAIN, line_spacing=1.35)
        add_text(s5, x + 0.24, 3.30, 3.4, 0.98, domestic, size_pt=12, color=TEXT_MAIN, line_spacing=1.35)
        add_rect(s5, x + 0.20, 4.44, 3.48, 0.66, RISK_ORANGE_BG, None, rounded=True)
        add_text(s5, x + 0.30, 4.50, 3.28, 0.54, gap, size_pt=11.3, bold=True, color=RISK_ORANGE_TEXT, valign=MSO_ANCHOR.MIDDLE)

    add_card(s5, 0.55, 5.56, 12.23, 1.18, accent_color=SAGE, bg_color=SAGE_SOFT, border_color=SAGE, accent_top=False)
    add_text(s5, 0.90, 5.72, 2.2, 0.38, "本课题切入点", size_pt=15.5, bold=True, color=SAGE_DEEP)
    add_text(
        s5,
        0.90,
        6.10,
        11.6,
        0.48,
        "温暖去评判化高频打卡  +  主客观五维画像融合  +  7 天窗口与页内温和引导  +  PC 全栈 & 手机独立网页版多端覆盖",
        size_pt=13.2,
        bold=True,
        color=SLATE_DARK,
    )

    # ================================================================
    # 第 6 页：核心功能全景与定稿体验亮点
    # ================================================================
    s6 = prs.slides.add_slide(blank)
    add_chrome(s6, 6, "02 功能蓝图", "系统核心功能全景：三大角色与最新体验定稿", logo_path)

    roles = [
        (
            "考生端（C端） · 10 项 + 回顾小记",
            SAGE,
            [
                "默认首页：压力打卡 + 同页统计（高频优先）",
                "回顾小记：独立月历视图，含「记」标与详情回看",
                "温和引导：连续 3 天压力偏高触发页内测评提示",
                "量表测评：PSS-10 / GAD-7 / PHQ-9 与 PDF 报告",
                "放松训练：可交互 3D 呼吸球 + 双纯音乐（30%音量）",
                "  轻律钢琴 / 海畔钢琴，无缝循环与淡入淡出",
                "作息与模考：手动录入 + UTF-8 CSV 批量导入",
                "五维画像与趋势：按需查看雷达图与阶段曲线",
                "咨询预约与消息推送 · 三级自主隐私授权",
            ],
        ),
        (
            "咨询师 / 干预端 · 4 项",
            BLUE_ACCENT,
            [
                "1. 预警名单与干预任务派发认领\n    均衡派单 · 动态隐私脱敏过滤",
                "2. 咨询师排班与预约调度管理\n    同日时段防重叠 · 每日限约一次",
                "3. 干预过程记录与闭环状态跟踪\n    待回访 / 降级 / 结案时间轴留痕",
                "4. 危机事件一键上报与转介联动\n    同步向全部管理员推送高敏告警",
            ],
        ),
        (
            "系统管理端（后台） · 9 项",
            SLATE_DARK,
            [
                "1. 量表库与测评题库版本管理",
                "2. 评分模型权重与在线试算沙盒",
                "3. 预警阈值与四级动态策略配置",
                "4. 压力画像标签体系字典管理",
                "5. 群体心理态势看板（6 合 1 大屏）",
                "6. 隐私分级与 RBAC 权限矩阵管控",
                "7. 全面字段脱敏与高敏操作审计",
                "8. 干预资源与课程内容上下架管理",
                "9. 报表统计分析与 CSV/PDF 导出",
            ],
        ),
    ]
    for i, (heading, col, items) in enumerate(roles):
        x = 0.55 + i * 4.18
        add_card(s6, x, 1.48, 3.88, 5.24, accent_color=col)
        hdr = add_rect(s6, x + 0.16, 1.66, 3.56, 0.48, col, None, rounded=True)
        p = hdr.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = heading
        set_run_font(r, 13.5, bold=True, color=WHITE)
        add_bullets(s6, x + 0.22, 2.30, 3.44, 4.25, items, size_pt=11.3, space_after_pt=6.8, bullet_char="▪ ", bullet_color=col)

    # ================================================================
    # 第 7 页：核心业务流程与多端技术架构（PC 全栈 + 手机独立网页版）
    # ================================================================
    s7 = prs.slides.add_slide(blank)
    add_chrome(s7, 7, "03 多端架构", "核心业务闭环流程与 PC / 手机双模技术架构", logo_path)

    # 上部业务闭环流程条
    add_text(s7, 0.55, 1.26, 3.5, 0.28, "全流程业务闭环", size_pt=12.8, bold=True, color=SLATE_DARK)
    flow_steps = [
        ("高频采集", "打卡/小记/量表", SLATE_DARK),
        ("五维画像", "归一化/贴标签", BLUE_ACCENT),
        ("动态预警", "温和引导/四级", RISK_ORANGE),
        ("闭环干预", "派单/排班/访谈", SAGE),
        ("多端治理", "大屏/脱敏/审计", SLATE_DARK),
    ]
    for i, (t, sub, col) in enumerate(flow_steps):
        x = 0.55 + i * 2.50
        add_rect(s7, x, 1.58, 2.18, 0.74, col, None, rounded=True)
        add_text(s7, x + 0.08, 1.63, 2.02, 0.32, t, size_pt=13.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        add_text(s7, x + 0.08, 1.96, 2.02, 0.26, sub, size_pt=10.8, color=TEXT_LIGHT, align=PP_ALIGN.CENTER)
        if i < len(flow_steps) - 1:
            add_text(s7, x + 2.19, 1.74, 0.30, 0.40, "➜", size_pt=15, bold=True, color=SAGE, align=PP_ALIGN.CENTER)

    # 下部左右双模部署架构对比
    add_text(s7, 0.55, 2.56, 5.5, 0.28, "双模部署架构：PC 全栈版 + 手机端独立网页版", size_pt=12.8, bold=True, color=SLATE_DARK)

    # 左：PC 桌面端全栈版（四层）
    add_card(s7, 0.55, 2.92, 7.62, 3.82, accent_color=SLATE_DARK)
    add_text(s7, 0.82, 3.12, 7.1, 0.34, "桌面端全栈版（完整三端协同 · 支持毕业答辩与校内落地）", size_pt=13.5, bold=True, color=SLATE_DARK)
    layers = [
        ("表现层 Vue 3", SAGE, "24 个响应式视图 · Element Plus · ECharts 5 · 温暖纸感设计令牌"),
        ("安全与网关层", BLUE_ACCENT, "CORS 统一响应 · JWT + RBAC 三端隔离 · 字段动态脱敏 · 审计留痕"),
        ("业务服务层", SLATE_DARK, "FastAPI 异步框架 · 92 个 RESTful API · 画像融合/预警/预约防冲突"),
        ("双模存储层", APRICOT, "MySQL 5.7/8.0（24 表全中文注释） / SQLite 免安装双模 + Redis 兜底"),
    ]
    for r_i, (lname, col, desc) in enumerate(layers):
        ly = 3.58 + r_i * 0.74
        add_rect(s7, 0.82, ly, 1.66, 0.58, col, None, rounded=True)
        add_text(s7, 0.86, ly + 0.08, 1.58, 0.42, lname, size_pt=11.3, bold=True, color=WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_rect(s7, 2.62, ly, 5.26, 0.58, BG_PAPER, BORDER, line_pt=0.6, rounded=True)
        add_text(s7, 2.80, ly + 0.08, 4.92, 0.42, desc, size_pt=11.0, color=TEXT_MAIN, valign=MSO_ANCHOR.MIDDLE)

    # 右：手机端独立网页版（静态部署零后端）
    add_card(s7, 8.42, 2.92, 4.36, 3.82, accent_color=SAGE, bg_color=SAGE_SOFT, border_color=SAGE)
    add_text(s7, 8.68, 3.12, 3.84, 0.34, "手机端独立网页版（零后端）", size_pt=13.5, bold=True, color=SAGE_DEEP)
    mobile_items = [
        "环境开关：VITE_STANDALONE_MODE=true",
        "本地存储：localStorage 持久化打卡/小记/测评",
        "静态路由：Hash 路由，刷新零 404",
        "相对资源：./logo.png 与 ./audio/*.mp3",
        "内置体验：一键以考生身份进入，预置 13 天数据",
        "公网发布：dist-standalone（17.16 MB）",
        "  支持 Netlify Drop / Cloudflare Pages / Vercel",
    ]
    add_bullets(s7, 8.68, 3.58, 3.84, 2.48, mobile_items, size_pt=11.2, space_after_pt=6.5, bullet_char="✓ ", bullet_color=SAGE_DEEP)
    add_rect(s7, 8.68, 6.06, 3.84, 0.48, WHITE, SAGE, line_pt=0.8, rounded=True)
    add_text(s7, 8.76, 6.12, 3.68, 0.36, "不依赖电脑开机 · 手机浏览器随时随地打开", size_pt=10.8, bold=True, color=SAGE_DEEP, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # ================================================================
    # 第 8 页：重点难点① —— 五维压力画像模型（原生可编辑雷达图）
    # ================================================================
    s8 = prs.slides.add_slide(blank)
    add_chrome(s8, 8, "04 重点难点", "重点难点①：多源异构数据融合与五维压力画像模型", logo_path)

    add_card(s8, 0.55, 1.48, 5.95, 1.66, accent_color=RISK_ORANGE)
    add_text(s8, 0.82, 1.68, 5.4, 0.32, "难点与对策", size_pt=14.5, bold=True, color=RISK_ORANGE_TEXT)
    add_text(
        s8,
        0.82,
        2.06,
        5.42,
        0.92,
        "难点：量表分、打卡、学时与睡眠量纲各异，难以直接权衡。\n对策：Min-Max 归一化至 [0,100]，逆向维度 100-X 转换后投影。",
        size_pt=11.8,
        color=TEXT_MAIN,
        line_spacing=1.42,
    )

    add_card(s8, 0.55, 3.30, 5.95, 1.98, accent_color=SLATE_DARK)
    add_text(s8, 0.82, 3.50, 5.4, 0.32, "核心融合公式（支持管理端动态调权）", size_pt=14.5, bold=True, color=SLATE_DARK)
    add_rect(s8, 0.82, 3.92, 5.4, 0.68, SAGE_SOFT, SAGE, line_pt=0.8, rounded=True)
    add_text(
        s8,
        0.92,
        3.98,
        5.2,
        0.56,
        "综合压力指数 = w1·学业负荷 + w2·时间焦虑 + w3·(100-自我效能)\n                    + w4·躯体症状 + w5·(100-社会支持)",
        size_pt=11.2,
        bold=True,
        color=SLATE_DARK,
        valign=MSO_ANCHOR.MIDDLE,
    )
    add_text(
        s8,
        0.82,
        4.74,
        5.42,
        0.34,
        "默认权重：0.25 / 0.25 / 0.20 / 0.15 / 0.15 ｜ 量表 55% + 行为 45%",
        size_pt=11.2,
        color=TEXT_MUTED,
    )

    add_card(s8, 0.55, 5.44, 5.95, 1.28, accent_color=SAGE)
    add_text(s8, 0.82, 5.66, 5.4, 0.32, "按需展示 + 双模式重算与动态标签", size_pt=14, bold=True, color=SAGE_DEEP)
    add_text(
        s8,
        0.82,
        6.04,
        5.4,
        0.52,
        "日常打卡优先避免信息过载；需要时点击“查看完整压力画像”，支持上次快照叠加对比与自动匹配动态压力标签。",
        size_pt=11.5,
        color=TEXT_MAIN,
        line_spacing=1.35,
    )

    # 右侧：原生 PPT 五维雷达图（采用最终鼠尾草绿与落日暖橙配色）
    add_card(s8, 6.80, 1.48, 5.98, 5.24, accent_color=SAGE)
    add_text(s8, 7.10, 1.72, 5.38, 0.36, "五维压力画像雷达图示例（考公 vs 考研）", size_pt=14.5, bold=True, color=SLATE_DARK)
    chart_data = CategoryChartData()
    chart_data.categories = ["学业负荷", "时间焦虑", "自我效能", "躯体症状", "社会支持"]
    chart_data.add_series("考研冲刺示例", (84, 82, 36, 76, 44))
    chart_data.add_series("考公稳健示例", (58, 56, 59, 48, 68))

    radar_frame = s8.shapes.add_chart(
        XL_CHART_TYPE.RADAR_FILLED, Inches(7.05), Inches(2.18), Inches(5.48), Inches(4.02), chart_data
    )
    chart = radar_frame.chart
    chart.has_title = False
    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart.legend.include_in_layout = False
    chart.legend.font.name = FONT_FAMILY
    chart.legend.font.size = Pt(10.5)
    chart.category_axis.tick_labels.font.name = FONT_FAMILY
    chart.category_axis.tick_labels.font.size = Pt(10.5)
    chart.category_axis.tick_labels.font.bold = True
    chart.category_axis.tick_labels.font.color.rgb = SLATE_DARK
    chart.value_axis.minimum_scale = 0
    chart.value_axis.maximum_scale = 100
    chart.value_axis.major_unit = 25
    chart.value_axis.tick_labels.font.name = FONT_FAMILY
    chart.value_axis.tick_labels.font.size = Pt(8)
    chart.value_axis.tick_labels.font.color.rgb = TEXT_MUTED
    plot = chart.plots[0]
    plot.series[0].format.fill.solid()
    plot.series[0].format.fill.fore_color.rgb = RISK_ORANGE
    plot.series[0].format.line.color.rgb = RISK_ORANGE
    plot.series[1].format.fill.solid()
    plot.series[1].format.fill.fore_color.rgb = SAGE
    plot.series[1].format.line.color.rgb = SAGE
    add_text(s8, 7.10, 6.26, 5.38, 0.32, "注：数值来源于系统演示快照数据（0-100 百分制，原生可编辑图表）。", size_pt=10, color=TEXT_MUTED, align=PP_ALIGN.CENTER)

    # ================================================================
    # 第 9 页：重点难点② —— 四级高辨识预警、页内引导与闭环状态机
    # ================================================================
    s9 = prs.slides.add_slide(blank)
    add_chrome(s9, 9, "04 重点难点", "重点难点②：四级高辨识预警、温和引导与闭环状态机", logo_path)

    levels = [
        ("0 级 · 平稳", "压力 1-4 / 指数 < 60", "鼠尾草绿 #5D8A7B\n常态鼓励，保持节奏", "低侵入日常记录", RISK_GREEN, RISK_GREEN, RISK_GREEN_BG),
        ("1 级 · 轻度关注", "压力 5-6 / 60-74 分", "暖琥珀黄 #D9A441\n温和关怀与呼吸建议", "轻度波动早察觉", RISK_YELLOW, RISK_YELLOW_TEXT, RISK_YELLOW_BG),
        ("2 级 · 中度预警", "压力 7-8 / 75-84 分\n或连续 3 天偏高", "落日暖橙 #E66E2E\n页内引导测评 + 派单", "与高风险一眼分明", RISK_ORANGE, RISK_ORANGE_TEXT, RISK_ORANGE_BG),
        ("3 级 · 高风险", "压力 9-10 / ≥ 85 分\n或 PHQ-9 第9题命中", "深朱红 #C0392B\n熔断置顶 + 12356 热线", "最高优先级守护", RISK_RED, RISK_RED, RISK_RED_BG),
    ]
    for i, (lv_title, cond, action, note, bar_c, txt_c, bg) in enumerate(levels):
        x = 0.55 + i * 3.12
        add_card(s9, x, 1.48, 2.86, 2.52, accent_color=bar_c, bg_color=bg, border_color=bar_c)
        add_text(s9, x + 0.18, 1.68, 2.50, 0.36, lv_title, size_pt=15.5, bold=True, color=txt_c)
        add_text(s9, x + 0.18, 2.12, 2.50, 0.58, f"触发：{cond}", size_pt=11.0, bold=True, color=TEXT_MAIN, line_spacing=1.3)
        add_text(s9, x + 0.18, 2.74, 2.50, 0.68, action, size_pt=11.0, color=TEXT_MAIN, line_spacing=1.32)
        add_text(s9, x + 0.18, 3.56, 2.50, 0.28, note, size_pt=10.5, bold=True, color=txt_c)

    # 中部：连续 3 天压力偏高 → 页内温和引导提示条（设计亮点）
    add_rect(s9, 0.55, 4.16, 12.23, 0.58, NOTE_TINT, APRICOT, line_pt=0.8, rounded=True)
    add_text(
        s9,
        0.82,
        4.23,
        11.7,
        0.44,
        "日常联动机制：连续 3 天压力值偏高 → 打卡页顶部平滑呈现低打扰提示卡片（非弹窗、去标签化措辞），支持「去测评」或「暂不（localStorage 当天忽略）」。",
        size_pt=11.4,
        bold=True,
        color=TEXT_MAIN,
        valign=MSO_ANCHOR.MIDDLE,
    )

    # 下部：工单闭环状态机
    add_card(s9, 0.55, 4.90, 12.23, 1.88, accent_color=SLATE_DARK)
    add_text(s9, 0.85, 5.08, 8.5, 0.32, "咨询师端预警工单标准闭环状态机（已通过单元测试验证）", size_pt=14, bold=True, color=SLATE_DARK)

    states = [
        ("0 待派发", RGBColor(0x7C, 0x73, 0x69)),
        ("1 待认领", BLUE_ACCENT),
        ("2 干预中", RISK_ORANGE),
        ("3 待回访", RISK_YELLOW),
        ("4 已降级", RISK_GREEN),
        ("5 已结案\n(终态)", SLATE_DARK),
        ("6 已转介\n(终态)", RISK_RED),
    ]
    for i, (st_label, col) in enumerate(states):
        sx = 0.88 + i * 1.66
        add_rect(s9, sx, 5.52, 1.38, 0.70, col, None, rounded=True)
        add_text(s9, sx + 0.04, 5.58, 1.30, 0.58, st_label, size_pt=11.2, bold=True, color=WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        if i < 5:
            add_text(s9, sx + 1.38, 5.66, 0.28, 0.36, "→", size_pt=15, bold=True, color=TEXT_MUTED, align=PP_ALIGN.CENTER)
        elif i == 5:
            add_text(s9, sx + 1.38, 5.66, 0.28, 0.36, "/", size_pt=15, bold=True, color=TEXT_MUTED, align=PP_ALIGN.CENTER)

    add_text(
        s9,
        0.88,
        6.34,
        11.5,
        0.30,
        "高危工单支持任意状态直转「6 已转介」并同步告警管理员；终态严禁回退；月历图例同步区分「含日常小记 #F2E3D8」与「未打卡 #DCD7D0」。",
        size_pt=10.8,
        color=TEXT_MUTED,
    )

    # ================================================================
    # 第 10 页：重点难点③ —— 温暖纸感去评判化 UI 与隐私安全三道防线
    # ================================================================
    s10 = prs.slides.add_slide(blank)
    add_chrome(s10, 10, "04 体验与安全", "重点难点③：温暖纸感去评判化 UI 与三道隐私安全防线", logo_path)

    # 左侧：动态脱敏规则对照表
    add_card(s10, 0.55, 1.48, 6.20, 4.18, accent_color=SLATE_DARK)
    add_text(s10, 0.84, 1.72, 5.6, 0.36, "全面字段脱敏规则与实测效果", size_pt=15, bold=True, color=SLATE_DARK)
    t_shape = s10.shapes.add_table(7, 3, Inches(0.80), Inches(2.20), Inches(5.68), Inches(3.15))
    tbl = t_shape.table
    tbl.columns[0].width = Inches(1.42)
    tbl.columns[1].width = Inches(2.08)
    tbl.columns[2].width = Inches(2.18)
    rows_data = [
        ("敏感字段", "原始样例", "接口脱敏输出"),
        ("真实姓名", "张明远 / 欧阳雪", "张* / 欧阳*"),
        ("手机号码", "13800138001", "138****8001"),
        ("电子邮箱", "zmy@example.edu.cn", "z***@example.edu.cn"),
        ("紧急联系人", "欧阳军 / 13700137007", "欧阳* / 137****7007"),
        ("日常小记正文", "昨晚失眠到三点...", "按授权级别 0/1/2 过滤"),
        ("量表原始作答", "{\"1\":3,\"9\":1}", "非授权隐藏并返回原因"),
    ]
    for r_idx, row_vals in enumerate(rows_data):
        for c_idx, val in enumerate(row_vals):
            is_hdr = r_idx == 0
            bg = SLATE_DARK if is_hdr else (WHITE if r_idx % 2 == 1 else BG_PAPER)
            fg = WHITE if is_hdr else (SAGE_DEEP if c_idx == 2 else TEXT_MAIN)
            build_table_cell(tbl.cell(r_idx, c_idx), val, bg, fg, size_pt=11, bold=(is_hdr or c_idx == 2))

    # 右侧：温暖纸感 UI + 三道安全防线卡片
    right_cards = [
        ("温暖纸感 · 去评判化 UI 与减压交互", APRICOT, "燕麦纸感底色 + 无边框暖白卡片 + 3D 几何心形 Logo；文案平实克制，可交互 3D 呼吸球搭配两首本地纯音乐（默认 30% 音量）。"),
        ("第一道防线：三级自主隐私授权", SAGE, "0-私密（仅本人可见） · 1-预警触发可见（橙/红预警解封供救助） · 2-完全授权（协助面谈）。"),
        ("第二/三道防线：RBAC 隔离与操作审计", BLUE_ACCENT, "三端细粒度校验，管理端仅输出聚合统计；登录、改权限、查阅个案、改阈值与导出 CSV 全量留痕。"),
    ]
    for i, (title_d, col, desc_d) in enumerate(right_cards):
        dy = 1.48 + i * 1.45
        add_card(s10, 7.05, dy, 5.73, 1.28, accent_color=col, accent_top=False)
        add_text(s10, 7.34, dy + 0.16, 5.20, 0.34, title_d, size_pt=13.8, bold=True, color=SLATE_DARK if col == APRICOT else col)
        add_text(s10, 7.34, dy + 0.54, 5.20, 0.60, desc_d, size_pt=11.6, color=TEXT_MAIN, line_spacing=1.34)

    add_rect(s10, 0.55, 5.92, 12.23, 0.80, RISK_RED_BG, RISK_RED, line_pt=1.0, rounded=True)
    add_text(
        s10,
        0.85,
        6.04,
        11.6,
        0.56,
        "专业伦理与免责边界：本系统仅用于备考阶段心理状态自我觉察与支持性疏导，不得替代正规医疗机构诊断；高危预警显式提供 12356 / 400-161-9995 援助热线。",
        size_pt=12.4,
        bold=True,
        color=RISK_RED,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )

    # ================================================================
    # 第 11 页：数据库设计与实际工程进度（更新至 24 视图 + 多端发布）
    # ================================================================
    s11 = prs.slides.add_slide(blank)
    add_chrome(s11, 11, "05 工程进度", "数据库设计与多端最终定稿进度（PC + 手机均已发布）", logo_path)

    kpis = [
        ("24", "张规范数据表", "全表全字段中文注释", SLATE_DARK),
        ("92", "个 RESTful API", "全异步 · Pydantic 校验", BLUE_ACCENT),
        ("24", "个前端视图页面", "含回顾小记月历页", SAGE),
        ("16", "项 pytest 单测", "100% 全部绿灯通过", RISK_GREEN),
        ("17.16 MB", "手机独立网页版", "dist-standalone 零后端", RISK_ORANGE),
    ]
    for i, (num, label, sub, col) in enumerate(kpis):
        kx = 0.55 + i * 2.49
        add_card(s11, kx, 1.44, 2.28, 1.32, accent_color=col)
        add_text(s11, kx + 0.08, 1.60, 2.12, 0.52, num, size_pt=25.5, bold=True, color=col, align=PP_ALIGN.CENTER)
        add_text(s11, kx + 0.08, 2.14, 2.12, 0.28, label, size_pt=12, bold=True, color=TEXT_MAIN, align=PP_ALIGN.CENTER)
        add_text(s11, kx + 0.08, 2.42, 2.12, 0.26, sub, size_pt=10, color=TEXT_MUTED, align=PP_ALIGN.CENTER)

    # 左下：6 大业务域 24 表概览
    add_card(s11, 0.55, 3.00, 6.45, 3.74, accent_color=SLATE_DARK)
    add_text(s11, 0.85, 3.22, 5.8, 0.36, "数据库 6 大业务域（24 张表 · MySQL/SQLite 双兼容）", size_pt=14.2, bold=True, color=SLATE_DARK)
    domains = [
        ("用户与 RBAC 权限域（5表）", "sys_user / role / permission / user_role / role_permission"),
        ("心理量表与测评域（4表）", "scale_info / question / norm_rule / assessment_record"),
        ("日常打卡与作息域（2表）", "daily_checkin / study_sleep_log（含 CSV 导入）"),
        ("画像标签与预警域（4表）", "stress_tag / user_stress_profile / warning_rule / scoring_model"),
        ("干预闭环与预约域（5表）", "warning_ticket / schedule / appointment / intervention / referral"),
        ("资源通知与审计域（4表）", "resource_item / practice_log / notification_message / audit_log"),
    ]
    for idx, (dname, dtables) in enumerate(domains):
        dy = 3.68 + idx * 0.49
        add_rect(s11, 0.85, dy + 0.04, 0.10, 0.32, SAGE if idx % 2 == 0 else APRICOT)
        add_text(s11, 1.06, dy, 2.45, 0.36, dname, size_pt=11.3, bold=True, color=SLATE_DARK, valign=MSO_ANCHOR.MIDDLE)
        add_text(s11, 3.48, dy, 3.30, 0.36, dtables, size_pt=9.6, color=TEXT_MUTED, valign=MSO_ANCHOR.MIDDLE)

    # 右下：原生柱状图（三端视图数量分布）
    add_card(s11, 7.28, 3.00, 5.50, 3.74, accent_color=SAGE)
    add_text(s11, 7.56, 3.22, 4.9, 0.36, "前端视图页面构成（共 24 个视图）", size_pt=14.2, bold=True, color=SLATE_DARK)
    bar_data = CategoryChartData()
    bar_data.categories = ["考生端\n(10页)", "管理端\n(9页)", "咨询师端\n(3页)", "登录/403\n(2页)"]
    bar_data.add_series("视图页面数", (10, 9, 3, 2))
    bar_frame = s11.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(7.52), Inches(3.68), Inches(5.02), Inches(2.60), bar_data
    )
    bchart = bar_frame.chart
    bchart.has_title = False
    bchart.has_legend = False
    bplot = bchart.plots[0]
    bplot.has_data_labels = True
    bplot.data_labels.font.name = FONT_FAMILY
    bplot.data_labels.font.size = Pt(12)
    bplot.data_labels.font.bold = True
    bplot.data_labels.font.color.rgb = SLATE_DARK
    bplot.series[0].format.fill.solid()
    bplot.series[0].format.fill.fore_color.rgb = SAGE
    bchart.category_axis.tick_labels.font.name = FONT_FAMILY
    bchart.category_axis.tick_labels.font.size = Pt(10.2)
    bchart.category_axis.tick_labels.font.color.rgb = TEXT_MAIN
    bchart.value_axis.minimum_scale = 0
    bchart.value_axis.maximum_scale = 12
    bchart.value_axis.major_unit = 3
    bchart.value_axis.tick_labels.font.name = FONT_FAMILY
    bchart.value_axis.tick_labels.font.size = Pt(9.5)
    bchart.value_axis.tick_labels.font.color.rgb = TEXT_MUTED
    add_text(s11, 7.56, 6.32, 4.9, 0.28, "已同步产出：PC 免安装绿色包 + 手机端独立网页版部署包。", size_pt=10.3, color=TEXT_MUTED, align=PP_ALIGN.CENTER)

    # ================================================================
    # 第 12 页：16 周进度安排甘特表
    # ================================================================
    s12 = prs.slides.add_slide(blank)
    add_chrome(s12, 12, "05 进度计划", "16 周毕业设计进度安排表（甘特式里程碑规划）", logo_path)

    g_left, g_top = 0.55, 1.48
    phase_w, task_w, wk_w, out_w = 1.90, 3.60, 0.295, 2.01
    row_h = 0.68

    add_rect(s12, g_left, g_top, phase_w, 0.52, SLATE_DARK)
    add_text(s12, g_left + 0.06, g_top + 0.08, phase_w - 0.12, 0.36, "阶段划分", size_pt=12, bold=True, color=WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_rect(s12, g_left + phase_w, g_top, task_w, 0.52, SLATE_DARK)
    add_text(s12, g_left + phase_w + 0.06, g_top + 0.08, task_w - 0.12, 0.36, "核心工作内容", size_pt=12, bold=True, color=WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    for w in range(16):
        wx = g_left + phase_w + task_w + w * wk_w
        add_rect(s12, wx, g_top, wk_w, 0.52, SLATE_DARK, RGBColor(0x45, 0x52, 0x56), line_pt=0.4)
        add_text(s12, wx, g_top + 0.10, wk_w, 0.32, f"{w + 1}", size_pt=9.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_rect(s12, g_left + phase_w + task_w + 16 * wk_w, g_top, out_w, 0.52, SLATE_DARK)
    add_text(s12, g_left + phase_w + task_w + 16 * wk_w + 0.04, g_top + 0.08, out_w - 0.08, 0.36, "里程碑交付物", size_pt=12, bold=True, color=WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    gantt_rows = [
        ("第1阶段\n调研与开题", "文献调研、痛点梳理、需求分析与开题评审", 1, 2, SLATE_DARK, "《开题报告》定稿\n需求规格说明书"),
        ("第2阶段\n架构与库表设计", "双模架构、24 表中文 DDL、画像预警公式", 3, 4, BLUE_ACCENT, "架构设计说明书\ndatabase.sql"),
        ("第3阶段\n后端核心开发", "FastAPI 鉴权、量表评分、画像预警与干预 API", 5, 8, SAGE, "92 个后端接口\nSwagger 在线文档"),
        ("第4阶段\n多端体验与发布", "温暖纸感 24 页、回顾小记、呼吸纯音乐、独立端", 9, 11, APRICOT, "PC 绿色免安装包\n手机独立网页版"),
        ("第5阶段\n测试与调优", "单元测试、脱敏越权实测、移动端适配验证", 12, 13, RISK_ORANGE, "测试分析报告\n优化稳定版本"),
        ("第6阶段\n论文与答辩", "论文撰写、查重修订、导师评审与答辩演练", 14, 16, SLATE_DARK, "毕业论文终稿\n答辩 PPT 与演示"),
    ]
    for r_i, (pname, task, w_start, w_end, bar_col, out_txt) in enumerate(gantt_rows):
        ry = g_top + 0.52 + r_i * row_h
        row_bg = WHITE if r_i % 2 == 0 else BG_PAPER
        add_rect(s12, g_left, ry, phase_w, row_h, row_bg, BORDER, line_pt=0.5)
        add_text(s12, g_left + 0.08, ry + 0.06, phase_w - 0.16, row_h - 0.12, pname, size_pt=11, bold=True, color=SLATE_DARK, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_rect(s12, g_left + phase_w, ry, task_w, row_h, row_bg, BORDER, line_pt=0.5)
        add_text(s12, g_left + phase_w + 0.10, ry + 0.06, task_w - 0.20, row_h - 0.12, task, size_pt=10.8, color=TEXT_MAIN, valign=MSO_ANCHOR.MIDDLE)
        for w in range(16):
            wx = g_left + phase_w + task_w + w * wk_w
            add_rect(s12, wx, ry, wk_w, row_h, row_bg, BORDER, line_pt=0.3)
        bx = g_left + phase_w + task_w + (w_start - 1) * wk_w + 0.02
        bw = (w_end - w_start + 1) * wk_w - 0.04
        add_rect(s12, bx, ry + 0.18, bw, 0.32, bar_col, None, rounded=True)
        add_rect(s12, g_left + phase_w + task_w + 16 * wk_w, ry, out_w, row_h, row_bg, BORDER, line_pt=0.5)
        add_text(s12, g_left + phase_w + task_w + 16 * wk_w + 0.08, ry + 0.06, out_w - 0.16, row_h - 0.12, out_txt, size_pt=10.5, color=TEXT_MAIN, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_card(s12, 0.55, 6.18, 12.23, 0.62, accent_color=SAGE, bg_color=SAGE_SOFT, border_color=SAGE, accent_top=False)
    add_text(
        s12,
        0.86,
        6.28,
        11.6,
        0.42,
        "说明：第 2～4 阶段桌面全栈版、免安装绿色包与手机端独立网页版均已定稿，后续重点打磨实测数据分析与论文（起止日期暂定）。",
        size_pt=12,
        bold=True,
        color=SLATE_DARK,
        valign=MSO_ANCHOR.MIDDLE,
    )

    # ================================================================
    # 第 13 页：预期成果与四大核心创新点
    # ================================================================
    s13 = prs.slides.add_slide(blank)
    add_chrome(s13, 13, "05 成果创新", "预期交付成果与四大核心创新点", logo_path)

    add_card(s13, 0.55, 1.48, 5.20, 5.24, accent_color=SLATE_DARK)
    add_text(s13, 0.88, 1.78, 4.5, 0.38, "预期交付成果", size_pt=17, bold=True, color=SLATE_DARK)
    deliverables = [
        ("1. 双端可运行软件与分发包", "Vue 3 + FastAPI 全栈源码、SQLite 绿色免安装包及 dist-standalone/ 手机独立网页版。"),
        ("2. 规范软件工程文档集", "《开题报告》、24 表中文 DDL、README、使用说明、测试记录与答辩配套脚本。"),
        ("3. 学术论文与答辩材料", "不少于 1.5 万字中北大学本科毕业设计论文、定稿答辩 PPT 与逐页演讲稿。"),
    ]
    for idx, (dt, dd) in enumerate(deliverables):
        dy = 2.40 + idx * 1.38
        add_rect(s13, 0.85, dy, 4.60, 1.12, BG_PAPER, BORDER, rounded=True)
        add_text(s13, 1.06, dy + 0.14, 4.2, 0.32, dt, size_pt=13.5, bold=True, color=SAGE_DEEP)
        add_text(s13, 1.06, dy + 0.50, 4.2, 0.52, dd, size_pt=11.8, color=TEXT_MAIN, line_spacing=1.32)

    innovations = [
        ("创新点一：温暖纸感去评判化 UI", "摒弃冰冷后台风格，以燕麦暖纸、3D 几何心形 Logo、高辨识四级预警色与克制人文文案降低考生心理防御。", APRICOT),
        ("创新点二：高频打卡与回顾小记闭环", "默认聚焦每日打卡+同页统计，配套「回顾小记」月历与连续 3 天压力偏高页内温和引导量表测评。", SAGE),
        ("创新点三：交互 3D 呼吸球与双纯音乐", "融合 4-7-8 呼吸动画、鼠标微视差光泽及两首本地纯音乐（轻律钢琴/海畔钢琴，默认 30% 音量淡入淡出）。", BLUE_ACCENT),
        ("创新点四：PC 全栈 + 手机独立网页版", "既支持 MySQL/SQLite 完整三端闭环与脱敏审计，又支持 localStorage 纯前端静态部署，手机随时随地可用。", SLATE_DARK),
    ]
    for idx, (it, idesc, col) in enumerate(innovations):
        iy = 1.48 + idx * 1.34
        add_card(s13, 6.08, iy, 6.70, 1.18, accent_color=col, accent_top=False)
        add_text(s13, 6.38, iy + 0.16, 6.1, 0.34, it, size_pt=14.8, bold=True, color=SLATE_DARK if col == APRICOT else col)
        add_text(s13, 6.38, iy + 0.54, 6.1, 0.50, idesc, size_pt=11.8, color=TEXT_MAIN, line_spacing=1.32)

    # ================================================================
    # 第 14 页：致谢与 Q&A
    # ================================================================
    s14 = prs.slides.add_slide(blank)
    set_slide_bg(s14, SLATE_DARK)
    add_rect(s14, 0, 0, 8.8, 0.11, SAGE)
    add_rect(s14, 8.8, 0, 4.533, 0.11, APRICOT)
    c1 = s14.shapes.add_shape(MSO_SHAPE.OVAL, Inches(-1.0), Inches(4.6), Inches(3.6), Inches(3.6))
    c1.fill.solid()
    c1.fill.fore_color.rgb = RGBColor(0x34, 0x42, 0x42)
    c1.line.fill.background()
    c2 = s14.shapes.add_shape(MSO_SHAPE.OVAL, Inches(10.9), Inches(-0.9), Inches(3.4), Inches(3.4))
    c2.fill.solid()
    c2.fill.fore_color.rgb = RGBColor(0x3C, 0x48, 0x46)
    c2.line.fill.background()

    add_logo(s14, 6.17, 1.10, 1.00, logo_path)
    add_text(s14, 1.2, 2.26, 10.93, 0.85, "感谢各位老师与评委的聆听！", size_pt=36, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    add_text(s14, 1.2, 3.16, 10.93, 0.48, "恳请各位老师批评指正  ·  Q & A", size_pt=19.5, bold=True, color=APRICOT, align=PP_ALIGN.CENTER)

    add_rect(s14, 4.95, 3.84, 3.43, 0.045, SAGE_LIGHT)

    add_text(
        s14,
        2.0,
        4.18,
        9.33,
        0.95,
        f"{BRAND_NAME} · {BRAND_SUB}\n中北大学 · 软件学院 · 软件工程  ｜  汇报人：[学生姓名]（暂定）  ｜  指导教师：[指导教师]（暂定）",
        size_pt=13.5,
        color=TEXT_LIGHT,
        align=PP_ALIGN.CENTER,
        line_spacing=1.65,
    )

    add_rect(s14, 2.4, 5.66, 8.53, 0.82, RGBColor(0x34, 0x40, 0x43), SAGE_LIGHT, line_pt=0.9, rounded=True)
    add_text(
        s14,
        2.6,
        5.80,
        8.13,
        0.54,
        "提示：本系统测评与画像结果仅作自我觉察与支持性疏导参考，不替代正规医疗诊断。\n全国统一心理援助热线：12356  ｜  希望24热线：400-161-9995",
        size_pt=11.5,
        color=TEXT_LIGHT,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))
    print(f"PPT_GENERATED_OK -> {output_path}（共 {len(prs.slides)} 页）")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    generate_ppt(
        output_path=root / "docs" / "开题答辩PPT.pptx",
        logo_path=root / "frontend" / "public" / "logo.png",
    )
