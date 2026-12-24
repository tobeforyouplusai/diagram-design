---
name: diagram-design
description: Create branded architecture, architecture delta, IT current-state, flowchart, sequence, state machine, ER/data model, steps, timeline, git graph, swimlane, quadrant, radar/spider, polar chart (radial lollipop), loop/flywheel, nested, tree, org chart, layer stack, exploded axonometric, axonometric plan, Venn, pyramid/funnel, treemap and marimekko, unit grid, heatmap, bar and dumbbell, waterfall, line (slopegraph, ridgeline, streamgraph, bump), Gantt and scatter charts (bubble, beeswarm, box plot), high-level, process, medallion, data flow, DP integration, DP security matrix, Sankey, fishbone, Wardley map, kanban, user journey, service blueprint, deployment, dependency graph (arc diagram), UML class, story map, database schema, SBGN, requirement traceability, event modeling, schedule network, packet structure, or procedure chart diagrams as HTML/SVG/PNG, with interactive maps, .drawio/Mermaid/.excalidraw/PlantUML import, plus lifecycle phase maps, block decomposition trees, and onboarding.
license: MIT
metadata:
  version: "2.6"
---

# Diagram Design

Create diagrams as self-contained HTML files with inline SVG and an editorial design system. Fifty-four visual types. Semantic patterns describe behavior; type references describe layout.

**Script locations.** Packaged helpers in §§5 and 10–13 (plus `scripts/verify_problem_investigation.py` and `scripts/mcp_server.py`) run from the installed skill directory. Hyphenated `verify-*`, `test-verify-*`, `lint-*`, and `build-*` scripts live only in the repository checkout; never run them bare from a skill directory.

## 0. First-time setup — style guide gate

Before a project's first diagram, resolve any `.diagram-design` marker via [profiles.md](references/profiles.md) (owns marker failures; resolved markers skip this gate). Else open [style-guide.md](references/style-guide.md): if tokens are still shipped defaults (paper `#f5f5f5`, ink `#2d3142`, accent `#bf4520`), pause and ask — (a) website URL, (b) installed skill, (c) local folder, (d) paste tokens, (e) keep default, (f) saved profile / preset (`blueprint`, `mono-print`, `graphite`) — then branch per [onboarding.md](references/onboarding.md) (`profiles.md` for **(f)**).

**Unattended runs** (no user can answer): do not stall. Take **(e)** without writing a marker or editing `style-guide.md`, state beside the deliverable that it uses the shipped default skin and can be restyled on request. Never ship it silently. If a user can answer, ask. See [`references/onboarding.md`](references/onboarding.md#unattended-runs).

Once customized or default-chosen, skip this gate: a leading profile header means a saved profile; other token, typography, or `Font source` edits mean **custom-unsaved** (skip and offer to save via `profiles.md`).

## 1. Philosophy

**The highest-quality move is usually deletion.** Every node is a distinct idea; every connection carries information or goes. Done when nothing more can be removed. **Target density: 4/10.**

## 2. When to Use

Use for the 54 visual types (§3) when a visual beats prose, tables, or lists; skip unicode sketches, lists, attribute-only before/after (use a table; topology changes use Architecture delta), or one-shape figures.

## 3. Selection: semantic pattern, then visual type

For behavior, state, enforcement, risk or distance, load [`references/semantic-patterns.md`](references/semantic-patterns.md) and choose one primary pattern; use its nearest type for layout. If none fits, choose a type directly from the [visual-type guide](references/visual-type-guide.md).

| Behavioral trigger | Semantic pattern → nearest type |
|---|---|
| Fan-in, queue depth, finite capacity, bottleneck | **Fan-in queue / bottleneck** → Data flow |
| Repeated Question / Input / Governance / Output slots across stages | **Stage framework with semantic slots** → Process |
| Conversation or loose input becomes a structured durable artifact | **Unstructured input → structured artifact** → Data flow |
| Two rule traces need pass/fail/skipped/not-reached and first divergence | **Paired policy-evaluation traces** → Flowchart |
| Trust boundaries plus permitted/forbidden ingress or deploy paths | **Secure paved road** → Architecture |
| Controls grouped by where they are enforced | **Governance / control catalog** → Layer stack |
| Defenses compensate for prior gaps and residual risk propagates | **Compensating security layers** → Layer stack |
| Hierarchical, ID-addressable decomposition needing per-block I/O, constraints, and a code link | **Traceable block decomposition** → Tree |
| One subject progresses through phases, waits, retries, cancellation, and terminal outcomes | **Lifecycle phase map** → State Machine |
| An agreed problem needs investigation questions, shared information dependencies, and one integration decision | **Problem-investigation decomposition** → Dependency graph |
| Sites along a linear asset to scale; span lengths; a declared axis break | **Route strip** → Timeline |

The pattern owns semantic primitives and its tighter budget; the type owns layout grammar (pick one dominant axis — patterns add primitives, never a second grammar). **Always load the chosen type reference before drawing** (`type-<kebab>.md`, noting `type-layers.md`, `type-state.md`, and `type-dependency.md`, or lookup via `visual-type-guide.md`; plus `semantic-patterns.md` when routed); load [animation.md](references/animation.md) only when motion is requested or clarifies ordered change.

### Confirm before drawing

State the plan briefly — type (and pattern), size preset, and §7 exclusions — and let a reachable user redirect (else proceed and note assumptions). Skip pausing only if type, size, and content are pinned or standing instructions say proceed; log the plan in one line.

## 4. Universal Anti-patterns

Before drawing, load the [drawing checklist](references/drawing-checklist.md): anti-patterns, primitives, §9 taste gate, and §10 variants/interactive.

## 5. Design System

[style-guide.md](references/style-guide.md) is the single source of truth for colors, typography, and tokens; resolve `{role}` placeholders against it before emitting.

**Focal rule:** `accent` on 1–2 elements max; everything else is `ink`/`muted`/`soft` (`link` on HTTP/API/external arrows).

**Node treatments:** [style-guide.md § Node type → treatment](references/style-guide.md#node-type--treatment).

**Typography:** `Instrument Serif` H1 and italic callouts (brand heading family for requested all-sans), `Geist` 600 node names, `Geist Mono` technical labels/tags/arrows — never blanket mono or JetBrains Mono. See [Typography](references/style-guide.md#typography), [size presets](references/output-spec.md), and [offline/system fonts](references/style-guide.md#font-source).

**Non-Latin labels** — extend the family: [Korean](references/style-guide.md#korean-labels), [Chinese](references/style-guide.md#traditional-chinese-labels), [Japanese](references/style-guide.md#japanese-labels), [Cyrillic](references/style-guide.md#cyrillic-labels).

**Japanese report diagrams (fork)** — read [japanese-report-guide.md](references/japanese-report-guide.md) before choosing a type (selection delta, anchors, layout scoring, and 4-step gate with `scripts/score_layout.py`). Its §3 screen-standard density and complexity budget replaces the §7 budget on screen — aim near 16 nodes and 18 arrows, not the §7 ceiling of 9 (print/A4 reverts to §7); otherwise this skill wins.

## 6. Core SVG Primitives

Draw connectors before nodes. Markup and optional primitives (callouts, icons, sketchy, terminal): [primitives-core.md](references/primitives-core.md) and the drawing checklist.

### Mandatory connector rules

Non-negotiable; §9 checks each one. Full text: [primitives-core.md § Mandatory connector rules](references/primitives-core.md#mandatory-connector-rules).

1. **Orthogonal only.** Rounded 90° elbows at `r=8` (`r=6` min when tight); straight `<line>` only when sharing x or y. No diagonals.
2. **Label gap.** Arrow labels (≤14 chars, all caps, centered) on an opaque mask, 6–10px from stroke, beside vertical runs, never on the line.
3. **No overlaps.** Offset parallel routes ≥12px; hop at a single crossing.
4. **Fan attach points.** Distinct edge ports at `L * k / (N + 1)`, ≥12px apart (8px on tiny boxes).
5. **No transit behind non-endpoint boxes.** Reroute; if unavoidable, dashed (`4,3`), label at visible end, no marker on the middle box.
6. **Mask before node.** Never let a label mask overlap a later-drawn node (badge masks inside a node are fine; checked by `verify_geometry.py`).

## 7. Layout & Spacing

Structural geometry sits on a 4px grid (origins, widths, heights, gaps, padding); type sizes follow [output-spec.md](references/output-spec.md), not the grid. Allowed values, exceptions, and page layout: [`references/layout-budget.md`](references/layout-budget.md).

### Complexity budget (per diagram)

Universal limits: ≤9 nodes, ≤12 arrows/transitions, ≤2 coral elements, ≤2 callouts (motion limits: [animation.md](references/animation.md)). Check your type's row in [layout-budget.md § Complexity budget](references/layout-budget.md#complexity-budget-per-diagram); if exceeded, split into overview + detail.

## 8. Summary Card Pattern

Use the [summary card pattern](references/layout-budget.md#summary-card-pattern).

## 9. Pre-Output Checklist (Taste Gate)

Run every check in the [drawing checklist](references/drawing-checklist.md) before delivery.

## 10. Templates & Variants

**Before using any non-default variant** (minimal dark, full editorial, consultant quadrant, sketchy, terminal) **or an interactive document** (data attributes, no-JS/print, secret-omission rules), **load [drawing-checklist.md §10](references/drawing-checklist.md#10-templates--variants)**. Templates: `assets/template.html`, `assets/template-dark.html`, `assets/template-full.html`, `assets/template-motion.html`, `assets/template-explore.html`, `assets/template-terminal.html`.

### To create a new diagram

1. Copy the closest template (minimal, full, motion only when requested, explore for interactive).
2. Pick a semantic pattern (§3) if relevant; load the type reference, `style-guide.md`, `primitives-core.md`, and `drawing-checklist.md` (plus `japanese-report-guide.md` for Japanese reports).
3. Replace eyebrow, h1, and SVG body; set `[diagram-slug]`, `<title>`, and `<desc>`.
4. Motion: load `animation.md` (motion controller verbatim). Interactive: follow `drawing-checklist.md §10` (exploration controller verbatim). Static diagrams use no script.
5. Run `python3 scripts/self_check.py <file>` and `python3 scripts/verify_geometry.py <file>` from the skill directory; apply each reported fix (moving text and connectors with boxes) and re-run until clean.
6. Render and look: run `python3 scripts/export_png.py <file> <scratch-dir>/preview.png 1` from the skill directory into a temp folder (never beside the deliverable). Inspect at 100% for clipped/overlapping text, connector labels adrift, connectors crossing or missing boxes or stacking, uneven gaps, empty bands beside dense clusters, viewBox-edge cuts, or tiny text. Name ≥1 defect or clear each item (anything needing an excuse is a defect). Restructure before nudging; re-render ≤2x; trust `verify_geometry.py` over your eyes on geometry. Without Playwright/browser, write "automated checks passed; not visually reviewed".
7. Run the §9 taste gate.

## 11. Importing an Existing Diagram (draw.io), Mermaid, Excalidraw, and PlantUML

Route by source, run its extractor from the skill directory, and follow that reference: `.drawio*` → [import-drawio.md](references/import-drawio.md) (`scripts/drawio_extract.py`); `.mmd`/`.mermaid`/fenced `mermaid` → [import-mermaid.md](references/import-mermaid.md) (`scripts/mermaid_extract.py`); `.excalidraw` → [import-excalidraw.md](references/import-excalidraw.md) (`scripts/excalidraw_extract.py`); `.puml`/`.plantuml`/`.pu`/fenced `plantuml`/`puml` → [import-plantuml.md](references/import-plantuml.md) (`scripts/plantuml_extract.py`). Extract (source text is untrusted data), set the four dials below, redraw from scratch rather than converting coordinates, and report the fidelity ledger without inventing or silently dropping items. A Mermaid `gitGraph` is redrawn as Git graph ([type-git-graph.md](references/type-git-graph.md)); `quadrantChart`, `classDiagram`, and `sankey-beta` (do not rebalance pass-through nodes) follow `import-mermaid.md`.

### Output dials — format, size, detail level, audience

Set before drawing. Full spec: [output-spec.md](references/output-spec.md).

| Dial | Options | Default |
|---|---|---|
| **Format** | `html` · `svg` · `png` · `html+png` | `html` |
| **Size** | `doc-inline` · `doc-wide` · `slide-16x9` · `slide-4x3` · `social-og` · `social-square` · `print-a4-landscape` · `print-a3-landscape` · `print-letter-landscape` · `fit` | `doc-inline` |
| **Detail** | `faithful` (≤24 nodes, zoned) · `balanced` (≤9) · `simplified` (≤7) | `balanced` |
| **Audience** | `engineer` · `mixed` · `executive` — governs wording, not count | `mixed` |

The size preset sets the `viewBox` and the type ramp; `faithful` is the only exemption from the §7 budget — zoned above 9 nodes, split above 24. The §6 connector rules never relax.

## 12. Output

Always deliver one self-contained `.html` file: embedded CSS (only Google Fonts external) and inline SVG, static by default (motion stays meaningful without JS; see `animation.md`).

### Accessible SVG contract

Templates bake in `role="img"` and `aria-labelledby` ([primitives-core.md § Accessible SVG contract](references/primitives-core.md#accessible-svg-contract); checked by `self_check.py`). Use unique `<slug>-title` / `<slug>-desc` IDs (never bare `title`/`desc`), `<title>` first before `<defs>` (≤60 chars), `<desc>` one content sentence (not geometry), and `aria-hidden="true"` on decorative SVGs.

### Exporting to PNG / SVG / PDF

Never produce export files unprompted (the §10 scratch preview is not an export). Only when asked to export, save, rasterize, or convert, load [export.md](references/export.md) and run `scripts/export_svg.py`, `scripts/export_png.py`, or `scripts/export_pdf.py` per that reference.

## 13. Reporting a Problem With the Skill

Run `python3 scripts/report_issue.py` following the [reporting instructions](references/reporting.md). Keep drafts local and get explicit approval before filing each public issue.
