#!/usr/bin/env python3
# Density comparison generator: same subject (CodeGraph hub + edit layer + memory layer),
# three densities. Boxes/arrows first, labels masked, 4px grid.
import html

SANS = "'Geist', 'Hiragino Sans', 'Noto Sans JP', 'Yu Gothic', system-ui, sans-serif"
SERIF = "'Instrument Serif', 'Noto Serif', 'Noto Serif JP', serif"
MONO = "'Geist Mono', ui-monospace, monospace"
INK = "#2d3142"; MUTED = "#4f5d75"; SOFT = "#5a6580"; ACCENT = "#bf4520"; LINK = "#2e5aa8"
RULE = "rgba(45,49,66,0.12)"

def text_w(s, size, mono=False):
    w = 0.0
    for ch in s:
        w += size * (1.0 if ord(ch) > 0xFF else (0.62 if mono else 0.60))
    return w

class Fig:
    def __init__(self, slug, W, H, name_size=12, sub_size=9):
        self.slug = slug; self.W = W; self.H = H
        self.name_size = name_size; self.sub_size = sub_size
        self.parts = []; self.labels = []; self.nodes = {}
    def box(self, nid, x, y, w, h, title, sub=None, kind="backend"):
        self.nodes[nid] = (x, y, w, h)
        fill = "#ffffff"; stroke = INK; sw = 1
        dash = ""
        if kind == "focal":
            fill = "rgba(191,69,32,0.08)"; stroke = ACCENT; sw = 1.2
        elif kind == "store":
            fill = "#ececec"
        elif kind == "external":
            stroke = MUTED
        elif kind == "note":
            fill = "#f5f5f5"; stroke = MUTED; dash = ' stroke-dasharray="4 3"'
        s = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{dash}/>'
        cy = y + h // 2
        if sub:
            s += f'<text x="{x+12}" y="{cy-2}" font-family="{SANS}" font-size="{self.name_size}" font-weight="600" fill="{INK}">{html.escape(title)}</text>'
            s += f'<text x="{x+12}" y="{cy+14}" font-family="{MONO}" font-size="{self.sub_size}" fill="{SOFT}">{html.escape(sub)}</text>'
        else:
            s += f'<text x="{x+12}" y="{cy+4}" font-family="{SANS}" font-size="{self.name_size}" font-weight="600" fill="{INK}">{html.escape(title)}</text>'
        self.parts.append(s)
    def arrow(self, pts, label=None, color=MUTED, dash=None, lx=None, ly=None):
        d = f'M {pts[0][0]} {pts[0][1]} ' + ' '.join(f'L {px} {py}' for px, py in pts[1:])
        da = f' stroke-dasharray="{dash}"' if dash else ''
        s = f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1"{da} marker-end="url(#arr)"/>'
        self.parts.insert(0, s)  # arrows under boxes: collect separately instead
        self.parts.pop(0)
        self.arrows.append(s)
        if label:
            w = text_w(label, 12) + 12
            x = (lx if lx is not None else pts[0][0]) - w/2
            y = (ly if ly is not None else pts[0][1]) - 8
            self.labels.append(
                f'<rect x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="16" fill="#f5f5f5"/>'
                f'<text x="{x+w/2:.0f}" y="{y+12:.0f}" text-anchor="middle" font-family="{SANS}" font-size="12" font-weight="500" fill="{MUTED}">{html.escape(label)}</text>')
    arrows = None
    def render(self, eyebrow, title, desc, footer):
        body = '\n    '.join(self.arrows + self.parts + self.labels)
        return f'''<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(title)}</title>
<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Geist:wght@400;500;600&family=Geist+Mono:wght@400;500&family=Noto+Serif:ital@0;1&family=Noto+Sans+JP:wght@400;500;600&family=Noto+Serif+JP:wght@400&display=swap" rel="stylesheet">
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
  <h1>{html.escape(title)}</h1>
  <svg viewBox="0 0 {self.W} {self.H}" role="img" aria-labelledby="{self.slug}-title {self.slug}-desc" xmlns="http://www.w3.org/2000/svg">
    <title id="{self.slug}-title">{html.escape(title)}</title>
    <desc id="{self.slug}-desc">{html.escape(desc)}</desc>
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
Fig.arrows = []
_orig_init = Fig.__init__
def _init(self, *a, **k):
    _orig_init(self, *a, **k); self.arrows = []
Fig.__init__ = _init

TITLE = "CodeGraph は読み取りの中枢に、編集層とメモリ層を足して使う"
DESC = "CodeGraph編集層の全体構成。エージェントがMCP経由で中枢・編集層・メモリ層を使い、ソースコードとPostgreSQLに触れる。"

# ---------- A: current guide density (nodes <= 9, large boxes) ----------
f = Fig("density-a", 920, 480)
f.box("agent", 32, 192, 152, 72, "AIエージェント", "opencode etc.")
f.box("mcp", 232, 192, 136, 72, "MCP 入口", "tools")
f.box("hub", 416, 64, 208, 88, "CodeGraph 中枢", "read / index / serve --mcp", "backend")
f.box("edit", 416, 192, 208, 88, "編集層", "resolve-assert-replace-reindex", "focal")
f.box("mem", 416, 320, 208, 72, "メモリ層", "cognitive_memory (MCP)", "backend")
f.box("src", 672, 64, 216, 88, "ソースコード", "target files", "store")
f.box("pg", 672, 320, 216, 72, "PostgreSQL", "pgvector", "store")
f.arrow([(184, 228), (232, 228)])
f.arrow([(368, 208), (392, 208), (392, 108), (416, 108)])
f.arrow([(368, 228), (416, 228)])
f.arrow([(368, 244), (392, 244), (392, 356), (416, 356)])
f.arrow([(624, 108), (672, 108)])
f.arrow([(624, 236), (648, 236), (648, 140), (672, 140)], label="置換", lx=648, ly=196)
f.arrow([(624, 356), (672, 356)])
f.arrow([(520, 192), (520, 152)], label="再索引", lx=488, ly=172)
open("fig-density-a.html", "w").write(f.render("密度比べ A ・ ARCHITECTURE（現行型）", TITLE, DESC,
    "A: 現行ガイドの型。ノード7個、複雑さ予算（9個）内。箱は大きく、余白も広い。"))

# ---------- B: middle (12 nodes, tighter) ----------
f = Fig("density-b", 920, 560)
f.box("agent", 32, 220, 136, 64, "AIエージェント", "opencode etc.")
f.box("mcp", 192, 220, 128, 64, "MCP 入口", "tools")
f.box("index", 360, 40, 232, 52, "CodeGraph 索引", "index")
f.box("resolve", 360, 112, 232, 52, "解決", "resolve symbol")
f.box("assert", 360, 184, 232, 52, "assert 検証", "hash assert", "focal")
f.box("replace", 360, 256, 232, 52, "置換", "replace once")
f.box("reindex", 360, 328, 232, 52, "再索引", "reindex")
f.box("diff", 360, 400, 232, 52, "diff 返却", "return diff")
f.box("src", 640, 112, 248, 64, "ソースコード", "target files", "store")
f.box("mem", 640, 256, 248, 64, "メモリ層", "cognitive_memory (MCP)")
f.box("pg", 640, 336, 248, 52, "PostgreSQL", "pgvector", "store")
f.box("idem", 640, 400, 248, 52, "要求ID管理", "idempotency")
f.arrow([(168, 252), (192, 252)])
f.arrow([(320, 236), (336, 236), (336, 138), (360, 138)])
f.arrow([(476, 92), (476, 112)])
f.arrow([(476, 164), (476, 184)])
f.arrow([(476, 236), (476, 256)])
f.arrow([(476, 308), (476, 328)])
f.arrow([(476, 380), (476, 400)])
f.arrow([(592, 282), (608, 282), (608, 160), (640, 160)], label="書込", lx=608, ly=230)
f.arrow([(592, 340), (632, 340), (632, 66), (592, 66)])
f.arrow([(764, 320), (764, 336)])
f.arrow([(640, 426), (592, 426)])
open("fig-density-b.html", "w").write(f.render("密度比べ B ・ ARCHITECTURE（中間）", TITLE, DESC,
    "B: 中間。編集手順を一段ずつに割り、ノード12個。箱と間隔を詰めた。"))

# ---------- C: dense (16 nodes, compact) ----------
f = Fig("density-c", 920, 560, name_size=12, sub_size=8)
f.box("agent", 24, 208, 120, 48, "AIエージェント", "opencode")
f.box("mcp", 168, 208, 112, 48, "MCP 入口", "tools")
f.box("onb", 24, 272, 120, 48, "概要メモ", "onboarding")
f.box("index", 312, 24, 224, 40, "CodeGraph 索引", "index")
f.box("resolve", 312, 76, 224, 40, "解決", "resolve")
f.box("assert", 312, 128, 224, 40, "assert 検証", "hash assert", "focal")
f.box("replace", 312, 180, 224, 40, "置換", "replace")
f.box("rename", 312, 232, 224, 40, "リネーム", "rename (multi-file)")
f.box("reindex", 312, 284, 224, 40, "再索引", "reindex")
f.box("diff", 312, 336, 224, 40, "diff 返却", "return diff")
f.box("src", 568, 76, 328, 40, "ソースコード", "target files", "store")
f.box("search", 568, 128, 328, 40, "読み取り・検索", "read / search")
f.box("mem", 568, 232, 328, 40, "cognitive_memory", "MCP")
f.box("rules", 568, 284, 328, 40, "rules", "memory: rules")
f.box("insight", 568, 336, 328, 40, "code / doc insight", "memory: insights")
f.box("pg", 568, 388, 328, 40, "PostgreSQL", "pgvector", "store")
f.arrow([(144, 232), (168, 232)])
f.arrow([(280, 224), (296, 224), (296, 96), (312, 96)])
f.arrow([(424, 64), (424, 76)])
f.arrow([(424, 116), (424, 128)])
f.arrow([(424, 168), (424, 180)])
f.arrow([(424, 220), (424, 232)])
f.arrow([(424, 272), (424, 284)])
f.arrow([(424, 324), (424, 336)])
f.arrow([(536, 200), (552, 200), (552, 96), (568, 96)], label="書込", lx=552, ly=150)
f.arrow([(732, 272), (732, 284)])
f.arrow([(732, 324), (732, 336)])
f.arrow([(732, 376), (732, 388)])
open("fig-density-c.html", "w").write(f.render("密度比べ C ・ ARCHITECTURE（詰めた版）", TITLE, DESC,
    "C: 詰めた版。ノード16個、箱は小さく間隔も狭い。リネームとメモリ内訳まで1枚に入れた。"))

# ---------- C2: same density as C, layout by spatial anchors ----------
f = Fig("density-c2", 920, 448, name_size=12, sub_size=8)
# top row: actor / entry / hub / hub function - all one height
f.box("agent", 24, 32, 160, 40, "AIエージェント", "opencode")
f.box("mcp", 208, 32, 144, 40, "MCP 入口", "tools")
f.box("index", 376, 32, 224, 40, "CodeGraph 索引", "index")
f.box("search", 624, 32, 272, 40, "読み取り・検索", "read / search")
# center: edit chain
f.box("resolve", 376, 96, 224, 40, "解決", "resolve")
f.box("assert", 376, 152, 224, 40, "assert 検証", "hash assert", "focal")
f.box("replace", 376, 208, 224, 40, "置換", "replace")
f.box("rename", 376, 264, 224, 40, "リネーム", "rename (multi-file)")
f.box("reindex", 376, 320, 224, 40, "再索引", "reindex")
f.box("diff", 376, 376, 224, 40, "diff 返却", "return diff")
# right: target + memory stack
f.box("src", 624, 96, 272, 40, "ソースコード", "target files", "store")
f.box("mem", 624, 208, 272, 40, "cognitive_memory", "MCP")
f.box("rules", 624, 264, 272, 40, "rules", "memory: rules")
f.box("insight", 624, 320, 272, 40, "code / doc insight", "memory: insights")
f.box("pg", 624, 376, 272, 40, "PostgreSQL", "pgvector", "store")
# left: onboarding + safety notes, row-aligned with what they annotate
f.box("onb", 24, 208, 272, 40, "概要メモ", "onboarding")
f.box("note1", 24, 152, 272, 40, "assert不一致 → 書かずに中止", None, "note")
f.box("note2", 24, 376, 272, 40, "リトライは要求IDで冪等", None, "note")
f.arrow([(184, 52), (208, 52)])
f.arrow([(352, 44), (376, 44)])
f.arrow([(600, 52), (624, 52)])
f.arrow([(488, 72), (488, 96)])
f.arrow([(488, 136), (488, 152)])
f.arrow([(488, 192), (488, 208)])
f.arrow([(488, 248), (488, 264)])
f.arrow([(488, 304), (488, 320)])
f.arrow([(488, 360), (488, 376)])
f.arrow([(600, 228), (612, 228), (612, 116), (624, 116)], label="書込", lx=612, ly=172)
f.arrow([(376, 340), (360, 340), (360, 60), (376, 60)])
f.arrow([(296, 236), (312, 236), (312, 260), (640, 260), (640, 248)])
f.arrow([(760, 248), (760, 264)])
f.arrow([(760, 304), (760, 320)])
f.arrow([(760, 360), (760, 376)])
f.arrow([(296, 172), (376, 172)], dash="4 3")
open("fig-density-c2.html", "w").write(f.render("密度比べ C改 ・ ARCHITECTURE（配置を意味で組み直し）", TITLE, DESC,
    "C改: 密度はCのまま、配置を意味で組み直した版。上段=入口と中枢、中央=編集手順、右=対象とメモリ、左=安全策の注釈。"))
print("done")
