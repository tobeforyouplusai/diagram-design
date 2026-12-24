# SKILL.md 大幅見直し（入口化）変更点メモ（2026-12-23）

ブランチ `anko/skill-router-slim`。土台はフォーク main `771a326`
（本家 2.6.283 取り込み後）。最小修正だけの案は別ブランチ
`anko/skill-cap-minimal` に分けてある。こちらは採用判断前の試作で、
main へのマージは純也さんの判断待ち。

## 背景と狙い

- 本家は ADR 0004 で「SKILL.md は入口、詳細は参照ファイルへ」と決めつつ、
  上限に当たるたびに後追いで逃がす管理をしている。本文は 2026-09-27 の
  分割で 28,869 バイトまで落ちた後、機能追加で 38,446 バイトまで戻り、
  2026-12-22 の Antigravity 上限（本文 24,000 バイト）対応で
  23,678 バイトまで削られた。余白は 322 バイトしかない。
- フォーク側の日本語段落が乗ると 24,390 バイトで上限超過になる。
- 純也さんの見立ては「SKILL がそこまで太るのは避けるべき」で、
  上限の帳尻合わせではなく入口として見直す、というのがこのブランチの狙い。
  純也さんはこの SKILL を Antigravity を含め至る所で使っているため、
  上限は実害のある制約である。

## 結果

本文（frontmatter 除外）24,390 → 13,531 バイト（-10,859、約44.5%減）。
上限までの余白は 10,469 バイト。描画時に毎回読む `references/drawing-checklist.md` も
§10 移設後の重複整理・圧縮により 10,027 → 9,129 バイト（-898）に引き締めた。
本家のゲート側（`scripts/`）には一切触れていない。

| 節 | 変更前 (main) | 変更後 | 差 |
|---|---:|---:|---:|
| (preamble) | 867 | 540 | -327 |
| 0. First-time setup | 2,092 | 1,194 | -898 |
| 1. Philosophy | 629 | 211 | -418 |
| 2. When to Use | 571 | 235 | -336 |
| 3. Selection | 3,133 | 2,600 | -533 |
| 4. Universal Anti-patterns | 162 | 185 | +23 |
| 5. Design System | 3,139 | 1,512 | -1,627 |
| 6. Core SVG Primitives | 1,468 | 1,141 | -327 |
| 7. Layout & Spacing | 912 | 646 | -266 |
| 8. Summary Card Pattern | 111 | 111 | 0 |
| 9. Pre-Output Checklist | 135 | 135 | 0 |
| 10. Templates & Variants | 5,362 | 1,960 | -3,402 |
| 11. Importing | 3,351 | 1,892 | -1,459 |
| 12. Output | 2,235 | 946 | -1,289 |
| 13. Reporting | 223 | 223 | 0 |

## 変更点（節ごと）

### 移したもの（削除ではない）

- §10 のバリアント表・sketchy・terminal・対話型文書（interactive topology）の
  全文を、`references/drawing-checklist.md` の新節「## 10. Templates & Variants」へ
  移した（`references/` 配下に合わせて相対リンク 5 箇所を修正済み）。
  SKILL.md §10 には「非既定バリアント・対話型文書を使う前に `#10-templates--variants`
  を読む」という明示的なロード指示とテンプレートファイル一覧を残し、
  §4 と §10 手順 4 からも `drawing-checklist.md §10` へ誘導する形にした。
  - 新規参照ファイルにしなかった理由：Claude スキル ZIP のファイル数上限
    （余白込み 185 件）に既に当たっており、1ファイル増やすと 186 件になる。
    drawing-checklist.md は元々 §4・§6〜§9 を写した参照なので、
    §10 を足す形が節番号とも合う。
  - 対話型文書は依頼されたときだけ使う機能で、常駐させる理由が薄い。
    これが単体で最大の削減（約1,500バイト）。

### 参照側に既にあるため落としたもの

- §11 手順1の形式別事情（Mermaid quadrant / sankey / classDiagram /
  gitGraph の詳細規則）：詳細は `references/import-mermaid.md` 側にあるため、
  SKILL.md 側は抽出コマンドと、`verify-mermaid-import.py` が検査する最小限の
  入口句（`gitGraph` → `references/type-git-graph.md`、`quadrantChart` /
  `classDiagram` / `sankey-beta` と `do not rebalance`）の1文に縮めた。
- §5 のセマンティックロール表：値の正本が元々 `style-guide.md` にあるため表を削除し、
  Focal rule の1行（`accent` / `ink` / `muted` / `soft` / `link`）へ統合した。
- §12 のアクセシビリティ契約の列挙：長文版が `primitives-core.md` にあるため、
  要点を1段落に圧縮した（`role`、`aria-labelledby`、`<slug>-title`/`<slug>-desc` の
  ID規則、`title` 先頭配置と長さ、`desc` の役割、`aria-hidden` はすべて保持）。
  あわせて `primitives-core.md` 側の古い節参照文も整合させた。

### 圧縮したもの（意味は保持）

- §0 スタイルゲート：質問文の引用と分岐の説明を縮めた。選択肢記号 `(a)`〜`(f)` は
  無人実行の `Take (e)` と整合するよう残し、保存済みプロファイル（ヘッダあり）と
  未保存カスタム（ヘッダなし、`Font source` 差分含む）の区別を維持した。
  無人実行の分岐は、ゲートが検査する文面（"Never ship it silently." 等）を
  そのまま残した。
- §1 哲学・§2 使い分け：箇条書きを段落に畳んだ。密度 4/10、
  「9ノード超は2図」、および属性比較（表）と構成変化（Architecture delta）の
  対比は残した。
- §3 選択：セマンティックパターンの対応表はそのまま残した
  （入口でパターンを選ばせる材料であり、参照へ移すと選ばれなくなる恐れがある）。
  周辺の説明と「描く前の確認」を圧縮した。
- §5 デザインシステム：プレースホルダの列挙、書体の説明を圧縮。
  日本語段落は「§3 の画面標準の密度と複雑さ予算が画面上では §7 の予算を置き換える
  （紙・A4 は §7 へ戻る）」ことと、`scripts/score_layout.py` を含む4段階ゲートを
  明示する短縮形とした（厳格バンドラのサポートファイル検出にも対応）。
- §6 接続の絶対規則6つ：番号と数値は全て残し、文を短くした。
  本家 ADR 0004 でも常駐と決まっている部分。
- §7 複雑さ予算の表：そのまま残した。周辺文だけ圧縮（文字サイズは 4px グリッド
  対象外である旨を維持）。
- §10 作成手順：手順4で対話型文書は `drawing-checklist.md §10` 参照＋コントローラ
  verbatim 保持を明示。手順5・6（検査と描画確認）の説明を圧縮しつつ、コマンド、
  「PNG を開いて確認」「成果物と同ディレクトリに置かない」、欠陥の列挙、
  「欠陥を1つ名指しする」「言い訳したくなる点は欠陥」の作法、Playwright が無い
  場合の報告文は残した。
- §11 取り込み：4つのダイヤルの表はそのまま残した
  （サイズ一覧はゲートの検査対象でもある）。
- §12 出力・書き出し：書き出しは手動のみ、という規則と
  スクリプト名は残し、説明を圧縮した。

### 触れていないもの

- frontmatter（説明文の図種名などの入口語彙）。本家 ADR 0004 の
  「入口語彙は本文より優先」を維持した。
- §4・§8・§9・§13（元々、参照への導線だけの節）。
- `scripts/` のゲート類、参照ファイルの既存内容
  （drawing-checklist.md への §10 追記を除く）、テンプレート、
  日本語ガイド、score_layout.py。

## ゲート確認（2026-12-23、クロスレビュー修正後の作業ツリーで実行）

- `verify-semantic-motion.py --markdown-only`：通過（本文 16,646 バイト）
- `verify-docs-sync.py`：通過
- `test-verify-docs-sync.py`：通過
- `test-verify-semantic-motion.py`：通過
- `test-install-scan.py`：通過
- `verify-drawio-import.py` / `verify-mermaid-import.py` / `verify-excalidraw-import.py` / `verify-plantuml-import.py`：通過
  （初回試作では `verify-mermaid-import.py` が `sankey-beta`・`do not rebalance`・
  `quadrantChart`・`classDiagram`・`gitGraph` 句の欠落で落ちていたため §11 に最小限復元）
- `verify-plugin-package.py --require-no-bump origin/main`：通過
- `build-claude-skill-zip.py --check`：git index を検査するため、初回コミット時点では
  (1) `drawing-checklist.md` §10 に移した際の相対リンク崩れ5件（`references/...`・
  `assets/...` のままコピーされていた）と (2) フォーク main 由来のファイル数超過
  （186 ファイル／余白込み上限 185 件、`score_layout.py` 追加分）の計6件で失敗していた。
  (1) のリンク5件は作業ツリーで修正済み（ステージ後はファイル数超過のみが残る）。
- 本家の全ゲート（`.maintainer-policy.json` の local_commands）のうち描画・図種個別
  検証は未実行。上記は SKILL.md / drawing-checklist.md 変更に関係する範囲。

## リスクと未検証

- 参照へ移した規則は、エージェントが読みに行かなければ効かない。
  特に対話型文書とバリアント選択は、導線1行で読みに行くかが未検証。
- 圧縮で落とした言い回しが、モデルの振る舞いを変える可能性がある。
  同じ題材で変更前後を描かせて比べる実走はまだやっていない。
  Antigravity と opencode の両方で見るのがよい。
- 本家ファイル（SKILL.md、drawing-checklist.md）を大きく触るため、
  次回の本家マージでは衝突面が増える。特に §10 と §11 は本家の
  機能追加が集まる場所なので、衝突はほぼ確実に起きる。
  その際はこのメモの節ごとの対応表が、どちらへ寄せるかの材料になる。
- 本家が将来この入口化に近い分割をした場合、こちらの差分は
  吸収されて消える可能性がある。それは望ましい形である。

## 判断材料

- 最小修正ブランチ（`anko/skill-cap-minimal`）は本家追随が楽だが、
  余白 42 バイトで、本家の次回追加で再び上限に当たる。
- こちらは余白 7,354 バイトで当面は上限を気にしなくてよいが、
  本家マージのたびに §10・§11 周辺の手当てが要る。
- 採用するなら、まず実走で振る舞いの差を見てからがよい。
  採用しない場合も、このメモと節ごとの対応表は、
  次に上限へ当たったときの削減候補一覧として使える。

## 追記（2026-12-24）

- 実走比較（agy、3題材×変更前main/Slim版）で壊れた振る舞いは観測されなかった。日本語報告書図の密度が弱かったため、日本語段落に画面標準の目安（16ノード・18矢印）を明記した。
- Gemini先生の追加削減案の第1段13項目（ゲート無改変の純重複削除）を適用し、本文は一時 13,011 バイトまで縮小した。
- 続く精査（Antigravity レビュー）で次の破綻防止・削りすぎ補正・追加圧縮を反映し、最終本文 **13,531 バイト**（余白 10,469 バイト）、`drawing-checklist.md` **9,129 バイト**とした：
  - **不整合修正**: 前書きの同梱スクリプト説明に §5（`score_layout.py`）と `scripts/mcp_server.py`（厳格バンドラ向け）を補完。`primitives-core.md` の古い §12 参照文を更新。
  - **削りすぎ補正**: §0 に同梱プリセット名（`blueprint` / `mono-print` / `graphite`）を復元。§3 にファイル名が型名と一致しない参照（`type-layers.md` / `type-state.md` / `type-dependency.md`）を明記し、`visual-type-guide.md` を開かない意味パターン経路での探索ミスを防止。§5 に `link` ロールと SVG 書体割当（`Instrument Serif` / `Geist` 600 / `Geist Mono`）を復元。§6 に描画順（矢印→箱）と任意プリミティブの導線・バッジ例外を補完。§10 手順2に描画前ロード対象（`style-guide.md` / `primitives-core.md` / `drawing-checklist.md` / 日本語ガイド）を明記。§12 に `<slug>-title` / `<slug>-desc`（素の `title`/`desc` 禁止）と `<defs>` 前配置を復元。
  - **追加圧縮**: §10 手順6（Render and look）の文面引き締め、区切り線 `---` 整理、および毎回ロードされる `drawing-checklist.md` 内の重複 §7 削除と §10 対話型文書段落の圧縮（仕様欠落ゼロで -898 バイト）。
- ゲートは semantic-motion / docs-sync / 取り込み4種 / doctor / sequence-oauth / install-scan すべて通過。
