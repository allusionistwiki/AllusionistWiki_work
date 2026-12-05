#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."
echo "CHAIN v0.4 START $(date -Iseconds)"
echo "--- entities repair (v0.4) ---"
python scripts/classify_yuragi_entities_v2.py --terms-file work/yuragi/L1/repair_terms.txt --limit 6000
echo "--- works repair (v0.4) ---"
python scripts/classify_yuragi_works_v2.py --slug-file work/yuragi/L1/repair_slugs_works.txt
echo "--- allusions repair (v0.4) ---"
python scripts/classify_yuragi_allusions_v2.py --slug-file work/yuragi/L1/repair_slugs_allusion.txt --limit 2000
echo "--- topics repair (v0.4) ---"
python scripts/classify_yuragi_topics_v2.py --slug-file work/yuragi/L1/repair_slugs_topics.txt --limit 600
echo "CHAIN v0.4 COMPLETE $(date -Iseconds)"
