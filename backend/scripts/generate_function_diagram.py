"""
依据《中北大学毕业设计任务书》与黑白四层层次结构图例模板（系统 → 角色 → 功能模块 → 子功能竖排框），
重新生成并直接覆盖《面向考公考研群体的压力画像与心理预警系统》系统功能结构图。

输出产物（直接覆盖 docs/ 同名文件）：
1. docs/系统功能结构图.png（高清白底黑线，300 DPI，适合直接插入 Word / 论文）
2. docs/系统功能结构图.svg（无损矢量图，支持任意放大与二次编辑）
"""

from __future__ import annotations

import html
from pathlib import Path
from typing import Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFont

# ==================== 视觉与几何常量（1x 逻辑像素，PNG 以 2x 超采样渲染） ====================
SCALE = 2
MARGIN_X = 48
TOP_Y = 46
BOTTOM_MARGIN = 48

ROOT_LINES = ["面向考公考研群体的", "压力画像与心理预警系统"]
ROOT_W = 420
ROOT_H = 88

ROLE_W = 196
ROLE_H = 56
MOD_H = 58
LEAF_W = 48
LEAF_H = 148
LEAF_GAP = 10
MOD_GAP = 26
ROLE_GAP = 42

GAP_ROOT_TO_R_BUS = 30
GAP_R_BUS_TO_ROLE = 28
GAP_ROLE_TO_M_BUS = 30
GAP_M_BUS_TO_MOD = 28
GAP_MOD_TO_L_BUS = 28
GAP_L_BUS_TO_LEAF = 26

BG_COLOR = "#FFFFFF"
STROKE_COLOR = "#000000"
TEXT_COLOR = "#000000"
STROKE_PX = 1.5

FONT_REGULAR_PATH = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD_PATH = r"C:\Windows\Fonts\msyhbd.ttc"

# ==================== 四层系统功能结构（系统 -> 3 角色 -> 9 主模块 -> 29 子功能） ====================
TREE: List[Tuple[str, List[Tuple[str, List[str]]]]] = [
    (
        "考生端",
        [
            ("账号与档案", ["注册登录", "考试类型", "备考作息"]),
            ("测评与记录", ["量表测评", "压力打卡", "回顾小记"]),
            ("画像与预警", ["压力画像", "趋势预警", "报告解读"]),
            ("调适与隐私", ["呼吸训练", "疏导推送", "隐私授权"]),
        ],
    ),
    (
        "心理咨询师端",
        [
            ("派发与预约", ["预警名单", "任务派发", "排班预约"]),
            ("干预与转介", ["过程记录", "闭环跟踪", "危机转介"]),
        ],
    ),
    (
        "系统管理端",
        [
            ("题库与规则", ["量表题库", "评分模型", "预警策略", "标签体系"]),
            ("资源与态势", ["资源管理", "态势看板", "报表导出"]),
            ("权限与安全", ["权限管控", "数据脱敏", "操作审计", "安全测试"]),
        ],
    ),
]


def compute_layout() -> Dict:
    """自底向上精确计算所有节点坐标，保证每一级总线与中心点严格对称对齐。"""
    roles_layout = []
    cur_x = MARGIN_X

    root_y = TOP_Y
    r_bus_y = root_y + ROOT_H + GAP_ROOT_TO_R_BUS
    role_y = r_bus_y + GAP_R_BUS_TO_ROLE
    m_bus_y = role_y + ROLE_H + GAP_ROLE_TO_M_BUS
    mod_y = m_bus_y + GAP_M_BUS_TO_MOD
    l_bus_y = mod_y + MOD_H + GAP_MOD_TO_L_BUS
    leaf_y = l_bus_y + GAP_L_BUS_TO_LEAF
    canvas_h = leaf_y + LEAF_H + BOTTOM_MARGIN

    for r_idx, (role_name, modules) in enumerate(TREE):
        if r_idx > 0:
            cur_x += ROLE_GAP
        role_start_x = cur_x
        mods_layout = []

        for m_idx, (mod_name, leaves) in enumerate(modules):
            if m_idx > 0:
                cur_x += MOD_GAP
            mod_start_x = cur_x
            leaves_layout = []
            for l_idx, leaf_name in enumerate(leaves):
                lx = mod_start_x + l_idx * (LEAF_W + LEAF_GAP)
                leaves_layout.append({
                    "name": leaf_name,
                    "x": lx,
                    "cx": lx + LEAF_W / 2,
                })
            mod_w = len(leaves) * LEAF_W + (len(leaves) - 1) * LEAF_GAP
            cur_x = mod_start_x + mod_w
            mods_layout.append({
                "name": mod_name,
                "x": mod_start_x,
                "w": mod_w,
                "cx": mod_start_x + mod_w / 2,
                "leaves": leaves_layout,
            })

        role_end_x = cur_x
        role_cx = (role_start_x + role_end_x) / 2
        roles_layout.append({
            "name": role_name,
            "x": role_cx - ROLE_W / 2,
            "cx": role_cx,
            "mods": mods_layout,
        })

    canvas_w = cur_x + MARGIN_X
    root_cx = (roles_layout[0]["cx"] + roles_layout[-1]["cx"]) / 2

    return {
        "canvas_w": int(canvas_w),
        "canvas_h": int(canvas_h),
        "root_x": root_cx - ROOT_W / 2,
        "root_y": root_y,
        "root_cx": root_cx,
        "r_bus_y": r_bus_y,
        "role_y": role_y,
        "m_bus_y": m_bus_y,
        "mod_y": mod_y,
        "l_bus_y": l_bus_y,
        "leaf_y": leaf_y,
        "roles": roles_layout,
    }


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    lines: List[str],
    font: ImageFont.FreeTypeFont,
    line_step: float,
    fill: Tuple[int, int, int] = (0, 0, 0),
) -> None:
    """在指定矩形中心点精确居中绘制多行文本。"""
    total_h = (len(lines) - 1) * line_step
    for idx, line in enumerate(lines):
        bb = draw.textbbox((0, 0), line, font=font)
        lw = bb[2] - bb[0]
        lh = bb[3] - bb[1]
        y_center = cy - total_h / 2 + idx * line_step
        draw.text((cx - lw / 2 - bb[0], y_center - lh / 2 - bb[1]), line, font=font, fill=fill)


def render_png(layout: Dict, output_path: Path) -> None:
    """使用 Pillow 2x 超采样绘制纯黑白清晰锐利的四层功能结构图 PNG。"""
    s = SCALE
    img = Image.new("RGB", (layout["canvas_w"] * s, layout["canvas_h"] * s), (255, 255, 255))
    draw = ImageDraw.Draw(img)

    font_root = ImageFont.truetype(FONT_BOLD_PATH, 23 * s)
    font_role = ImageFont.truetype(FONT_BOLD_PATH, 20 * s)
    font_mod = ImageFont.truetype(FONT_BOLD_PATH, 17 * s)
    font_leaf = ImageFont.truetype(FONT_REGULAR_PATH, 17 * s)

    lw = max(2, int(round(STROKE_PX * s)))
    black = (0, 0, 0)
    white = (255, 255, 255)

    # 1. 绘制根节点 -> 角色总线 -> 角色节点连线
    root_cx = layout["root_cx"] * s
    root_bot = (layout["root_y"] + ROOT_H) * s
    r_bus_y = layout["r_bus_y"] * s
    role_y = layout["role_y"] * s
    role_bot = (layout["role_y"] + ROLE_H) * s
    m_bus_y = layout["m_bus_y"] * s
    mod_y = layout["mod_y"] * s
    mod_bot = (layout["mod_y"] + MOD_H) * s
    l_bus_y = layout["l_bus_y"] * s
    leaf_y = layout["leaf_y"] * s

    draw.line([(root_cx, root_bot), (root_cx, r_bus_y)], fill=black, width=lw)
    draw.line([(layout["roles"][0]["cx"] * s, r_bus_y), (layout["roles"][-1]["cx"] * s, r_bus_y)], fill=black, width=lw)

    for role in layout["roles"]:
        rcx = role["cx"] * s
        draw.line([(rcx, r_bus_y), (rcx, role_y)], fill=black, width=lw)
        draw.line([(rcx, role_bot), (rcx, m_bus_y)], fill=black, width=lw)

        mods = role["mods"]
        if len(mods) > 1:
            draw.line([(mods[0]["cx"] * s, m_bus_y), (mods[-1]["cx"] * s, m_bus_y)], fill=black, width=lw)

        for mod in mods:
            mcx = mod["cx"] * s
            draw.line([(mcx, m_bus_y), (mcx, mod_y)], fill=black, width=lw)
            draw.line([(mcx, mod_bot), (mcx, l_bus_y)], fill=black, width=lw)

            leaves = mod["leaves"]
            if len(leaves) > 1:
                draw.line([(leaves[0]["cx"] * s, l_bus_y), (leaves[-1]["cx"] * s, l_bus_y)], fill=black, width=lw)

            for leaf in leaves:
                lcx = leaf["cx"] * s
                draw.line([(lcx, l_bus_y), (lcx, leaf_y)], fill=black, width=lw)

    # 2. 绘制根节点矩形
    draw.rectangle(
        [
            layout["root_x"] * s,
            layout["root_y"] * s,
            (layout["root_x"] + ROOT_W) * s,
            (layout["root_y"] + ROOT_H) * s,
        ],
        fill=white,
        outline=black,
        width=lw,
    )
    draw_centered_text(draw, root_cx, (layout["root_y"] + ROOT_H / 2) * s, ROOT_LINES, font_root, 32 * s, black)

    # 3. 绘制角色层、主模块层与竖排子功能叶节点
    for role in layout["roles"]:
        draw.rectangle(
            [role["x"] * s, role_y, (role["x"] + ROLE_W) * s, role_bot],
            fill=white,
            outline=black,
            width=lw,
        )
        draw_centered_text(draw, role["cx"] * s, (layout["role_y"] + ROLE_H / 2) * s, [role["name"]], font_role, 26 * s, black)

        for mod in role["mods"]:
            draw.rectangle(
                [mod["x"] * s, mod_y, (mod["x"] + mod["w"]) * s, mod_bot],
                fill=white,
                outline=black,
                width=lw,
            )
            draw_centered_text(draw, mod["cx"] * s, (layout["mod_y"] + MOD_H / 2) * s, [mod["name"]], font_mod, 24 * s, black)

            for leaf in mod["leaves"]:
                draw.rectangle(
                    [leaf["x"] * s, leaf_y, (leaf["x"] + LEAF_W) * s, (layout["leaf_y"] + LEAF_H) * s],
                    fill=white,
                    outline=black,
                    width=lw,
                )
                # 经典论文竖排排版：单字一行，均匀垂直居中
                chars = list(leaf["name"])
                draw_centered_text(
                    draw,
                    leaf["cx"] * s,
                    (layout["leaf_y"] + LEAF_H / 2) * s,
                    chars,
                    font_leaf,
                    27 * s,
                    black,
                )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(output_path), format="PNG", dpi=(300, 300), optimize=True)
    print(f"PNG_OK -> {output_path} ({img.width}x{img.height}px)")


def render_svg(layout: Dict, output_path: Path) -> None:
    """生成与 PNG 完全对应的纯黑白无损矢量 SVG。"""
    w = layout["canvas_w"]
    h = layout["canvas_h"]
    parts: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        "  <style>",
        "    .box { fill: #FFFFFF; stroke: #000000; stroke-width: 1.5; shape-rendering: crispEdges; }",
        "    .conn { fill: none; stroke: #000000; stroke-width: 1.5; shape-rendering: crispEdges; }",
        "    .t-root { font-family: 'Microsoft YaHei', 'SimHei', sans-serif; font-size: 23px; font-weight: 700; fill: #000000; }",
        "    .t-role { font-family: 'Microsoft YaHei', 'SimHei', sans-serif; font-size: 20px; font-weight: 700; fill: #000000; }",
        "    .t-mod { font-family: 'Microsoft YaHei', 'SimHei', sans-serif; font-size: 17px; font-weight: 700; fill: #000000; }",
        "    .t-leaf { font-family: 'Microsoft YaHei', 'SimSun', sans-serif; font-size: 17px; font-weight: 400; fill: #000000; }",
        "  </style>",
        f'  <rect x="0" y="0" width="{w}" height="{h}" fill="{BG_COLOR}" />',
    ]

    # 连线
    root_cx = layout["root_cx"]
    root_bot = layout["root_y"] + ROOT_H
    r_bus_y = layout["r_bus_y"]
    role_y = layout["role_y"]
    role_bot = role_y + ROLE_H
    m_bus_y = layout["m_bus_y"]
    mod_y = layout["mod_y"]
    mod_bot = mod_y + MOD_H
    l_bus_y = layout["l_bus_y"]
    leaf_y = layout["leaf_y"]

    parts.append(f'  <line x1="{root_cx}" y1="{root_bot}" x2="{root_cx}" y2="{r_bus_y}" class="conn" />')
    parts.append(f'  <line x1="{layout["roles"][0]["cx"]}" y1="{r_bus_y}" x2="{layout["roles"][-1]["cx"]}" y2="{r_bus_y}" class="conn" />')

    for role in layout["roles"]:
        rcx = role["cx"]
        parts.append(f'  <line x1="{rcx}" y1="{r_bus_y}" x2="{rcx}" y2="{role_y}" class="conn" />')
        parts.append(f'  <line x1="{rcx}" y1="{role_bot}" x2="{rcx}" y2="{m_bus_y}" class="conn" />')
        mods = role["mods"]
        if len(mods) > 1:
            parts.append(f'  <line x1="{mods[0]["cx"]}" y1="{m_bus_y}" x2="{mods[-1]["cx"]}" y2="{m_bus_y}" class="conn" />')
        for mod in mods:
            mcx = mod["cx"]
            parts.append(f'  <line x1="{mcx}" y1="{m_bus_y}" x2="{mcx}" y2="{mod_y}" class="conn" />')
            parts.append(f'  <line x1="{mcx}" y1="{mod_bot}" x2="{mcx}" y2="{l_bus_y}" class="conn" />')
            leaves = mod["leaves"]
            if len(leaves) > 1:
                parts.append(f'  <line x1="{leaves[0]["cx"]}" y1="{l_bus_y}" x2="{leaves[-1]["cx"]}" y2="{l_bus_y}" class="conn" />')
            for leaf in leaves:
                parts.append(f'  <line x1="{leaf["cx"]}" y1="{l_bus_y}" x2="{leaf["cx"]}" y2="{leaf_y}" class="conn" />')

    # 根节点
    parts.append(f'  <rect x="{layout["root_x"]}" y="{layout["root_y"]}" width="{ROOT_W}" height="{ROOT_H}" class="box" />')
    root_cy = layout["root_y"] + ROOT_H / 2
    for idx, line in enumerate(ROOT_LINES):
        ly = root_cy - 16 + idx * 32
        parts.append(f'  <text x="{root_cx}" y="{ly}" text-anchor="middle" dominant-baseline="central" class="t-root">{html.escape(line)}</text>')

    # 角色、主模块与竖排叶节点
    for role in layout["roles"]:
        parts.append(f'  <rect x="{role["x"]}" y="{role_y}" width="{ROLE_W}" height="{ROLE_H}" class="box" />')
        parts.append(f'  <text x="{role["cx"]}" y="{role_y + ROLE_H / 2}" text-anchor="middle" dominant-baseline="central" class="t-role">{html.escape(role["name"])}</text>')
        for mod in role["mods"]:
            parts.append(f'  <rect x="{mod["x"]}" y="{mod_y}" width="{mod["w"]}" height="{MOD_H}" class="box" />')
            parts.append(f'  <text x="{mod["cx"]}" y="{mod_y + MOD_H / 2}" text-anchor="middle" dominant-baseline="central" class="t-mod">{html.escape(mod["name"])}</text>')
            for leaf in mod["leaves"]:
                parts.append(f'  <rect x="{leaf["x"]}" y="{leaf_y}" width="{LEAF_W}" height="{LEAF_H}" class="box" />')
                chars = list(leaf["name"])
                lcy = leaf_y + LEAF_H / 2 - (len(chars) - 1) * 13.5
                for ci, ch in enumerate(chars):
                    parts.append(
                        f'  <text x="{leaf["cx"]}" y="{lcy + ci * 27}" text-anchor="middle" dominant-baseline="central" class="t-leaf">{html.escape(ch)}</text>'
                    )

    parts.append("</svg>\n")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(parts), encoding="utf-8")
    print(f"SVG_OK -> {output_path}")


if __name__ == "__main__":
    docs_dir = Path(__file__).resolve().parents[2] / "docs"
    computed = compute_layout()
    render_png(computed, docs_dir / "系统功能结构图.png")
    render_svg(computed, docs_dir / "系统功能结构图.svg")
