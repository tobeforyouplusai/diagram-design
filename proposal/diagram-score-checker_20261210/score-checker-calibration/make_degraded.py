#!/usr/bin/env python3
# Score-checker calibration kit generator.
#
# Builds synthetic degraded variants of the "good" figure C改
# (density-2026-12-09/fig-density-c2.html) for calibrating the additive
# layout score checker (see ../score-checker-要件資料.md §5 step 2).
#
# The C2 node table is copied from density-2026-12-09/gen.py (same subject,
# same coordinates); edges are re-routed with a small orthogonal router so a
# moved box keeps sensible connectors. Variants are test fixtures, not
# publication figures: what matters is that their geometry is exactly the
# stated degradation, so a score implementation can be checked against the
# expected ordering (good figure > degraded figure) and smooth response.
#
# Degradations (one per variant, all from the good figure):
#   d1-entry-middle : agent + mcp moved down to y=96 (entry floats mid-figure,
#                      top-left quadrant left empty)
#   d2-store-scatter: pg moved from the bottom of the right column to y=152
#                      (a store scattered into the middle)
#   d3-jitter15     : every box jittered by uniform(-15, +15) px (seeded)
#   d4-jitter40     : every box jittered by uniform(-40, +40) px (seeded)
#   d5-box150       : every box scaled x1.5 about its own centre
#   d6-box200       : every box scaled x2.0 about its own centre
#   d7-stretch160   : all positions scaled x1.6 (box sizes unchanged, canvas grows)
#
# Usage: python3 make_degraded.py   (writes d1..d7 HTML files next to itself)
# Verify with the subtractive checker afterwards, e.g.:
#   python3 ../../diagram-design-fork/skills/diagram-design/scripts/verify_geometry.py *.html
# and record the outcome in README.md (a variant tripping verify_geometry is
# informative, not a kit failure: the score checker's floor rule says a
# geometry break must not be offset by layout points).
import html
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent

SANS = "'Geist', 'Hiragino Sans', 'Noto Sans JP', 'Yu Gothic', system-ui, sans-serif"
SERIF = "'Instrument Serif', 'Noto Serif', 'Noto Serif JP', serif"
MONO = "'Geist Mono', ui-monospace, monospace"
INK = "#2d3142"; MUTED = "#4f5d75"; SOFT = "#5a6580"; ACCENT = "#bf4520"
RULE = "rgba(45,49,66,0.12)"

# --- C2 node table, copied from density-2026-12-09/gen.py (C2 section) ---
# (id, x, y, w, h, title, sub, kind)
NODES = [
    ("agent",   24,  32, 160, 40, "AIエージェント", "opencode", "backend"),
    ("mcp",    208,  32, 144, 40, "MCP 入口", "tools", "backend"),
    ("index",  376,  32, 224, 40, "CodeGraph 索引", "index", "backend"),
    ("search", 624,  32, 272, 40, "読み取り・検索", "read / search", "backend"),
    ("resolve",376,  96, 224, 40, "解決", "resolve", "backend"),
    ("assert", 376, 152, 224, 40, "assert 検証", "hash assert", "focal"),
    ("replace",376, 208, 224, 40, "置換", "replace", "backend"),
    ("rename", 376, 264, 224, 40, "リネーム", "rename (multi-file)", "backend"),
    ("reindex",376, 320, 224, 40, "再索引", "reindex", "backend"),
    ("diff",   376, 376, 224, 40, "diff 返却", "return diff", "backend"),
    ("src",    624,  96, 272, 40, "ソースコード", "target files", "store"),
    ("mem",    624, 208, 272, 40, "cognitive_memory", "MCP", "backend"),
    ("rules",  624, 264, 272, 40, "rules", "memory: rules", "backend"),
    ("insight",624, 320, 272, 40, "code / doc insight", "memory: insights", "backend"),
    ("pg",     624, 376, 272, 40, "PostgreSQL", "pgvector", "store"),
    ("onb",     24, 208, 272, 40, "概要メモ", "onboarding", "backend"),
    ("note1",   24, 152, 272, 40, "assert不一致 → 書かずに中止", None, "note"),
    ("note2",   24, 376, 272, 40, "リトライは要求IDで冪等", None, "note"),
]

# (from_id, to_id, style, via_x) -- via_x forces the elbow's vertical leg;
# None lets the router pick the midpoint. Style "dashed" draws a dashed edge.
EDGES = [
    ("agent", "mcp", None, None),
    ("mcp", "index", None, None),
    ("index", "search", None, None),
    ("index", "resolve", None, None),
    ("resolve", "assert", None, None),
    ("assert", "replace", None, None),
    ("replace", "rename", None, None),
    ("rename", "reindex", None, None),
    ("reindex", "diff", None, None),
    ("replace", "src", "label:書込", None),
    ("reindex", "index", None, 360),   # feedback: route left around the chain
    ("onb", "mem", None, None),
    ("mem", "rules", None, None),
    ("rules", "insight", None, None),
    ("insight", "pg", None, None),
    ("note1", "assert", "dashed", None),
]

W, H = 920, 448


def route(a, b, via_x=None):
    """Orthogonal path from box a to box b. Returns list of (x, y) points.
    A via_x forces an elbow route even when the boxes share a centre line
    (e.g. the reindex -> index feedback edge must go around the chain,
    never straight through it)."""
    ax, ay, aw, ah = a["x"], a["y"], a["w"], a["h"]
    bx, by, bw, bh = b["x"], b["y"], b["w"], b["h"]
    acx, acy = ax + aw // 2, ay + ah // 2
    bcx, bcy = bx + bw // 2, by + bh // 2
    dx, dy = bcx - acx, bcy - acy
    if via_x is None and abs(dx) <= 4 and abs(dy) > 0:  # same column: straight vertical
        y0 = ay + ah if dy > 0 else ay
        y1 = by if dy > 0 else by + bh
        return [(acx, y0), (acx, y1)]
    if via_x is None and abs(dy) <= 4 and abs(dx) > 0:  # same row: straight horizontal
        x0 = ax + aw if dx > 0 else ax
        x1 = bx if dx > 0 else bx + bw
        return [(x0, acy), (x1, acy)]
    # elbow: leave on the side facing the target (or toward via_x), vertical
    # leg at via_x, enter on the side facing the source (or from via_x).
    if via_x is not None:
        if via_x > acx:
            sx, sy = ax + aw, acy
        elif via_x < acx:
            sx, sy = ax, acy
        else:
            sx, sy = acx, ay + ah if dy > 0 else ay
        if via_x > bcx:
            ex, ey = bx + bw, bcy
        elif via_x < bcx:
            ex, ey = bx, bcy
        else:
            ex, ey = bcx, by + bh if dy < 0 else by
        mx = via_x
    else:
        if dx > 0:
            sx, sy = ax + aw, acy
            ex, ey = bx, bcy
        else:
            sx, sy = ax, acy
            ex, ey = bx + bw, bcy
        mx = (sx + ex) // 2
    pts = [(sx, sy), (mx, sy), (mx, ey), (ex, ey)]
    # drop collinear duplicates
    out = [pts[0]]
    for p in pts[1:]:
        if p != out[-1]:
            out.append(p)
    return out


def render(nodes, edges, W_, H_, eyebrow, footer, edge_overrides=None,
           points_overrides=None):
    by_id = {n["id"]: n for n in nodes}
    arrows, parts, labels = [], [], []
    # Ports on one side of a node must stay >= 12px apart (guide rule 4):
    # if two edges would enter the same side at the same coordinate, shift
    # the later one 12px along the side.
    used_entries = {}
    for (f, t, style, via) in edges:
        if edge_overrides and (f, t) in edge_overrides:
            via = edge_overrides[(f, t)]
        if points_overrides and (f, t) in points_overrides:
            pts = [tuple(p) for p in points_overrides[(f, t)]]
        else:
            pts = route(by_id[f], by_id[t], via)
        # deconflict the entry port against earlier edges on the same side
        tgt = by_id[t]
        last, prev = pts[-1], pts[-2]
        horizontal_entry = last[1] == prev[1]
        axis = 1 if horizontal_entry else 0  # coordinate along the side
        side = ("left" if last[0] == tgt["x"] else
                "right" if last[0] == tgt["x"] + tgt["w"] else
                "top" if last[1] == tgt["y"] else "bottom")
        key = (t, side)
        coord = last[axis]
        lo = (tgt["y"] if horizontal_entry else tgt["x"]) + 8
        hi = (tgt["y"] + tgt["h"] if horizontal_entry else tgt["x"] + tgt["w"]) - 8
        taken = used_entries.setdefault(key, [])
        while any(abs(coord - c) < 12 for c in taken):
            coord = coord + 12 if coord + 12 <= hi else coord - 12
            if coord < lo:
                break
        if coord != last[axis]:
            pts = [list(p) for p in pts]
            pts[-1][axis] = coord
            pts[-2][axis] = coord
            pts = [tuple(p) for p in pts]
        used_entries[key].append(coord)
        d = f'M {pts[0][0]} {pts[0][1]} ' + ' '.join(
            f'L {px} {py}' for px, py in pts[1:])
        da = ' stroke-dasharray="4 3"' if style == "dashed" else ""
        arrows.append(
            f'<path d="{d}" fill="none" stroke="{MUTED}" stroke-width="1"{da} '
            f'marker-end="url(#arr)"/>')
        if style and style.startswith("label:"):
            lab = style.split(":", 1)[1]
            lx = (pts[0][0] + pts[-1][0]) // 2
            ly = (pts[0][1] + pts[-1][1]) // 2
            w = len(lab) * 12 + 12
            labels.append(
                f'<rect x="{lx - w // 2}" y="{ly - 8}" width="{w}" height="16" '
                f'fill="#f5f5f5"/>'
                f'<text x="{lx}" y="{ly + 4}" text-anchor="middle" '
                f'font-family="{SANS}" font-size="12" font-weight="500" '
                f'fill="{MUTED}">{html.escape(lab)}</text>')
    for n in nodes:
        x, y, w, h = n["x"], n["y"], n["w"], n["h"]
        fill, stroke, sw, dash = "#ffffff", INK, 1, ""
        if n["kind"] == "focal":
            fill, stroke, sw = "rgba(191,69,32,0.08)", ACCENT, 1.2
        elif n["kind"] == "store":
            fill = "#ececec"
        elif n["kind"] == "note":
            fill, stroke = "#f5f5f5", MUTED
            dash = ' stroke-dasharray="4 3"'
        parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}"{dash}/>')
        cy = y + h // 2
        if n["sub"]:
            parts.append(
                f'<text x="{x + 12}" y="{cy - 2}" font-family="{SANS}" font-size="12" '
                f'font-weight="600" fill="{INK}">{html.escape(n["title"])}</text>'
                f'<text x="{x + 12}" y="{cy + 14}" font-family="{MONO}" font-size="8" '
                f'fill="{SOFT}">{html.escape(n["sub"])}</text>')
        else:
            parts.append(
                f'<text x="{x + 12}" y="{cy + 4}" font-family="{SANS}" font-size="12" '
                f'font-weight="600" fill="{INK}">{html.escape(n["title"])}</text>')
    body = '\n    '.join(arrows + parts + labels)
    return f'''<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>CodeGraph は読み取りの中枢に、編集層とメモリ層を足して使う</title>
<style>
  *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: {SANS}; background: #f5f5f5; color: {INK}; padding: 2.5rem 2rem; }}
  .frame {{ max-width: 1000px; margin: 0 auto; }}
  .eyebrow {{ font-family: {MONO}; font-size: 0.66rem; font-weight: 500; letter-spacing: 0.18em; text-transform: uppercase; color: {MUTED}; margin-bottom: 0.5rem; }}
  h1 {{ font-family: {SERIF}; font-size: 1.75rem; font-weight: 400; line-height: 1.2; margin-bottom: 1.25rem; }}
  svg {{ width: 100%; display: block; }}
  .footer {{ border-top: 1px solid {RULE}; margin-top: 1rem; padding-top: 0.5rem; font-family: {MONO}; font-size: 9px; color: {SOFT}; line-height: 1.6; }}
</style>
</head>
<body>
<div class="frame">
  <div class="eyebrow">{html.escape(eyebrow)}</div>
  <h1>CodeGraph は読み取りの中枢に、編集層とメモリ層を足して使う</h1>
  <svg viewBox="0 0 {W_} {H_}" role="img" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M 0 0 L 10 5 L 0 10 z" fill="{MUTED}"/>
      </marker>
    </defs>
    {body}
  </svg>
  <div class="footer">{html.escape(footer)}</div>
</div>
</body>
</html>
'''


def base_nodes():
    return [{"id": i, "x": x, "y": y, "w": w, "h": h,
             "title": t, "sub": s, "kind": k}
            for (i, x, y, w, h, t, s, k) in NODES]


def write(slug, nodes, W_, H_, eyebrow, footer, overrides=None,
          points_overrides=None):
    p = HERE / f"{slug}.html"
    p.write_text(render(nodes, EDGES, W_, H_, eyebrow, footer, overrides,
                        points_overrides),
                 encoding="utf-8")
    print("wrote", p.name)


# onb -> mem as drawn in the original C2 figure: out of onb's right edge,
# down through the gap below replace, across, and in through mem's bottom
# edge. A straight horizontal line would run through the replace box.
ONB_MEM_POINTS = [(296, 228), (312, 228), (312, 260), (640, 260), (640, 248)]


def scaled_points(pts, k):
    return [(round(x * k), round(y * k)) for (x, y) in pts]


def main():
    # d1: entry floats to the middle (agent + mcp y 32 -> 96)
    n = base_nodes()
    for node in n:
        if node["id"] in ("agent", "mcp"):
            node["y"] = 96
    write("d1-entry-middle", n, W, H,
          "較正 d1 ・ 入口だけ中段へ",
          "d1: C改から agent/mcp を y=32 → 96 へ下げたもの。左上が空き、入口→索引の矢印が上向きになる。",
          points_overrides={("onb", "mem"): ONB_MEM_POINTS})

    # d2: one store scattered into the middle (pg y 376 -> 152, right column)
    n = base_nodes()
    for node in n:
        if node["id"] == "pg":
            node["y"] = 152
    write("d2-store-scatter", n, W, H,
          "較正 d2 ・ 保存先を1つ中段へ",
          "d2: C改から PostgreSQL を y=376 → 152 へ移したもの。右列の下が空き、insight→pg の矢印が右端を回って上向きになる。",
          overrides={("insight", "pg"): 912},
          points_overrides={("onb", "mem"): ONB_MEM_POINTS})

    # d3/d4: position jitter, seeded so the set is reproducible
    for slug, amp in (("d3-jitter15", 15), ("d4-jitter40", 40)):
        rng = random.Random(20261210)
        n = base_nodes()
        for node in n:
            node["x"] += rng.randint(-amp, amp)
            node["y"] += rng.randint(-amp, amp)
        write(slug, n, W, H,
              f"較正 {slug} ・ 位置ジッター ±{amp}px",
              f"{slug}: C改の全箱に一様乱数 ±{amp}px のジッター（seed 20261210）。"
              "揃い率と軸の本数が滑らかに悪化する想定。")

    # d5/d6: boxes inflated about their own centres
    for slug, k in (("d5-box150", 1.5), ("d6-box200", 2.0)):
        n = base_nodes()
        for node in n:
            cx, cy = node["x"] + node["w"] // 2, node["y"] + node["h"] // 2
            node["w"] = round(node["w"] * k)
            node["h"] = round(node["h"] * k)
            node["x"] = cx - node["w"] // 2
            node["y"] = cy - node["h"] // 2
        write(slug, n, W, H,
              f"較正 {slug} ・ 箱を{k}倍に膨らませる",
              f"{slug}: C改の全箱を中心基準で{k}倍に拡大。箱内充填率・占有率・間隔が変わる。"
              "箱同士が重なるため verify_geometry は通らない想定（README 参照）。")

    # d7: whole figure stretched x1.6 (positions only, box sizes unchanged)
    n = base_nodes()
    for node in n:
        node["x"] = round(node["x"] * 1.6)
        node["y"] = round(node["y"] * 1.6)
    write("d7-stretch160", n, round(W * 1.6), round(H * 1.6),
          "較正 d7 ・ 全体を1.6倍に間延び",
          "d7: C改の全座標を1.6倍（箱サイズは据え置き、viewBox 1472×717）。"
          "間隔が一様に広がり占有率が下がる。箱同士は重ならない想定。",
          overrides={("reindex", "index"): round(360 * 1.6)},
          points_overrides={("onb", "mem"): scaled_points(ONB_MEM_POINTS, 1.6)})


if __name__ == "__main__":
    main()
