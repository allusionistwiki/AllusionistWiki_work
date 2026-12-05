#!/usr/bin/env bash
# YuragiWiki 体系分類 直列チェーン（Strata 単一スロット）: entities 全件 → works 曖昧レーン → allusion → topics
cd /c/Users/d5dx/Downloads/Code/AllusionistWiki_work || exit 1
echo "CHAIN START $(date -Iseconds)"
echo "--- entities full (v0.3) ---"
python scripts/classify_yuragi_entities_v2.py --limit 6000 2>&1 | grep -E "target=|DONE|Traceback|Error"
echo "--- works llm lane ---"
MAP=$(ls work/yuragi/L1/runs/*_l1map/mapped.jsonl 2>/dev/null | head -1)
python scripts/classify_yuragi_works_v2.py --map-file "$MAP" 2>&1 | grep -E "target=|DONE|Traceback|Error"
echo "--- allusions lane ---"
python scripts/classify_yuragi_allusions_v2.py --limit 1500 2>&1 | grep -E "target=|DONE|Traceback|Error"
echo "--- topics lane ---"
python scripts/classify_yuragi_topics_v2.py --limit 500 2>&1 | grep -E "target=|DONE|Traceback|Error"
echo "CHAIN COMPLETE $(date -Iseconds)"
