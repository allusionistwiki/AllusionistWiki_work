# PLAN: 世界軸 自律ゲートループ（目標 99% / 稼働期限 2026-12-11）

開始: 2026-12-06 / 期限: 2026-12-11（5日） / 確認不要・自律稼働（ユーザー指示 2026-12-06）

## 目標
公開済み entities の `world:` 付与正確率 major ≥99%（500件分层全件実読ゲート）。

## ループ（1 ラウンド）
1. **ゲート台生成**（execute_code）: seed は前ラウンド +2（次: 20270131）。
   枠クォータ キュトス200 / 言語魔術60 / 現代60 / メタ140 / 横断40。
   台: `cache/scratch/audit_world_v<X>.md`（X = 次バージョン、次: v3.9、対象 publish v53）。
2. **全件実読判定**（read_file 3 分割: offset 1/171/341）。判定基準:
   - 枠の割り当て世界と語の実際の所在世界が一致すれば正当。
   - 実在語: 星座・神話→横断・普遍、実在人名・食品・動植物・科学・社会語→現代系、
     TCG 表要素・スキル・カード名・純ASCII→メタ・コミュニティ（R13 基準）。
   - 作中固有語（登場人物・国家・場所・武具・神格）→内容側（キュトス/言語魔術）。
   - 既存 `audit_verdicts.json` 登録語は登録世界を正とする（台との差は登録側を修正）。
3. **登録**: major 新語 + 全件裁定の正当語を `work/yuragi/audit_verdicts.json` へ。
4. **R13 成長**: 再出現パターンは `scripts/derive_yuragi_world.py` の R13_TABLE へ（成長時のみ derive 再実行）。
5. **publish + commit**: `python scripts/publish_yuragi_site.py > pub_v<N>.log`（N+1）→
   YuragiWiki commit（`L1: v<X> (world: ...)`）→ work repo commit → 両方 push。
6. **台帳更新**: `work/yuragi/gate_ledger.json` に round 追加（id, seed, major%, per-frame, verdicts, pub_log, sheet, ts）。
7. 次ラウンドへ（1 へ）。

## 停止条件
- major ≥ 99% 達成 → ループ停止、最終サマリをユーザーへ（数値表 + 収束経緯 + 台帳差分）。
- 期限超過 → 停止、進捗報告。
- 判定基準変更・大規模構造変更が必要な場合はブロック理由を台帳に記録して停止。

## 自己駆動
- 完了通知（YURIW/WORKW）で主ループ継続。通知消失時は cron `awiki-gate-autonomous-5d`
  （monitor: `gate_watch.py`、30 分、STALLED 60 分検出）がウェイクして継続。
- 二重起動防止: 台帳の `current`（生成済み sheet / 稼働中 chain）を読み、既存なら生成しない。
- LLM レーンは Strata 単一スロット直列。LLM 追加審判はゲートで新パターンが支配的な場合のみ。

## 現在状態（2026-12-06）
- 最新測定: v3.8 ゲート 98.2%（major 491/500）。最高: v3.1 98.4%。
- 稼働チェーン: v53 publish + v3.9 commit（proc_ca0e47d1c521）。
- 裁定: 2,073 語。詳細収束経緯: skills/allusionistwiki-pipeline-ops references/world-axis-gate-2026-12.md。
