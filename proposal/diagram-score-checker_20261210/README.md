# 図の得点チェッカ（diagram score checker）

diagram-design の品質チェックに、既存の verify_geometry（減点方式：壊れの検出）とは別に、「加点方式」の得点チェッカを足す構想の材料置き場。得点＋改善の助言を返すチェッカで、v1 実装（score_layout.py）および11枚較正テスト（	est_score_layout.py）を含む。

## 中身

- `要件資料.md` — 要件の正本。指標（揃い率／アンカー適合／余白バランスと箱内充填率／ランク相関・順方向率ほか）、配点の形（適正帯・最低値フロア等の Goodhart 対策）、助言の形式、較正手順、実装スコープの提案（4本柱＋3帯域）
- `density-2026-12-09/` — 較正の土台になった密度比べの4枚（A 現行型／B 中間／C 初版／C改）と生成スクリプト `gen.py`、Gemini 先生への相談文と回答の原文
- `score-checker-calibration/` — 較正セット。良い例（C改）へ1種類ずつ劣化を加えた合成バリアント7枚（d1〜d7）、生成スクリプト `make_degraded.py`、各劣化と指標の対応表（README）

## 経緯

2026-12-09、diagram-design の密度比べで「配置が意味を裏切る図が verify_geometry を素通りする」ことが分かり、純也さんの発案で構想化。Gemini 先生へ相談し、回答を取り込んで要件を確定した。経緯の詳細は試行ログ（trials/diagram-tools/2026-12-09-diagram-score-checker-requirements.md、ローカル）。

## 状態

- 要件: 確定
- 較正材料: 揃っている（順序の出発点: C改 > C初版、C改 > d1/d2/d7、d3 > d4）
- 実装: v1 完了（較正テスト全6スイート PASS）
