#!/usr/bin/env python3
"""Additive layout score checker for diagram-design HTML/SVG figures.

Complements `verify_geometry.py` (subtractive hard-constraint checker) by scoring
layout quality across four pillars and emitting actionable, relative layout advice:
  1. Flow & Anchor Coherence (weight 2)
  2. Whitespace & Packing Balance (weight 2)
  3. Box Content Fill with aligned-column/row protection (weight 1)
  4. Alignment & Grid Economy (weight 1)

Usage, from the installed skill directory:
    python3 scripts/score_layout.py --with-geometry path/to/diagram.html
"""

from __future__ import annotations

import argparse
import html
import importlib.util
import json
import math
import re
import statistics
import sys
import unicodedata
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Constants & Scope Filtering
# ---------------------------------------------------------------------------

NON_TARGET_TYPE_PATTERNS = (
    r"\bquadrant\b",
    r"\bradar\b",
    r"\bspider\b",
    r"\bpolar\b",
    r"\bvenn\b",
    r"\bloop\b",
    r"\bflywheel\b",
    r"\bbar[\s-]*chart\b",
    r"\bdumbbell\b",
    r"\bwaterfall\b",
    r"\btreemap\b",
    r"\bmarimekko\b",
    r"\bheatmap\b",
    r"\bline[\s-]*chart\b",
    r"\bslopegraph\b",
    r"\bridgeline\b",
    r"\bstreamgraph\b",
    r"\bbump\b",
    r"\bgantt\b",
    r"\bscatter[\s-]*plot\b",
    r"\bbubble\b",
    r"\bbeeswarm\b",
    r"\bbox[\s-]*plot\b",
    r"\bsankey\b",
    r"\bfishbone\b",
    r"\bwardley\b",
    r"\bpacket[\s-]*structure\b",
    r"\bunit[\s-]*grid\b",
    r"\baxonometric\b",
    r"\bexploded\b",
)

DEFINITION_TAGS = frozenset({"defs", "symbol", "marker", "pattern", "clippath", "mask"})

NODE_MIN_W = 48.0
NODE_MIN_H = 24.0
TAG_MAX_H = 20.0
TAG_MAX_RX = 4.0
ENDPOINT_REACH = 14.0
ALIGN_TOL = 2.0
AXIS_CLUSTER_TOL = 8.0

TAG_RE = re.compile(
    r"<!--(?:-?>|[\s\S]*?--!?>)|"
    r"<(?P<close>/?)(?P<tag>g|svg|defs|symbol|marker|pattern|clipPath|mask|rect|polygon|path|line|polyline|text)\b"
    r"(?P<attrs>(?:\"[^\"]*\"|'[^']*'|[^'\">])*?)(?P<empty>/?)>",
    re.IGNORECASE,
)
ATTR_RE = re.compile(r'''([^\s"'>/=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]*)))?''')
TRANSLATE_RE = re.compile(r"^\s*translate\(\s*([-+]?[\d.]+)(?:[\s,]+([-+]?[\d.]+))?\s*\)\s*$")
TEXT_END_RE = re.compile(r"</text\s*>", re.IGNORECASE)
EYEBROW_RE = re.compile(r'<[^>]*class=["\'][^"\']*\beyebrow\b[^"\']*["\'][^>]*>([\s\S]*?)</', re.IGNORECASE)
TITLE_RE = re.compile(r"<title[^>]*>([\s\S]*?)</title>", re.IGNORECASE)

PATH_COMMAND_RE = re.compile(r"[\s,]*([MmLlHhVvQqCcSsTtAaZz])")
PATH_NUMBER_RE = re.compile(r"[\s,]*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)")
PATH_FLAG_RE = re.compile(r"[\s,]*([01])")
PATH_ARITY = {"M": 2, "L": 2, "H": 1, "V": 1, "Q": 4, "T": 2, "C": 6, "S": 4, "A": 7, "Z": 0}


# ---------------------------------------------------------------------------
# Data Structures
# ---------------------------------------------------------------------------

@dataclass
class TextItem:
    x: float
    y: float
    offset: int
    text: str
    font_size: float
    is_mono: bool
    letter_spacing: float
    anchor: str
    est_w: float
    est_h: float


@dataclass
class Box:
    id: int
    x: float
    y: float
    w: float
    h: float
    offset: int
    line: int
    fill: str
    stroke: str
    dashed: bool
    data_role: str | None
    kind: str = "node"  # "node", "annotation", "container"
    label: str = ""
    texts: list[TextItem] = field(default_factory=list)
    text_w: float = 0.0
    text_h: float = 0.0

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def cx(self) -> float:
        return self.x + self.w * 0.5

    @property
    def cy(self) -> float:
        return self.y + self.h * 0.5

    @property
    def area(self) -> float:
        return max(0.0, self.w) * max(0.0, self.h)


@dataclass
class Edge:
    u: int
    v: int
    points: list[tuple[float, float]]
    dashed: bool
    is_aux: bool = False


@dataclass
class ParsedDiagram:
    canvas: tuple[float, float, float, float]  # vx, vy, vw, vh
    applicable: bool
    skip_reason: str | None
    nodes: list[Box]
    annotations: list[Box]
    containers: list[Box]
    edges: list[Edge]


# ---------------------------------------------------------------------------
# Low-level SVG Parsing Helpers
# ---------------------------------------------------------------------------

def parse_attrs(raw: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for m in ATTR_RE.finditer(raw):
        key = m.group(1).lower()
        val = m.group(2) if m.group(2) is not None else (m.group(3) if m.group(3) is not None else m.group(4))
        if val is not None:
            out[key] = val
    return out


def parse_style_map(style_str: str | None) -> dict[str, str]:
    if not style_str:
        return {}
    res: dict[str, str] = {}
    for part in style_str.split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            res[k.strip().lower()] = v.strip()
    return res


def get_prop(attrs: dict[str, str], style: dict[str, str], name: str, default: str = "") -> str:
    return style.get(name, attrs.get(name, default)).strip()


def get_num(attrs: dict[str, str], name: str) -> float | None:
    v = attrs.get(name)
    if v is None:
        return None
    v = v.strip()
    if v.endswith("px"):
        v = v[:-2]
    try:
        return float(v)
    except ValueError:
        return None


def parse_translation(attrs: dict[str, str]) -> tuple[float, float] | None:
    t = attrs.get("transform")
    if not t:
        return (0.0, 0.0)
    m = TRANSLATE_RE.match(t)
    if not m:
        return None
    return float(m.group(1)), float(m.group(2) or 0.0)


def estimate_text_width(text: str, font_size: float, is_mono: bool, letter_spacing: float = 0.0) -> float:
    narrow = 0.62 if is_mono else 0.60
    em_sum = 0.0
    count = 0
    for ch in text:
        cat = unicodedata.category(ch)
        if cat in {"Mn", "Me"}:
            continue
        count += 1
        eaw = unicodedata.east_asian_width(ch)
        em_sum += 1.0 if eaw in {"W", "F"} else narrow
    extra = max(0, count - 1) * letter_spacing
    return em_sum * font_size + extra


def parse_path_points(d: str) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    pos = 0
    cur = (0.0, 0.0)
    start = (0.0, 0.0)
    n = len(d)
    while pos < n:
        cm = PATH_COMMAND_RE.match(d, pos)
        if not cm:
            break
        cmd = cm.group(1)
        pos = cm.end()
        upper = cmd.upper()
        rel = cmd != upper
        if upper == "Z":
            cur = start
            pts.append(cur)
            continue
        arity = PATH_ARITY[upper]
        first = True
        while True:
            if upper == "A":
                vals: list[float] = []
                ok = True
                for idx in range(7):
                    rm = PATH_FLAG_RE.match(d, pos) if idx in (3, 4) else PATH_NUMBER_RE.match(d, pos)
                    if not rm:
                        ok = False
                        break
                    vals.append(float(rm.group(1)))
                    pos = rm.end()
                if not ok:
                    break
                nx, ny = vals[5], vals[6]
                cur = (cur[0] + nx, cur[1] + ny) if rel else (nx, ny)
                pts.append(cur)
            else:
                vals = []
                ok = True
                for _ in range(arity):
                    nm = PATH_NUMBER_RE.match(d, pos)
                    if not nm:
                        ok = False
                        break
                    vals.append(float(nm.group(1)))
                    pos = nm.end()
                if not ok:
                    break
                if upper in ("M", "L", "T"):
                    nx, ny = vals[0], vals[1]
                    cur = (cur[0] + nx, cur[1] + ny) if rel else (nx, ny)
                    if upper == "M" and first:
                        start = cur
                    pts.append(cur)
                elif upper == "H":
                    nx = vals[0]
                    cur = (cur[0] + nx, cur[1]) if rel else (nx, cur[1])
                    pts.append(cur)
                elif upper == "V":
                    ny = vals[0]
                    cur = (cur[0], cur[1] + ny) if rel else (cur[0], ny)
                    pts.append(cur)
                elif upper in ("Q", "S"):
                    nx, ny = vals[2], vals[3]
                    cur = (cur[0] + nx, cur[1] + ny) if rel else (nx, ny)
                    pts.append(cur)
                elif upper == "C":
                    nx, ny = vals[4], vals[5]
                    cur = (cur[0] + nx, cur[1] + ny) if rel else (nx, ny)
                    pts.append(cur)
            first = False
            if upper == "M":
                upper = "L"
    return pts


def parse_points_attr(pts_str: str) -> list[tuple[float, float]]:
    nums = [float(m.group(1)) for m in PATH_NUMBER_RE.finditer(pts_str)]
    return [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]


def contained(inner: Box, outer: Box, eps: float = 1.0) -> bool:
    return (
        inner.x >= outer.x - eps
        and inner.y >= outer.y - eps
        and inner.right <= outer.right + eps
        and inner.bottom <= outer.bottom + eps
    )


def outside_distance(px: float, py: float, box: Box) -> float:
    return math.hypot(max(box.x - px, 0.0, px - box.right), max(box.y - py, 0.0, py - node_bottom(box)))


def node_bottom(box: Box) -> float:
    return box.y + box.h


# ---------------------------------------------------------------------------
# Preprocessor: Element Classification & Graph Reconstruction (SPEC §2)
# ---------------------------------------------------------------------------

def detect_applicability(source: str, path: Path) -> tuple[bool, str | None]:
    eyebrows = [re.sub(r"<[^>]*>", " ", m.group(1)) for m in EYEBROW_RE.finditer(source)]
    if eyebrows:
        target_text = " | ".join(eyebrows).lower()
    else:
        titles = [re.sub(r"<[^>]*>", " ", m.group(1)) for m in TITLE_RE.finditer(source)]
        stem = path.stem.lower()
        if stem.startswith("example-"):
            titles.append(stem.replace("-", " "))
        target_text = " | ".join(titles).lower()

    for pat in NON_TARGET_TYPE_PATTERNS:
        if re.search(pat, target_text):
            return False, f"non-target diagram type matched ({pat})"
    return True, None


def extract_primary_svg(source: str) -> tuple[str, tuple[float, float, float, float]] | None:
    svg_open_re = re.compile(r"<svg\b(?P<attrs>(?:\"[^\"]*\"|'[^']*'|[^'\">])*?)>", re.IGNORECASE)
    for m in svg_open_re.finditer(source):
        attrs = parse_attrs(m.group("attrs"))
        if attrs.get("aria-hidden", "").lower() == "true":
            continue
        vb_raw = attrs.get("viewbox")
        if not vb_raw:
            w, h = get_num(attrs, "width"), get_num(attrs, "height")
            if w and h:
                vb = (0.0, 0.0, w, h)
            else:
                continue
        else:
            parts = [float(x) for x in re.split(r"[\s,]+", vb_raw.strip()) if x]
            if len(parts) != 4:
                continue
            vb = (parts[0], parts[1], parts[2], parts[3])
        depth = 0
        pos = m.start()
        svg_tag_re = re.compile(r"<(/?)svg\b[^>]*>", re.IGNORECASE)
        end_pos = len(source)
        for sm in svg_tag_re.finditer(source, pos):
            if sm.group(0).endswith("/>"):
                continue
            if sm.group(1) == "/":
                depth -= 1
                if depth == 0:
                    end_pos = sm.end()
                    break
            else:
                depth += 1
        return source[m.start():end_pos], vb
    return None


def parse_diagram(path: Path, force: bool = False) -> ParsedDiagram:
    source = path.read_text(encoding="utf-8")
    applicable, skip_reason = (True, None) if force else detect_applicability(source, path)

    extracted = extract_primary_svg(source)
    if extracted is None:
        raise ValueError(f"No primary <svg> with viewBox found in {path}")
    svg_src, canvas = extracted
    vx, vy, vw, vh = canvas

    stack: list[tuple[float, float] | None] = []
    tags_stack: list[str] = []

    raw_boxes: list[Box] = []
    texts: list[TextItem] = []
    raw_connectors: list[tuple[list[tuple[float, float]], bool, bool, bool]] = []
    next_id = 0

    for m in TAG_RE.finditer(svg_src):
        if m.group("tag") is None:
            continue
        tag = m.group("tag").lower()
        attrs = parse_attrs(m.group("attrs"))
        style = parse_style_map(attrs.get("style"))
        is_close = bool(m.group("close"))
        is_empty = bool(m.group("empty"))

        if tag in {"g", "svg"} or tag in DEFINITION_TAGS:
            if is_close:
                if stack:
                    stack.pop()
                    tags_stack.pop()
            elif not is_empty:
                nested_svg = tag == "svg" and bool(stack)
                stack.append(None if nested_svg else parse_translation(attrs))
                tags_stack.append(tag)
            continue

        if is_close or any(t in DEFINITION_TAGS for t in tags_stack):
            continue

        frame: tuple[float, float] | None = (0.0, 0.0)
        for step in stack + [parse_translation(attrs)]:
            if step is None or frame is None:
                frame = None
                break
            frame = (frame[0] + step[0], frame[1] + step[1])
        if frame is None:
            continue
        dx, dy = frame

        if tag == "rect":
            x, y, w, h = (get_num(attrs, k) for k in ("x", "y", "width", "height"))
            if None in (x, y, w, h):
                continue
            assert x is not None and y is not None and w is not None and h is not None
            rx = get_num(attrs, "rx") or 0.0
            stroke = get_prop(attrs, style, "stroke", "none").lower()
            sw_str = get_prop(attrs, style, "stroke-width", "1")
            try:
                sw = float(sw_str.replace("px", ""))
            except ValueError:
                sw = 1.0
            fill = get_prop(attrs, style, "fill", "#ffffff").lower()
            dash = get_prop(attrs, style, "stroke-dasharray", "")
            is_dashed = bool(dash and dash.lower() != "none")

            # SPEC §2.1 Ignored elements
            if stroke in {"none", "transparent", ""} or sw <= 0:
                continue
            if w >= 0.92 * vw and h >= 0.92 * vh:
                continue
            if w < NODE_MIN_W or h < NODE_MIN_H:
                continue
            if h <= TAG_MAX_H and rx <= TAG_MAX_RX:
                continue

            line_no = svg_src.count("\n", 0, m.start()) + 1
            raw_boxes.append(
                Box(
                    id=next_id,
                    x=x + dx,
                    y=y + dy,
                    w=w,
                    h=h,
                    offset=m.start(),
                    line=line_no,
                    fill=fill,
                    stroke=stroke,
                    dashed=is_dashed,
                    data_role=attrs.get("data-role"),
                )
            )
            next_id += 1

        elif tag == "polygon":
            pts = parse_points_attr(attrs.get("points", ""))
            stroke = get_prop(attrs, style, "stroke", "none").lower()
            if len(pts) >= 3 and stroke not in {"none", "transparent", ""}:
                xs = [p[0] + dx for p in pts]
                ys = [p[1] + dy for p in pts]
                bx, by = min(xs), min(ys)
                bw, bh = max(xs) - bx, max(ys) - by
                if bw >= NODE_MIN_W * 0.75 and bh >= NODE_MIN_H:
                    fill = get_prop(attrs, style, "fill", "#ffffff").lower()
                    dash = get_prop(attrs, style, "stroke-dasharray", "")
                    raw_boxes.append(
                        Box(
                            id=next_id,
                            x=bx,
                            y=by,
                            w=bw,
                            h=bh,
                            offset=m.start(),
                            line=svg_src.count("\n", 0, m.start()) + 1,
                            fill=fill,
                            stroke=stroke,
                            dashed=bool(dash and dash.lower() != "none"),
                            data_role=attrs.get("data-role"),
                        )
                    )
                    next_id += 1

        elif tag == "text":
            tx, ty = get_num(attrs, "x"), get_num(attrs, "y")
            end_m = TEXT_END_RE.search(svg_src, m.end())
            if tx is None or ty is None or end_m is None:
                continue
            inner = svg_src[m.end():end_m.start()]
            words = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", inner)).split())
            if not words:
                continue
            fs_raw = get_prop(attrs, style, "font-size", "12").replace("px", "")
            try:
                fs = float(fs_raw)
            except ValueError:
                fs = 12.0
            ff = get_prop(attrs, style, "font-family", "").lower()
            is_mono = "mono" in ff or "consolas" in ff or "courier" in ff
            ls_raw = get_prop(attrs, style, "letter-spacing", "0")
            ls = 0.0
            try:
                if ls_raw.endswith("em"):
                    ls = float(ls_raw[:-2]) * fs
                else:
                    ls = float(ls_raw.replace("px", ""))
            except ValueError:
                ls = 0.0
            anchor = get_prop(attrs, style, "text-anchor", "start").lower()
            est_w = estimate_text_width(words, fs, is_mono, ls)
            texts.append(
                TextItem(
                    x=tx + dx,
                    y=ty + dy,
                    offset=m.start(),
                    text=words,
                    font_size=fs,
                    is_mono=is_mono,
                    letter_spacing=ls,
                    anchor=anchor,
                    est_w=est_w,
                    est_h=fs * 1.25,
                )
            )

        elif tag in {"path", "line", "polyline"}:
            has_end = bool(get_prop(attrs, style, "marker-end", ""))
            has_start = bool(get_prop(attrs, style, "marker-start", ""))
            if not has_end and not has_start:
                continue
            if "spoke" in attrs.get("class", "").split():
                continue
            pts = []
            if tag == "line":
                coords = [get_num(attrs, k) for k in ("x1", "y1", "x2", "y2")]
                if None not in coords:
                    pts = [(coords[0] + dx, coords[1] + dy), (coords[2] + dx, coords[3] + dy)]  # type: ignore[operator]
            elif tag == "polyline":
                pts = [(px + dx, py + dy) for px, py in parse_points_attr(attrs.get("points", ""))]
            else:
                pts = [(px + dx, py + dy) for px, py in parse_path_points(attrs.get("d", ""))]
            if len(pts) >= 2:
                dash = get_prop(attrs, style, "stroke-dasharray", "")
                is_dashed = bool(dash and dash.lower() != "none")
                raw_connectors.append((pts, has_start, has_end, is_dashed))

    # Separate containers (boxes holding >= 2 other boxes, or 1 box with >= 3x area)
    containers: list[Box] = []
    leaf_boxes: list[Box] = []
    for b in raw_boxes:
        inner = [other for other in raw_boxes if other.id != b.id and contained(other, b)]
        if len(inner) >= 2 or (len(inner) == 1 and b.area >= 3.0 * inner[0].area):
            b.kind = "container"
            containers.append(b)
        else:
            leaf_boxes.append(b)

    # Associate each text with the latest leaf box declared before it that holds its anchor
    # (matches verify_geometry.py paint-order ownership even when boxes overlap).
    for t in texts:
        prior = [
            b for b in leaf_boxes
            if b.offset < t.offset and (b.x - 2.0 <= t.x <= b.right + 2.0) and (b.y - 2.0 <= t.y <= b.bottom + 4.0)
        ]
        if prior:
            owner = max(prior, key=lambda b: b.offset)
            owner.texts.append(t)
        else:
            any_enclosing = [
                b for b in leaf_boxes
                if (b.x - 2.0 <= t.x <= b.right + 2.0) and (b.y - 2.0 <= t.y <= b.bottom + 4.0)
            ]
            if any_enclosing:
                owner = min(any_enclosing, key=lambda b: b.area)
                owner.texts.append(t)

    # Compute label and estimated text bounding box per leaf box (SPEC §2.3)
    for b in leaf_boxes:
        if not b.texts:
            b.label = f"box@{b.x:g},{b.y:g}"
            continue
        content_texts = [
            t for t in b.texts
            if not (t.font_size <= 8.5 and t.text.isupper() and t.text.isascii() and len(b.texts) > 1)
        ]
        if not content_texts:
            content_texts = b.texts
        primary = max(content_texts, key=lambda t: (not t.is_mono, t.font_size, -t.offset))
        b.label = primary.text[:40]

        min_lx = float("inf")
        max_rx = float("-inf")
        min_ty = float("inf")
        max_by = float("-inf")
        for t in content_texts:
            if t.anchor == "middle":
                lx, rx = t.x - t.est_w * 0.5, t.x + t.est_w * 0.5
            elif t.anchor == "end":
                lx, rx = t.x - t.est_w, t.x
            else:
                lx, rx = t.x, t.x + t.est_w
            ty = t.y - t.font_size * 0.85
            by = t.y + t.font_size * 0.25
            min_lx = min(min_lx, lx)
            max_rx = max(max_rx, rx)
            min_ty = min(min_ty, ty)
            max_by = max(max_by, by)
        b.text_w = max(0.0, max_rx - min_lx)
        b.text_h = max(0.0, max_by - min_ty)

    # Reconstruct directed edges among leaf_boxes (SPEC §2.2)
    def match_box(px: float, py: float) -> Box | None:
        near = [b for b in leaf_boxes if outside_distance(px, py, b) <= ENDPOINT_REACH]
        if not near:
            return None
        return min(near, key=lambda b: (outside_distance(px, py, b), b.area))

    edges: list[Edge] = []
    for pts, has_start, has_end, is_dashed in raw_connectors:
        b_start = match_box(pts[0][0], pts[0][1])
        b_end = match_box(pts[-1][0], pts[-1][1])
        if b_start is None or b_end is None or b_start.id == b_end.id:
            continue
        if has_end:
            edges.append(Edge(u=b_start.id, v=b_end.id, points=pts, dashed=is_dashed))
        if has_start and not has_end:
            edges.append(Edge(u=b_end.id, v=b_start.id, points=list(reversed(pts)), dashed=is_dashed))

    # Classify Annotation vs Node (SPEC §2.1)
    solid_in: dict[int, int] = {b.id: 0 for b in leaf_boxes}
    solid_out: dict[int, int] = {b.id: 0 for b in leaf_boxes}
    for e in edges:
        if not e.dashed:
            solid_out[e.u] = solid_out.get(e.u, 0) + 1
            solid_in[e.v] = solid_in.get(e.v, 0) + 1

    has_any_solid_edge = any(not e.dashed for e in edges)
    nodes: list[Box] = []
    annotations: list[Box] = []
    for b in leaf_boxes:
        role = (b.data_role or "").lower()
        deg = solid_in[b.id] + solid_out[b.id]
        if role == "note" or (has_any_solid_edge and (deg == 0 or (b.dashed and solid_out[b.id] == 0))):
            b.kind = "annotation"
            annotations.append(b)
        else:
            b.kind = "node"
            nodes.append(b)

    if not nodes and annotations:
        for b in annotations:
            b.kind = "node"
        nodes = annotations
        annotations = []

    node_ids = {b.id for b in nodes}
    node_map = {b.id: b for b in nodes}

    for e in edges:
        if e.dashed or e.u not in node_ids or e.v not in node_ids:
            e.is_aux = True

    # Iteratively break directed cycles in SCCs by marking the most backward-pointing cycle edge as aux
    mark_scc_back_edges(nodes, edges, node_map)

    return ParsedDiagram(
        canvas=canvas,
        applicable=applicable,
        skip_reason=skip_reason,
        nodes=nodes,
        annotations=annotations,
        containers=containers,
        edges=edges,
    )


def find_nontrivial_sccs(node_ids: list[int], active_edges: list[Edge]) -> list[set[int]]:
    adj: dict[int, list[int]] = {nid: [] for nid in node_ids}
    for e in active_edges:
        adj[e.u].append(e.v)

    idx_counter = 0
    indices: dict[int, int] = {}
    lowlink: dict[int, int] = {}
    on_stack: set[int] = set()
    stack: list[int] = []
    nontrivial: list[set[int]] = []

    def strongconnect(v: int) -> None:
        nonlocal idx_counter
        indices[v] = idx_counter
        lowlink[v] = idx_counter
        idx_counter += 1
        stack.append(v)
        on_stack.add(v)
        for w in adj[v]:
            if w not in indices:
                strongconnect(w)
                lowlink[v] = min(lowlink[v], lowlink[w])
            elif w in on_stack:
                lowlink[v] = min(lowlink[v], indices[w])
        if lowlink[v] == indices[v]:
            comp: set[int] = set()
            while True:
                w = stack.pop()
                on_stack.remove(w)
                comp.add(w)
                if w == v:
                    break
            if len(comp) > 1:
                nontrivial.append(comp)

    for nid in node_ids:
        if nid not in indices:
            strongconnect(nid)
    return nontrivial


def mark_scc_back_edges(nodes: list[Box], edges: list[Edge], node_map: dict[int, Box]) -> None:
    node_ids = [b.id for b in nodes]
    for _ in range(len(edges) + 1):
        active = [e for e in edges if not e.is_aux]
        sccs = find_nontrivial_sccs(node_ids, active)
        if not sccs:
            break
        for comp in sccs:
            comp_edges = [e for e in active if e.u in comp and e.v in comp]
            if not comp_edges:
                continue
            # Feedback edge in a cycle is the one with the largest backward displacement (min dx + dy)
            back_edge = min(
                comp_edges,
                key=lambda e: (node_map[e.v].cx - node_map[e.u].cx) + (node_map[e.v].cy - node_map[e.u].cy),
            )
            back_edge.is_aux = True


# ---------------------------------------------------------------------------
# Scoring Curves & Math Utilities
# ---------------------------------------------------------------------------

def ramp(x: float, a: float, b: float) -> float:
    if b == a:
        return 100.0 if x >= b else 0.0
    t = (x - a) / (b - a)
    return max(0.0, min(1.0, t)) * 100.0


def trapezoid(x: float, a: float, b: float, c: float, d: float) -> float:
    if b <= x <= c:
        return 100.0
    if x <= a or x >= d:
        return 0.0
    if x < b:
        return ((x - a) / (b - a)) * 100.0
    return ((d - x) / (d - c)) * 100.0


def average_ranks(values: list[float]) -> list[float]:
    n = len(values)
    indexed = sorted(enumerate(values), key=lambda kv: kv[1])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and abs(indexed[j + 1][1] - indexed[i][1]) <= 1e-9:
            j += 1
        avg_r = (i + j) * 0.5 + 1.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_r
        i = j + 1
    return ranks


def spearman_corr(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3 or len(xs) != len(ys):
        return None
    rx = average_ranks(xs)
    ry = average_ranks(ys)
    mx = sum(rx) / len(rx)
    my = sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den_x = math.sqrt(sum((a - mx) ** 2 for a in rx))
    den_y = math.sqrt(sum((b - my) ** 2 for b in ry))
    if den_x <= 1e-9 or den_y <= 1e-9:
        return None
    return max(-1.0, min(1.0, num / (den_x * den_y)))


def count_clusters_1d(vals: list[float], tol: float) -> list[list[float]]:
    if not vals:
        return []
    s = sorted(vals)
    clusters: list[list[float]] = [[s[0]]]
    for v in s[1:]:
        if v - clusters[-1][-1] <= tol:
            clusters[-1].append(v)
        else:
            clusters.append([v])
    return clusters


def largest_empty_rectangles(
    ux: float, uy: float, uw: float, uh: float, boxes: list[Box]
) -> tuple[tuple[float, float, float, float], tuple[float, float, float, float]]:
    """Exact Largest Empty Rectangle (LER) and top-left corner empty rectangle inside UnionBBox."""
    if uw <= 0 or uh <= 0:
        z = (ux, uy, 0.0, 0.0)
        return z, z

    xs_set = {ux, ux + uw}
    ys_set = {uy, uy + uh}
    for b in boxes:
        xs_set.add(max(ux, min(ux + uw, b.x)))
        xs_set.add(max(ux, min(ux + uw, b.right)))
        ys_set.add(max(uy, min(uy + uh, b.y)))
        ys_set.add(max(uy, min(uy + uh, b.bottom)))

    xs = sorted(xs_set)
    ys = sorted(ys_set)
    nx = len(xs) - 1
    ny = len(ys) - 1
    if nx <= 0 or ny <= 0:
        z = (ux, uy, 0.0, 0.0)
        return z, z

    occ = [[False] * nx for _ in range(ny)]
    for j in range(ny):
        cy = 0.5 * (ys[j] + ys[j + 1])
        if ys[j + 1] - ys[j] <= 0.5:
            continue
        for i in range(nx):
            cx = 0.5 * (xs[i] + xs[i + 1])
            if xs[i + 1] - xs[i] <= 0.5:
                continue
            for b in boxes:
                if b.x < cx < b.right and b.y < cy < b.bottom:
                    occ[j][i] = True
                    break

    heights = [0.0] * nx
    top_idx = [0] * nx
    best_area = 0.0
    best_rect = (ux, uy, 0.0, 0.0)
    tl_area = 0.0
    tl_rect = (ux, uy, 0.0, 0.0)

    for j in range(ny):
        dy = ys[j + 1] - ys[j]
        for i in range(nx):
            if occ[j][i]:
                heights[i] = 0.0
                top_idx[i] = j + 1
            else:
                if heights[i] == 0.0:
                    top_idx[i] = j
                heights[i] += dy

        for l in range(nx):
            if heights[l] <= 0.0:
                continue
            min_h = heights[l]
            max_top = top_idx[l]
            for r in range(l, nx):
                if heights[r] <= 0.0:
                    break
                if heights[r] < min_h:
                    min_h = heights[r]
                    max_top = top_idx[r]
                w = xs[r + 1] - xs[l]
                area = w * min_h
                if area > best_area:
                    best_area = area
                    best_rect = (xs[l], ys[max_top], w, min_h)
                if l == 0 and max_top == 0 and area > tl_area:
                    tl_area = area
                    tl_rect = (xs[0], ys[0], w, min_h)

    return best_rect, tl_rect


def union_covered_area(ux: float, uy: float, uw: float, uh: float, boxes: list[Box]) -> float:
    if uw <= 0 or uh <= 0 or not boxes:
        return 0.0
    xs = sorted({ux, ux + uw} | {max(ux, min(ux + uw, v)) for b in boxes for v in (b.x, b.right)})
    ys = sorted({uy, uy + uh} | {max(uy, min(uy + uh, v)) for b in boxes for v in (b.y, b.bottom)})
    area = 0.0
    for j in range(len(ys) - 1):
        cy = 0.5 * (ys[j] + ys[j + 1])
        dy = ys[j + 1] - ys[j]
        for i in range(len(xs) - 1):
            cx = 0.5 * (xs[i] + xs[i + 1])
            dx = xs[i + 1] - xs[i]
            if any(b.x < cx < b.right and b.y < cy < b.bottom for b in boxes):
                area += dx * dy
    return area


# ---------------------------------------------------------------------------
# Layout Mode & 4-Pillar Evaluation (SPEC §2.4, §3, §4)
# ---------------------------------------------------------------------------

def determine_layout_mode(main_edges: list[Edge], node_map: dict[int, Box], requested: str) -> str:
    if requested in {"lr", "tb", "hybrid"}:
        return requested
    if not main_edges:
        return "hybrid"
    horiz = 0
    vert = 0
    for e in main_edges:
        u, v = node_map[e.u], node_map[e.v]
        dx = abs(v.cx - u.cx)
        dy = abs(v.cy - u.cy)
        if dx >= dy:
            horiz += 1
        else:
            vert += 1
    total = len(main_edges)
    if horiz / total > 0.75:
        return "lr"
    if vert / total > 0.75:
        return "tb"
    return "hybrid"


def is_store_style(box: Box) -> bool:
    role = (box.data_role or "").lower()
    if role == "store":
        return True
    f = box.fill.replace(" ", "")
    if f in {"#ececec", "#eaeaea", "#e8e8e8", "#e5e5e5"}:
        return True
    if f.startswith("rgba(") and ("0.05)" in f or "0.06)" in f or "0.04)" in f):
        return True
    return False


def band_for_pillar(score: float) -> str:
    if score >= 70.0:
        return "Green"
    if score < 35.0:
        return "Red"
    return "Yellow"


def load_verify_geometry_count(path: Path) -> int | None:
    candidates = [
        Path(__file__).resolve().parent / "verify_geometry.py",
        Path(__file__).resolve().parent.parent.parent / "skills" / "diagram-design" / "scripts" / "verify_geometry.py",
    ]
    for script_path in candidates:
        if script_path.exists():
            spec = importlib.util.spec_from_file_location("_verify_geometry_mod", script_path)
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                findings = mod.check(path)
                return len(findings)
    return None


def evaluate_diagram(path: Path, layout_arg: str = "auto", with_geometry: bool = False, force: bool = False) -> dict[str, Any]:
    # Auto mode selection by rank coherence.
    # The arrow-majority vote misreads stage-column layouts (many vertical
    # arrows inside zones, reading order left-to-right across zones) as tb.
    # Instead evaluate every mode and pick the one whose depth-vs-potential
    # Spearman rank coherence is highest. All candidate values are kept in
    # the result so the choice can be audited afterwards. Ties prefer the
    # old majority-vote mode, then hybrid/lr/tb. If no mode yields a
    # coherence value, fall back to the majority-vote mode.
    #
    # Switch condition: overriding the majority vote
    # is only allowed when the winning mode's rank coherence is at/above
    # 0.94, the point where the Pillar 1 coherence ramp already saturates
    # at full marks (ramp(rank_coherence, 0.25, 0.94)). Adversarial checks
    # showed flips/rewires recovering large scores by picking the axis
    # whose coherence survived (all at/below 0.909), while the genuine
    # stage-column case sits at 0.982. A majority verdict of "hybrid"
    # counts as a verdict too: leaving it for lr/tb is a switch and needs
    # the same threshold. Staying with the majority mode never needs it.
    # A blocked switch keeps the majority result and records the block
    # (attempted mode, its coherence, the threshold) for audit.
    if layout_arg == "auto":
        probe = parse_diagram(path, force=force)
        if probe.applicable:
            probe_nodes = {b.id: b for b in probe.nodes}
            probe_edges = [e for e in probe.edges if not e.is_aux and e.u in probe_nodes and e.v in probe_nodes]
            majority_mode = determine_layout_mode(probe_edges, probe_nodes, "auto")
            candidates = {
                mode: evaluate_diagram(path, layout_arg=mode, with_geometry=with_geometry, force=force)
                for mode in ("lr", "tb", "hybrid")
            }

            def coherence_of(res: dict[str, Any]) -> float | None:
                if not res.get("applicable"):
                    return None
                return res["pillars"]["flow_coherence"]["metrics"]["rank_coherence"]

            preference = [majority_mode, "hybrid", "lr", "tb"]
            best_mode: str | None = None
            best_coherence: float | None = None
            for mode in dict.fromkeys(preference):
                coh = coherence_of(candidates[mode])
                if coh is not None and (best_coherence is None or coh > best_coherence):
                    best_mode, best_coherence = mode, coh
            switch_threshold = 0.94
            switch_blocked: dict[str, Any] | None = None
            if best_mode is None:
                best_mode = majority_mode
            elif best_mode != majority_mode and best_coherence < switch_threshold:
                switch_blocked = {
                    "attempted_mode": best_mode,
                    "attempted_rank_coherence": best_coherence,
                    "threshold": switch_threshold,
                }
                best_mode = majority_mode
            chosen = candidates[best_mode]
            chosen["layout_mode_candidates"] = {
                mode: {
                    "rank_coherence": coherence_of(res),
                    "overall_score": res.get("overall_score"),
                    "band": res.get("band"),
                }
                for mode, res in candidates.items()
            }
            if switch_blocked is not None:
                chosen["layout_mode_selected_by"] = "arrow_majority_switch_blocked"
            elif best_coherence is not None:
                chosen["layout_mode_selected_by"] = "rank_coherence"
            else:
                chosen["layout_mode_selected_by"] = "arrow_majority_fallback"
            chosen["layout_mode_majority_vote"] = majority_mode
            chosen["layout_mode_switch_blocked"] = switch_blocked
            return chosen

    parsed = parse_diagram(path, force=force)
    if not parsed.applicable:
        return {
            "file": path.name,
            "applicable": False,
            "skip_reason": parsed.skip_reason,
        }

    all_boxes = parsed.nodes + parsed.annotations
    if not all_boxes:
        return {
            "file": path.name,
            "applicable": False,
            "skip_reason": "no scored boxes found",
        }

    vx, vy, vw, vh = parsed.canvas
    ux = min(b.x for b in all_boxes)
    uy = min(b.y for b in all_boxes)
    ur = max(b.right for b in all_boxes)
    ub = max(b.bottom for b in all_boxes)
    uw = max(1.0, ur - ux)
    uh = max(1.0, ub - uy)
    su = uw * uh
    sc = max(1.0, vw * vh)

    cx_min = min(b.cx for b in all_boxes)
    cx_span = max(1.0, max(b.cx for b in all_boxes) - cx_min)
    cy_min = min(b.cy for b in all_boxes)
    cy_span = max(1.0, max(b.cy for b in all_boxes) - cy_min)

    def norm_xy(b: Box) -> tuple[float, float]:
        return (b.cx - cx_min) / cx_span, (b.cy - cy_min) / cy_span

    node_map = {b.id: b for b in parsed.nodes}
    main_edges = [e for e in parsed.edges if not e.is_aux and e.u in node_map and e.v in node_map]
    layout_mode = determine_layout_mode(main_edges, node_map, layout_arg)

    def potential(b: Box) -> float:
        nx, ny = norm_xy(b)
        if layout_mode == "lr":
            return 0.85 * nx + 0.15 * ny
        if layout_mode == "tb":
            return 0.15 * nx + 0.85 * ny
        return 0.50 * nx + 0.50 * ny

    # Pre-compute LER & top-left corner empty rectangle (used by Pillar 2 and entry advice)
    ler_rect, tl_rect = largest_empty_rectangles(ux, uy, uw, uh, all_boxes)
    ler_area = ler_rect[2] * ler_rect[3]
    tl_area = tl_rect[2] * tl_rect[3]
    mean_box_area = statistics.mean(b.area for b in all_boxes)
    ler_ratio = ler_area / su
    ler_boxes = ler_area / max(1.0, mean_box_area)
    tl_ratio = tl_area / su
    tl_boxes = tl_area / max(1.0, mean_box_area)

    med_h = statistics.median(b.h for b in all_boxes)
    med_w = statistics.median(b.w for b in all_boxes)

    # -----------------------------------------------------------------------
    # Pillar 1: Flow & Anchor Coherence (weight 2)
    # -----------------------------------------------------------------------
    indeg = {b.id: 0 for b in parsed.nodes}
    outdeg = {b.id: 0 for b in parsed.nodes}
    adj: dict[int, list[int]] = {b.id: [] for b in parsed.nodes}
    undir: dict[int, list[int]] = {b.id: [] for b in parsed.nodes}
    for e in main_edges:
        outdeg[e.u] += 1
        indeg[e.v] += 1
        adj[e.u].append(e.v)
        undir[e.u].append(e.v)
        undir[e.v].append(e.u)

    wccs: list[list[int]] = []
    seen_wcc: set[int] = set()
    for b in parsed.nodes:
        if b.id in seen_wcc:
            continue
        comp: list[int] = []
        q = deque([b.id])
        seen_wcc.add(b.id)
        while q:
            u = q.popleft()
            comp.append(u)
            for w in undir[u]:
                if w not in seen_wcc:
                    seen_wcc.add(w)
                    q.append(w)
        wccs.append(comp)
    wccs.sort(key=len, reverse=True)
    primary_wcc = set(wccs[0]) if wccs else set()

    sources: list[Box] = []
    depths: dict[int, int] = {}
    comp_corrs: list[tuple[int, float]] = []
    inversion_nodes: list[tuple[Box, Box, float]] = []

    def reachable_count(start_nid: int) -> int:
        vis = {start_nid}
        rq = deque([start_nid])
        while rq:
            cur = rq.popleft()
            for nxt in adj[cur]:
                if nxt not in vis:
                    vis.add(nxt)
                    rq.append(nxt)
        return len(vis)

    aux_side_sources: set[int] = set()
    for comp in wccs:
        comp_sources = [nid for nid in comp if indeg[nid] == 0 and outdeg[nid] >= 1]
        if not comp_sources and len(comp) > 1:
            comp_sources = [min(comp, key=lambda nid: potential(node_map[nid]))]
        if not comp_sources:
            continue

        reach = {sid: reachable_count(sid) for sid in comp_sources}
        max_reach = max(reach.values())
        main_sources = [sid for sid in comp_sources if reach[sid] >= max(2, int(max_reach * 0.5))]
        if not main_sources:
            main_sources = comp_sources
        side_sources = [sid for sid in comp_sources if sid not in main_sources]
        aux_side_sources.update(side_sources)

        for sid in main_sources:
            sources.append(node_map[sid])

        comp_depth: dict[int, int] = {}
        dq: deque[int] = deque()
        for sid in main_sources:
            comp_depth[sid] = 0
            dq.append(sid)
        while dq:
            u = dq.popleft()
            for v in adj[u]:
                if v not in comp_depth:
                    comp_depth[v] = comp_depth[u] + 1
                    dq.append(v)

        # Assign side-feeder depths relative to where they join the main flow
        for sid in side_sources:
            join_depths = [comp_depth[v] for v in adj[sid] if v in comp_depth]
            comp_depth[sid] = max(0, min(join_depths) - 1) if join_depths else 0
            dq.append(sid)
            while dq:
                u = dq.popleft()
                for v in adj[u]:
                    if v not in comp_depth:
                        comp_depth[v] = comp_depth[u] + 1
                        dq.append(v)
        depths.update(comp_depth)

        if len(comp_depth) >= 4:
            c_ids = list(comp_depth.keys())
            ds = [float(comp_depth[nid]) for nid in c_ids]
            ps = [potential(node_map[nid]) for nid in c_ids]
            rho = spearman_corr(ds, ps)
            if rho is not None:
                comp_corrs.append((len(c_ids), rho))

            for e in main_edges:
                if e.u in comp_depth and e.v in comp_depth and comp_depth[e.v] > comp_depth[e.u]:
                    dp = potential(node_map[e.v]) - potential(node_map[e.u])
                    if dp < -0.05:
                        inversion_nodes.append((node_map[e.v], node_map[e.u], dp))

    rank_coherence: float | None = None
    if comp_corrs:
        total_w = sum(w for w, _ in comp_corrs)
        rank_coherence = sum(w * r for w, r in comp_corrs) / total_w

    # Forward-Edge Ratio (jitter-tolerant: ignores sub-box alignment jitter so Pillar 4 owns micro-jitter)
    back_tol_x = max(8.0, med_w * 0.25)
    back_tol_y = max(8.0, med_h * 0.65)
    fwd_ok = 0
    backward_edges: list[tuple[Box, Box]] = []
    for e in main_edges:
        u, v = node_map[e.u], node_map[e.v]
        dx = v.cx - u.cx
        dy = v.cy - u.cy
        if layout_mode == "lr":
            ok = dx >= -back_tol_x
        elif layout_mode == "tb":
            ok = dy >= -back_tol_y
        else:
            ok = (dx >= -back_tol_x and dy >= -back_tol_y) and (dx > 4.0 or dy > 4.0)
        if ok:
            fwd_ok += 1
        else:
            backward_edges.append((u, v))

    forward_ratio: float | None = (fwd_ok / len(main_edges)) if main_edges else None

    # Anchor Fit (primary entry & store nodes)
    primary_entries = [b for b in sources if b.id in primary_wcc]
    secondary_entries = [b for b in sources if b.id not in primary_wcc]
    stores = [b for b in parsed.nodes if is_store_style(b)]

    anchor_checks: list[float] = []
    floating_entries: list[Box] = []
    scattered_stores: list[Box] = []

    for b in primary_entries:
        nx, ny = norm_xy(b)
        top_gap_norm = (b.y - uy) / uh
        if layout_mode == "lr":
            # Even in LR mode, if the entry floats mid-height leaving a >= 2-box top-left void, penalize slightly
            if nx <= 0.25 and tl_boxes < 2.2:
                ok_val = 1.0
            elif nx <= 0.25:
                ok_val = max(0.55, 1.0 - (tl_boxes - 2.0) * 0.15)
            else:
                ok_val = max(0.0, 1.0 - (nx - 0.25) / 0.35)
        elif layout_mode == "tb":
            ok_val = 1.0 if ny <= 0.25 else max(0.0, 1.0 - (ny - 0.25) / 0.35)
        else:
            in_x = nx <= 0.35
            in_y = top_gap_norm <= 0.08
            if in_x and in_y:
                ok_val = 1.0
            else:
                pen_x = max(0.0, (nx - 0.35) / 0.30)
                pen_y = max(0.0, (top_gap_norm - 0.05) / 0.25)
                ok_val = max(0.0, 1.0 - max(pen_x, pen_y))
        anchor_checks.append(ok_val)

        if top_gap_norm > 0.10 and tl_boxes >= 1.8:
            if b not in floating_entries:
                floating_entries.append(b)
            for v_id in adj.get(b.id, []):
                partner = node_map[v_id]
                if abs(partner.cy - b.cy) <= 8.0 and (partner.y - uy) / uh > 0.10:
                    if partner not in floating_entries:
                        floating_entries.append(partner)

    for b in secondary_entries:
        nx, ny = norm_xy(b)
        ok_val = 1.0 if (nx <= 0.35 or ny <= 0.30) else 0.0
        anchor_checks.append(ok_val)

    for b in stores:
        nx, ny = norm_xy(b)
        if layout_mode == "lr":
            pos_ok = nx >= 0.70
        elif layout_mode == "tb":
            pos_ok = ny >= 0.70
        else:
            pos_ok = nx >= 0.65 or ny >= 0.75

        order_ok = True
        for e in main_edges:
            if e.v == b.id:
                u = node_map[e.u]
                if potential(b) + 0.03 < potential(u):
                    order_ok = False
        if pos_ok and order_ok:
            anchor_checks.append(1.0)
        elif pos_ok and not order_ok:
            anchor_checks.append(0.20)
            scattered_stores.append(b)
        else:
            anchor_checks.append(0.0)
            scattered_stores.append(b)

    anchor_fit: float | None = (sum(anchor_checks) / len(anchor_checks)) if anchor_checks else None

    p1_parts: list[tuple[float, float]] = []
    if rank_coherence is not None:
        p1_parts.append((0.45, ramp(rank_coherence, 0.25, 0.94)))
    if forward_ratio is not None:
        p1_parts.append((0.35, ramp(forward_ratio, 0.60, 0.94)))
    if anchor_fit is not None:
        p1_parts.append((0.20, ramp(anchor_fit, 0.40, 1.00)))

    if p1_parts:
        w_sum = sum(w for w, _ in p1_parts)
        p1_score = sum(w * s for w, s in p1_parts) / w_sum
    else:
        p1_score = 80.0

    # -----------------------------------------------------------------------
    # Pillar 2: Whitespace & Packing Balance (weight 2)
    # -----------------------------------------------------------------------
    if ler_boxes < 2.0:
        ler_score = 100.0
    else:
        ler_score = ramp(1.0 - ler_ratio, 0.58, 0.86)
        if ler_boxes >= 3.0:
            ler_score -= min(22.0, (ler_boxes - 3.0) * 5.5)
    if tl_boxes >= 1.8:
        ler_score -= min(35.0, (tl_boxes - 1.5) * 14.0)
    ler_score = max(0.0, min(100.0, ler_score))

    sum_box_area = sum(b.area for b in all_boxes)
    covered_area = union_covered_area(ux, uy, uw, uh, all_boxes)
    union_packing = sum_box_area / su
    canvas_packing = sum_box_area / (sc * 0.85)
    eff_packing = min(union_packing, canvas_packing)
    overlap_excess = max(0.0, (sum_box_area - covered_area) / max(1.0, sum_box_area))

    pack_score = trapezoid(eff_packing, 0.13, 0.28, 0.62, 0.82)
    if overlap_excess > 0.02:
        pack_score = max(0.0, pack_score - overlap_excess * 180.0)

    overflow_area = 0.0
    for b in all_boxes:
        ix1 = max(vx, b.x)
        iy1 = max(vy, b.y)
        ix2 = min(vx + vw, b.right)
        iy2 = min(vy + vh, b.bottom)
        in_area = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
        overflow_area += max(0.0, b.area - in_area)

    p2_score = max(0.0, min(100.0, 0.55 * ler_score + 0.45 * pack_score))

    w_cx = sum(b.cx * b.area for b in all_boxes) / max(1.0, sum_box_area)
    w_cy = sum(b.cy * b.area for b in all_boxes) / max(1.0, sum_box_area)
    com_dx = (w_cx - (ux + uw * 0.5)) / uw
    com_dy = (w_cy - (uy + uh * 0.5)) / uh

    # -----------------------------------------------------------------------
    # Pillar 3: Box Content Fill with Column/Row Protection (weight 1)
    # -----------------------------------------------------------------------
    col_groups: list[list[Box]] = []
    for b in all_boxes:
        placed = False
        for g in col_groups:
            if abs(g[0].x - b.x) <= ALIGN_TOL and abs(g[0].right - b.right) <= ALIGN_TOL:
                g.append(b)
                placed = True
                break
        if not placed:
            col_groups.append([b])

    row_groups: list[list[Box]] = []
    for b in all_boxes:
        placed = False
        for g in row_groups:
            if abs(g[0].y - b.y) <= ALIGN_TOL and abs(g[0].bottom - b.bottom) <= ALIGN_TOL:
                g.append(b)
                placed = True
                break
        if not placed:
            row_groups.append([b])

    col_max_tw = {id(b): max(u.text_w for u in g) for g in col_groups for b in g}
    row_max_th = {id(b): max(u.text_h for u in g) for g in row_groups for b in g}

    w_fills: list[float] = []
    h_fills: list[float] = []
    oversized_boxes: list[Box] = []
    for b in all_boxes:
        if b.text_w <= 0 or b.text_h <= 0:
            continue
        fw = col_max_tw[id(b)] / max(1.0, b.w)
        fh = row_max_th[id(b)] / max(1.0, b.h)
        w_fills.append(fw)
        h_fills.append(fh)
        if fw < 0.34 or fh < 0.46:
            oversized_boxes.append(b)

    w_med = statistics.median(w_fills) if w_fills else 0.60
    h_med = statistics.median(h_fills) if h_fills else 0.55
    oversized_rate = len(oversized_boxes) / max(1, len(w_fills))

    w_score = trapezoid(w_med, 0.20, 0.42, 0.88, 1.02)
    h_score = trapezoid(h_med, 0.26, 0.50, 0.85, 0.98)
    p3_score = max(0.0, min(100.0, 0.55 * w_score + 0.45 * h_score - oversized_rate * 25.0))

    # -----------------------------------------------------------------------
    # Pillar 4: Alignment & Grid Economy (weight 1)
    # -----------------------------------------------------------------------
    m_cnt = len(all_boxes)
    if m_cnt <= 1:
        align_rate = 1.0
        kx, ky = 1, 1
        p4_score = 100.0
        misaligned_boxes: list[Box] = []
    else:
        ax_hits = 0
        ay_hits = 0
        misaligned_boxes = []
        for b in all_boxes:
            x_ok = any(
                other.id != b.id
                and (
                    abs(other.x - b.x) <= ALIGN_TOL
                    or abs(other.cx - b.cx) <= ALIGN_TOL
                    or abs(other.right - b.right) <= ALIGN_TOL
                )
                for other in all_boxes
            )
            y_ok = any(
                other.id != b.id
                and (
                    abs(other.y - b.y) <= ALIGN_TOL
                    or abs(other.cy - b.cy) <= ALIGN_TOL
                    or abs(other.bottom - b.bottom) <= ALIGN_TOL
                )
                for other in all_boxes
            )
            if x_ok:
                ax_hits += 1
            if y_ok:
                ay_hits += 1
            if not x_ok and not y_ok:
                misaligned_boxes.append(b)

        align_rate = 0.5 * ((ax_hits / m_cnt) + (ay_hits / m_cnt))
        kx = len(count_clusters_1d([b.x for b in all_boxes], AXIS_CLUSTER_TOL))
        ky = len(count_clusters_1d([b.y for b in all_boxes], AXIS_CLUSTER_TOL))
        axis_ratio = (kx + ky) / (2.0 * math.sqrt(m_cnt))
        grid_score = ramp(2.60 - axis_ratio, 0.0, 1.25)
        align_score = ramp(align_rate, 0.22, 0.88)
        p4_score = max(0.0, min(100.0, 0.65 * align_score + 0.35 * grid_score))

    # -----------------------------------------------------------------------
    # Advice Synthesis (SPEC §4.3)
    # -----------------------------------------------------------------------
    geom_findings = load_verify_geometry_count(path) if with_geometry else 0
    has_overflow = overflow_area >= 1.0
    advices: list[dict[str, Any]] = []

    # P1: Geometry / Canvas overflow
    if has_overflow or (geom_findings and geom_findings > 0):
        offenders = [b.label for b in all_boxes if b.x < vx or b.y < vy or b.right > vx + vw or b.bottom > vy + vh]
        parts_msg = []
        if has_overflow:
            parts_msg.append(f"キャンバス外へのはみ出し（面積 {overflow_area:.0f}px²）")
        if geom_findings and geom_findings > 0:
            parts_msg.append(f"verify_geometry 違反 {geom_findings}件")
        advices.append(
            {
                "priority": "P1",
                "category": "geometry_or_overflow",
                "target_labels": offenders[:4] if offenders else [all_boxes[0].label],
                "current_metric": f"overflow_px2={overflow_area:.0f}, geometry_findings={geom_findings or 0}",
                "action_hint": "resolve_overlaps_and_fit_viewbox",
                "message": (
                    f"{'および'.join(parts_msg)}が発生しています（対象: {', '.join(offenders[:3]) or '複数要素'}）。"
                    "配置バランスの微調整より先に、箱サイズの縮小または viewBox 内の非重複再配置を行ってください。"
                ),
            }
        )

    # P2-a: Bundled entry floating + top-left void + upward edge
    if floating_entries:
        names = [b.label for b in floating_entries[:3]]
        y_vals = sorted({int(round(b.y)) for b in floating_entries})
        advices.append(
            {
                "priority": "P2",
                "category": "entry_anchor_and_whitespace",
                "target_labels": names,
                "current_metric": f"entry_y={y_vals}, top_left_void={tl_ratio*100:.1f}% ({tl_boxes:.1f} boxes)",
                "action_hint": "move_entry_to_top_left_band",
                "message": (
                    f"入口ノード（{'・'.join(names)}）が中段（y={y_vals[0]}付近）に浮いており、"
                    f"左上に空白（外接領域の{tl_ratio*100:.0f}%、箱{tl_boxes:.1f}個分）が生じています。"
                    f"最上段帯（y={int(round(uy))}付近）の左上へ引き上げると、順方向の流れと余白バランスが同時に改善します。"
                ),
            }
        )

    # P2-b: Scattered store / topological rank inversion
    if scattered_stores or inversion_nodes:
        targets: list[str] = []
        for b in scattered_stores:
            if b.label not in targets:
                targets.append(b.label)
        for down_b, _, _ in sorted(inversion_nodes, key=lambda t: t[2]):
            if down_b.label not in targets and down_b not in floating_entries:
                targets.append(down_b.label)
        if targets:
            advices.append(
                {
                    "priority": "P2",
                    "category": "rank_or_store_coherence",
                    "target_labels": targets[:3],
                    "current_metric": (
                        f"rank_coherence={rank_coherence:.2f}" if rank_coherence is not None else "store_misplaced"
                    ),
                    "action_hint": "move_terminal_or_store_downstream",
                    "message": (
                        f"下流・保存先ノード（{'・'.join(targets[:3])}）が上流ノードより手前（上段・中段）に配置され、"
                        "処理順序と座標が逆転しています。対応する列の下端または右端の終端位置へ寄せてください。"
                    ),
                }
            )
    elif backward_edges and forward_ratio is not None and forward_ratio < 0.88:
        # Exclude backward edges already explained by floating_entries
        fe_ids = {b.id for b in floating_entries}
        rem_back = [(u, v) for u, v in backward_edges if u.id not in fe_ids]
        rem_fwd_ratio = 1.0 - (len(rem_back) / max(1, len(main_edges)))
        if rem_back and rem_fwd_ratio < 0.88:
            pair_strs = [f"{u.label}→{v.label}" for u, v in rem_back[:2]]
            t_labels = list(dict.fromkeys([b.label for pair in rem_back[:2] for b in pair]))
            advices.append(
                {
                    "priority": "P2",
                    "category": "backward_flow",
                    "target_labels": t_labels,
                    "current_metric": f"forward_ratio={forward_ratio:.2f}",
                    "action_hint": "reorder_along_primary_flow",
                    "message": (
                        f"主フローの逆行エッジ（{'、'.join(pair_strs)}）により順方向率が {forward_ratio*100:.0f}% に低下しています。"
                        "上流を左上側、下流を右下側へ揃えて逆行を解消してください。"
                    ),
                }
            )

    # P3: Spatial balance (sparse packing, large empty rectangle, or inflated boxes)
    if eff_packing < 0.25:
        advices.append(
            {
                "priority": "P3",
                "category": "sparse_packing",
                "target_labels": [b.label for b in all_boxes[:3]],
                "current_metric": f"eff_packing={eff_packing:.2f}, union_packing={union_packing:.2f}",
                "action_hint": "tighten_gaps_and_shrink_viewbox",
                "message": (
                    f"実効占有率が {eff_packing:.2f} と低く（適正帯 0.28〜0.62）、図全体が間延びしています。"
                    "箱同士の間隔を標準の 12〜20px（ラベル付きレーンは 32〜48px）へ詰め、viewBox を引き締めてください。"
                ),
            }
        )
    elif ler_boxes >= 3.0 and ler_ratio >= 0.20 and not floating_entries:
        lx, ly, lw, lh = ler_rect
        quad_x = "左" if (lx + lw * 0.5) < (ux + uw * 0.5) else "右"
        quad_y = "上" if (ly + lh * 0.5) < (uy + uh * 0.5) else "下"
        advices.append(
            {
                "priority": "P3",
                "category": "large_empty_region",
                "target_labels": [b.label for b in all_boxes[:2]],
                "current_metric": f"ler_ratio={ler_ratio:.2f}, ler_boxes={ler_boxes:.1f}",
                "action_hint": "rebalance_columns_or_compact_region",
                "message": (
                    f"{quad_x}{quad_y}領域に大きな空白矩形（外接領域の{ler_ratio*100:.0f}%、平均箱{ler_boxes:.1f}個分）があります。"
                    "列ごとの段数バランスを見直すか、周辺要素を寄せて空白を圧縮してください。"
                ),
            }
        )

    if p3_score < 72.0 and oversized_boxes:
        t_names = [b.label for b in oversized_boxes[:3]]
        advices.append(
            {
                "priority": "P3",
                "category": "oversized_boxes",
                "target_labels": t_names,
                "current_metric": f"width_fill_med={w_med:.2f}, height_fill_med={h_med:.2f}",
                "action_hint": "shrink_boxes_to_content",
                "message": (
                    f"文字量に対して箱が過大です（幅充填中央値 {w_med:.2f}、高さ充填中央値 {h_med:.2f}；対象: {'・'.join(t_names)}）。"
                    "文字サイズ（12px下限）は維持したまま、1行40px・2行48pxを目安に箱寸法を詰めてください。"
                ),
            }
        )

    # P4: Micro alignment (suppressed when P1 or P2 exists, per SPEC §4.3)
    has_macro_issue = any(a["priority"] in {"P1", "P2"} for a in advices)
    if not has_macro_issue and p4_score < 75.0:
        targets_p4 = [b.label for b in (misaligned_boxes[:3] or all_boxes[:3])]
        advices.append(
            {
                "priority": "P4",
                "category": "alignment_jitter",
                "target_labels": targets_p4,
                "current_metric": f"alignment_rate={align_rate:.2f}, axes=({kx}x, {ky}y)",
                "action_hint": "snap_to_shared_grid_axes",
                "message": (
                    f"端・中心の揃い率が {align_rate*100:.0f}% に低下し、座標軸が（X:{kx}本, Y:{ky}本）に分散しています"
                    f"（対象: {'・'.join(targets_p4)}）。同列の左端・幅および同行の上端を 4px グリッドで揃えてください。"
                ),
            }
        )

    prio_rank = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}
    advices.sort(key=lambda a: prio_rank.get(a["priority"], 9))
    advices = advices[:3]

    # -----------------------------------------------------------------------
    # Aggregation, Floor Rule, and Banding (SPEC §4.2)
    # -----------------------------------------------------------------------
    pillar_scores = [p1_score, p2_score, p3_score, p4_score]
    weighted_score = (2.0 * p1_score + 2.0 * p2_score + 1.0 * p3_score + 1.0 * p4_score) / 6.0
    overall_score = min(weighted_score, min(pillar_scores) + 25.0)

    geom_failed = bool((geom_findings and geom_findings > 0) or has_overflow)
    # A rank_or_store_coherence advice no longer vetoes
    # Green when rank coherence is at/above 0.94, the point where the Pillar 1
    # ramp for coherence already saturates at full marks
    # (ramp(rank_coherence, 0.25, 0.94)). The advice itself stays visible;
    # only the band veto is lifted, because at full-mark coherence the advice
    # is driven by the store-position heuristic, not by flow inversion.
    has_structural_advice = any(
        a["priority"] in {"P1", "P2"}
        and not (
            a["category"] == "rank_or_store_coherence"
            and rank_coherence is not None
            and rank_coherence >= 0.94
        )
        for a in advices
    )

    if geom_failed or overall_score < 50.0 or min(pillar_scores) < 35.0:
        overall_band = "Red"
    elif overall_score >= 75.0 and min(pillar_scores) >= 60.0 and not has_structural_advice:
        overall_band = "Green"
    else:
        overall_band = "Yellow"

    best_col = max(col_groups, key=len) if col_groups else []
    keep_good = None
    if len(best_col) >= 4 and p4_score >= 80.0:
        keep_good = (
            f"x={int(round(best_col[0].x))} 列（{best_col[0].label} ほか計{len(best_col)}ノード）の"
            f"左右端整列（幅{int(round(best_col[0].w))}px）は良好なため維持してください。"
        )
    elif overall_band == "Green":
        keep_good = "現在の列整列・アンカー配置・箱サイズ密度はいずれも良好な範囲にあります。"

    return {
        "file": path.name,
        "applicable": True,
        "layout_mode": layout_mode,
        "node_count": len(parsed.nodes),
        "annotation_count": len(parsed.annotations),
        "container_count": len(parsed.containers),
        "overall_score": round(overall_score, 1),
        "weighted_score": round(weighted_score, 1),
        "band": overall_band,
        "geometry_findings": geom_findings,
        "canvas_overflow_px2": round(overflow_area, 1),
        "pillars": {
            "flow_coherence": {
                "score": round(p1_score, 1),
                "band": band_for_pillar(p1_score),
                "metrics": {
                    "rank_coherence": round(rank_coherence, 3) if rank_coherence is not None else None,
                    "forward_ratio": round(forward_ratio, 3) if forward_ratio is not None else None,
                    "anchor_fit": round(anchor_fit, 3) if anchor_fit is not None else None,
                },
            },
            "whitespace_packing": {
                "score": round(p2_score, 1),
                "band": band_for_pillar(p2_score),
                "metrics": {
                    "ler_ratio": round(ler_ratio, 3),
                    "ler_boxes": round(ler_boxes, 2),
                    "top_left_void_boxes": round(tl_boxes, 2),
                    "packing_ratio": round(eff_packing, 3),
                    "union_packing_ratio": round(union_packing, 3),
                    "com_shift": [round(com_dx, 3), round(com_dy, 3)],
                },
            },
            "box_fill": {
                "score": round(p3_score, 1),
                "band": band_for_pillar(p3_score),
                "metrics": {
                    "width_fill_median": round(w_med, 3),
                    "height_fill_median": round(h_med, 3),
                    "oversized_count": len(oversized_boxes),
                },
            },
            "alignment": {
                "score": round(p4_score, 1),
                "band": band_for_pillar(p4_score),
                "metrics": {
                    "alignment_rate": round(align_rate, 3),
                    "axes_x": kx,
                    "axes_y": ky,
                },
            },
        },
        "advices": advices,
        "keep_good": keep_good,
    }


def format_text_report(res: dict[str, Any]) -> str:
    if not res.get("applicable", False):
        return f"[{res['file']}] N/A (対象外: {res.get('skip_reason', 'unknown')})"

    lines = [
        f"=== {res['file']} ===",
        f"総合評価: {res['band']} ({res['overall_score']:.1f} / 100)  "
        f"[mode={res['layout_mode']}, nodes={res['node_count']}, notes={res['annotation_count']}]",
    ]
    if res.get("layout_mode_candidates"):
        cand = ", ".join(
            f"{mode}: rank={vals['rank_coherence']}, score={vals['overall_score']}"
            for mode, vals in res["layout_mode_candidates"].items()
        )
        lines.append(
            f"  向き候補 [{cand}] 選択={res['layout_mode']} "
            f"({res.get('layout_mode_selected_by')}, 多数決={res.get('layout_mode_majority_vote')})"
        )
        blocked = res.get("layout_mode_switch_blocked")
        if blocked:
            lines.append(
                f"  向き切替を阻止: {blocked['attempted_mode']} "
                f"(整合={blocked['attempted_rank_coherence']:.3f} < 閾値{blocked['threshold']})"
            )
    if res.get("geometry_findings"):
        lines.append(f"  ※ verify_geometry 違反: {res['geometry_findings']}件")
    if res.get("canvas_overflow_px2", 0) > 0:
        lines.append(f"  ※ viewBox 外はみ出し: {res['canvas_overflow_px2']:.0f}px²")

    p = res["pillars"]
    fm = p["flow_coherence"]["metrics"]
    wm = p["whitespace_packing"]["metrics"]
    bm = p["box_fill"]["metrics"]
    am = p["alignment"]["metrics"]
    lines.extend(
        [
            f"  柱1 流れ・アンカー : {p['flow_coherence']['score']:5.1f} ({p['flow_coherence']['band']}) "
            f"[rank={fm['rank_coherence']}, fwd={fm['forward_ratio']}, anchor={fm['anchor_fit']}]",
            f"  柱2 空白・占有     : {p['whitespace_packing']['score']:5.1f} ({p['whitespace_packing']['band']}) "
            f"[ler={wm['ler_ratio']} ({wm['ler_boxes']}箱), tl_void={wm['top_left_void_boxes']}箱, pack={wm['packing_ratio']}]",
            f"  柱3 箱内充填率     : {p['box_fill']['score']:5.1f} ({p['box_fill']['band']}) "
            f"[w_med={bm['width_fill_median']}, h_med={bm['height_fill_median']}, oversized={bm['oversized_count']}]",
            f"  柱4 整列・軸経済性 : {p['alignment']['score']:5.1f} ({p['alignment']['band']}) "
            f"[align={am['alignment_rate']}, axes=({am['axes_x']}x, {am['axes_y']}y)]",
        ]
    )
    if res["advices"]:
        lines.append("  助言:")
        for adv in res["advices"]:
            lines.append(f"    - [{adv['priority']}] {adv['message']}")
    if res.get("keep_good"):
        lines.append(f"  維持: {res['keep_good']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Score diagram layout quality and emit actionable relative advice.")
    ap.add_argument("paths", nargs="+", type=Path, help="HTML or SVG diagram file(s)")
    ap.add_argument("--layout", choices=("auto", "lr", "tb", "hybrid"), default="auto", help="Primary flow layout mode")
    ap.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    ap.add_argument("--with-geometry", action="store_true", help="Also run verify_geometry.py and apply floor gate")
    ap.add_argument("--strict-red", action="store_true", help="Exit with code 1 if any applicable file scores Red")
    ap.add_argument("--force", action="store_true", help="Score even if detected as a non-target chart type")
    args = ap.parse_args(argv)

    results: list[dict[str, Any]] = []
    for p in args.paths:
        if not p.exists():
            print(f"Error: file not found: {p}", file=sys.stderr)
            return 2
        try:
            results.append(
                evaluate_diagram(p, layout_arg=args.layout, with_geometry=args.with_geometry, force=args.force)
            )
        except Exception as exc:
            print(f"Error parsing {p}: {exc}", file=sys.stderr)
            return 2

    if args.format == "json":
        payload = results[0] if len(results) == 1 else results
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("\n\n".join(format_text_report(r) for r in results))

    if args.strict_red and any(r.get("applicable") and r.get("band") == "Red" for r in results):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
