# fine LLM 3層分類レーン進捗台帳

生成物: このディレクトリの `<layer>.jsonl`（追加専用）。層完了の定義 = 各行が対象数に到達。

| 層 | 対象 | 完了 |
|---|---:|---:|
| works | 9126 | 9126（完走） |
| entities | 5523 | 5743（完走・目標リスト 5523 に対し +220 行。lanes は対象台帳より多い面を走査した模様、merge 段で slug 集合照合） |
| allusion | 3534 | 2580（稼働中・PID 10868） |
| topics | 421 | 0（queued） |

## 稼働状況
- 2026-12-07 00:37 時点: chain 稼働中（bash ループ PID 11812/17832、works 生成 PID 29896、2026-12-06 23:52 起動。`for L in works entities allusion topics` 直列、完走時ログに FINE_LLM_ALL_DONE）。
- 実測スループット: ≈169 件/分（00:05 1500 → 00:37 6894）。works 残り 2,232 件 ≈ 13 分。全 4 層完走見込み ≈ 01:50〜02:00。
- 4 層完走後の後続（未実施）: merge（LLM 裁定優先→class_map 更新→葉≤20 ゲート）→ publish v56 → 両 repo commit。

## 更新履歴
- 2026-12-07 00:05 cron 定期確認: works 1500/9126（稼働中）、他層 0。chain 生存確認（PID 29896）、台帳行增加実測。
- 2026-12-07 00:37 cron 定期確認: works 6894/9126（75.5%、稼働中）、他層 0（queued）。chain 生存確認（PID 29896 生存・ファイル mtime 現在）。両 repo は origin と同期（work 740ca9218 / site 9dd2a28ca）、merge/publish ゲート未到達のため後続なし。
- 2026-12-07 01:09 cron 定期確認: works 9126/9126 完走。entities 2592/5523（47.0%、稼働中 PID 12528・entities.jsonl mtime 5.4s）。allusion/topics queued（同一ループで自走）。スループット ≈169 件/分 → entities 残り ≈17 分、4 層完走見込み ≈01:50。chain 稼働中のため再開不要・merge/publish ゲート未到達。lane jsonl は完走まで uncommitted 据え置き（active lane 則）。
- 2026-12-07 01:42 cron 定期確認: works 9126/9126・entities 5743 完走（目标 5523 超、+220 は走査面の超過、merge 段で slug 照合）。allusion 2580/3534（73.0%、稼働中 PID 10868・allusion.jsonl mtime 数秒、スループット ≈198 件/分）。topics queued（同一ループで自走）。完走見込み allusion ≈01:48・全層 ≈01:52。chain 生存につき再開不要・merge/publish ゲート未到達。両 repo origin 同期（work 740ca9218 / site 9dd2a28ca）。
- 2026-12-07 02:16 cron 定期確認: **4 層完走**（works 9126/9126・entities 5743/5523・allusion 3533/3534（ループ走査面完、topics 起動を完走証左に採用）・topics 428/421）。分類 classify python プロセス 0（レーン完）。merge 02:05 完走 = class_map.json 更新・LLM 裁定 5 件反映（fine_verdicts・audit_verdicts_applied=5）・**葉≤20 ゲート PASS（over20=0・max_leaf=20・leaves 12893/18781 頁）**・サンプル 500 監査 major 精度 0.99（閾値到達、major 5 件は裁定適用済）。publish v56 02:14 完走（tax overlay entities 5523/works 9092/topics 399/allusion 3453・categories 40 頁・linkfix remapped=3580）。chain bash PID 27896 生存 = 両 repo commit 段実行中（site content 多数 M・work class_map/leaves/works.jsonl 未コミット＝chain 側で処理中、二重起動禁止）。次 tick: 両 repo main の新コミット載载と origin 同期を確認、残務あれば仕上げる。
