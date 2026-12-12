# 常時監査 再提出 2026-12-12 14:05（cron 常時監査 → background+notify チェーン側）

## 1. judge_fail 率 27%（要対応）
- lane1: 43 件消化 → ok 27 / judge_fail 14 / major 2（judge_fail 33%）
- lane3: 100 件完 → ok 76 / judge_fail 24（24%）
- 合計 143 件中 38 件 judge_fail。v27 台帳 314 件のうち未消化は lane1 残り 57 + lane2 107 = 164 件。
- 原因特定不能: `scripts/audit_v27_lanes.py` は parse 失敗時 `ERR` を出さず `parse_row` が無音で None を返す
  （拒否条件: verdict が ok/major 以外 / id 3 桁 zero-pad 不一致 / fix が L1/L2/L3 の 3 分割 /
   L1 が L1S 外 / L2 が WORLDS 外 / L3 が 2〜12 字外または SEQ_RE 該当）。`max_tokens=420` 切断も候補。
- 要望: (a) parse 失敗時に生 judgment 出力を sidecar（audit_v27_rawfail_<lane>.jsonl）へ保存して原因分類、
  (b) レーン完走後に judge_fail id だけを再試行（max_tokens 増・説明文禁止の再明示）、
  (c) `aggregate_v27_verdicts.py` は judge_fail を verdict として合成済み → 再試行後は置換が必要。
- 参考: site frontmatter の world 値は全て WORLDS（キュトス世界/言語魔術世界/現代系/メタ・コミュニティ/横断・普遍）と一致＝world 語彙不整合は主因でない。

## 2. work 未コミット（14:05 時点・稼働中なので連鎖側の DONE コミット待ち）
- `work/yuragi/newwiki/progress.json`（13:38 更新）
- `work/yuragi/system_index/audit_v27_read_1.json`（稼働中・逐次書換）
- `work/yuragi/system_index/audit_v27_summary.json` / `.md`（13:04）

## 3. 正常確認
- site CN 再スキャン: 22,491 ファイル / CN 0 / 非 JIS 稀字 0（cn_gate._CN_STRICT + cp932、引用・frontmatter・コード除外）。site は clean、14:05 分にスキャン成果をコミット＆push。
- Strata: /health ok（swift-1.5-iq3_xxs loaded、max_context 262144）。
- chain v27 lanes12b: PID 10688 / 28288 の watcher 生存、lane1 は 14:01 時点 progress 43/100 で進行中（停滞なし）。lane3 完（ok 76 / major 0）。旧 chain_v27_lanes12.sh の PY 起動失敗は 12b 側で解消済み。
