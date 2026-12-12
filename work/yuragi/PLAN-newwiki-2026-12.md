# 新版 wiki 再構築 PLAN-NEWWIKI-2026-12（2026-12-11 公定）

用户公定:「全て公定しますのでそのまま進めてください」+ 追加要求:
「現実引用（allusion）はそれがゆらぎの神話を形作るページとして意味のあるページなのか、きちんと見てください。たとえば〜というエンティティは現実の〜を元にしているなど。作る意味がないような引用は削除すること。面統合はその点でよいです。」

## 目標構造（new 版）
1. 面統合: entities/works/allusion_entities 3 面 → 主題ページ 1 面。
   主題ページ = 定義 / 登場の流れ（原文引用＋投稿アンカー）/ 由来・実世界参照節 / 系譜リンク。
   topics 面は維持。old 面（現行 18,834 ページ）は archive として保持しリダイレクト。
2. 軸は 2 つ: `world:`（5 値・現行権威台帳）＋ 主体系ツリー（system 葉・現行 v85 基準 leaf 2..20 継承）。
   type/subtype/class frontmatter は new 面では持たない（構造に吸収）。
3. 品質ゲートは現行様式踏襲: LLM 全件実読 → 権威マージ（verdict > LLM > 決定論）→ 500 件層化監査 major<1%（YJ_RAG=1 証拠付き）。

## 段階
- A0. allusion 価値判定レーン（最優先・先行）: 現行 allusion_entities 3,540 件を LLM 全件実読。
  判定 3 値:
  - keep = 「作中の X は実在 Y に由来する」関係が神話理解に効く（命名源・意匠源・引用元・世界観の素材）。
  - merge = 独立ページ不要、対象主題ページの「由来」節 1 行になる（例: 一般単語・単発言及）。
  - drop = 作成意味なし（語彙一致のみ・偶然の言及・作中と無関係な自己完結話題）。
  台帳: work/yuragi/newwiki/allusion_value/<面>.jsonl（last-wins、resume 対応、RAG 証拠注入）。
- A. 主題クラスタ台帳: RAG 重複群（0.88 連結群）＋ alias 台帳をシードに、LLM 全件実読で主題統合候補を生成。
  台帳: work/yuragi/newwiki/subject_clusters/。統合は候補提示まで、確定は全話使用状況確認（恒久基準）。
- B. 主題ページ生成: 主題単位で L0 原文引用（逐語＋post アンカー）・L2 台帳・allusion 由来節を集約。run 方式（追加専用・run.json）。
- C. 2 軸注入（world + 主体系）→ leaf ゲート 2..20 → 公開チェーン（publish→linkfix→fm gate→qbuild→commit）。
- D. old 面 archive タグ付け＋new 面への導線。

## 基準（allusion 価値・恒久）
- 価値の正: 作中の主題（人物/神格/物品/地名/概念）と実在の参照元との間に「元にした/借りた/似せて作った」関係が原文で裏付けられる。引用は逐語で原文投稿に辿れること。
- drop の例: 語彙が一致するだけの話題（作中と文脈無接続）、一般名詞の独立頁化、実在側にしか内容がない頁（作中との接線なし）、数値/型番の偶然一致。
- merge の例: 「年金」→「128人の年金納税者」の由来行、「Mixi/ミクシィ」→ 対応作中主題の由来行（重複頁は 1 行へ）。

## 台帳と運用
- 進捗: work/yuragi/newwiki/progress.json（段・バッチ・完了数）。
- LLM は Strata 直列 1 本（A0 → A → B の順）。RAG 増分更新は system_map/内容変更後必ず。
- cron 7ed9e44b0fac が watchdog（30 分）で次バッチ自走。

## 運用記録（逐次追記・恒久手順）
- 2026-12-12 段階B 引用供給: 面ページに逐語引用を持たない群（no_quotes 7,335）は決定論原文検索レーン `scripts/extract_newwiki_l0_quotes.py` で回収（総称=disp+成員 stem+frontmatter title/term を正規化索引→原文 index マップ→文境界拡張、英字短文と単語内部分一致 False hit と <12字断片をゲート）。7,335→4,891 群・27,112 引用（約 65s・非 Strata・Strata 監査レーンと並列可）。生成器 `build_newwiki_subject_pages.py` は L0QLEDGER を同一逐語ゲートで flow へ供給する（台帳更新→生成器再走のみ）。定義節は works 面の投稿ヘッダ行（`**N**`）・メタ行を除去。主題名 12 字超は括弧注記除去の機械略称で 270 回収、残 1,390 は LLM 略称裁定レーンに委ねる。残 gap no_quotes 2,688 は RAG 近似検索（top-k 原文断片→逐語ゲート）で回収する。
- 2026-12-12 略称裁定レーン恒久化: `scripts/shorten_subject_names.py`（subject_name_reject 1,390 群・l0 面ページ引用アンカー→前後10投稿文脈付き LLM 裁定・name_ok ゲート 2..12 字・台帳 data/short_names.jsonl last-wins resume）。生成器は `load_short_names()` で gkey→表示名を disp 選択へ読む（short_name_llm）。起動は chain_shorten_lf.sh（v27 lane3 AUDIT_LANE_DONE 検知→Strata 直列引き継ぎ→略称完走後 生成器全量再生成）。二重起動防止 = data/shorten.lock + 稼働プロセス照合。
- RAG 注意: `build_rag_corpus.py` の page 面は site `content/` 由来。new 面（subject_pages run）は site 配置（Stage C 公開）後に corpus 再構築→embed 増分が正しい順序。
- 2026-12-12 段階C 公開配置（実行）: 旧解析面 entities/allusion_entities/topics/works を site `content/old/` へ git mv（faces-only 移動。frontmatter・slug 不変 ⇒ 既存 URL と全クロリンク健全性そのままで、旧面 prefix リンクの書き換えだけで済む）。new 面 `subjects/`（9,915 主題）は `scripts/publish_newwiki_subjects.py` が最新 subject_pages run を全面掃除→コピー→index.md 生成（topic 導線は frontmatter `term:` 索引から実在ページのみ・不存在語はテキスト）。配置後は site 側で `npx quartz build` を foreground 完走させてから commit（frontmatter 死の早期検出・publish 完走後 add 原則）。
- 2026-12-12 linkfix 段階C 対応（恒久）: `scripts/linkfix_yuragi.py` を (1) 旧面 prefix の old/ alias 追従、(2) 面 prefix の多段（入れ子 `full/<篇>/pN`）対応、(3) 相対リンク `../index` 等はディスク実在解決で保持（旧実装は face 索引に無いという理由だけで 9,915 件の主題索引導線を textify していた）、(4) 無 face 語は site 一義 basename 索引（曖昧 basename は除外＝Quartz basename 解決と同一条件）→ topics term 索引 → 表記ゆれ部分一致（一意のみ）→ 表示テキスト化、に拡張。走査対象は全生成面（原文面 full/works/free/units と old/works は原文逐語保持のためスコープ外）。収束測定は `scripts/scan_yuragi_unresolved.py`（生成面のみ・unresolved=0 ゲート）。
