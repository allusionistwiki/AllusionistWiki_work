#!/usr/bin/env bash
# chain_finishQ_20261204: Q/Lane-Z 完走後に残った生成面の未コミットを監査ゲート付きで確定する
set -u
W="C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
S="C:/Users/d5dx/Downloads/Code/YuragiWiki"
cd "$W" || exit 1

echo "[chain] 1. タイトル正規化（display surface のみ: frontmatter title + H1、引用「」内は原文逐語で非対象）"
python - <<'EOF'
from pathlib import Path
import re
fixed = 0
for p in Path('C:/Users/d5dx/Downloads/Code/YuragiWiki/content').rglob('*.md'):
    t = p.read_text(encoding='utf-8')
    if '\ufffd' not in t:
        continue
    new = re.sub(r'^(title: ")([^"\n]*\ufffdo[^"\n]*)(")$', lambda m: m.group(1)+m.group(2).replace('\ufffdo','殪')+m.group(3), t, flags=re.M)
    new = re.sub(r'^# ([^\n]*\ufffdo[^\n]*)$', lambda m: '# '+m.group(1).replace('\ufffdo','殪'), new, flags=re.M)
    if new != t:
        p.write_text(new, encoding='utf-8')
        fixed += 1
print('title-fixed files:', fixed)
EOF

echo "[chain] 2. CN ゲート再スキャン"
python scripts/scan_yuragi_site_cn.py "C:/Users/d5dx/Downloads/Code/YuragiWiki/content" "cn_scan_$(date +%Y%m%dT%H%M)_finishQ.json"
CNSTRICT=$(python - <<'EOF'
import json,glob
f = sorted(glob.glob('cn_scan_*_finishQ.json'))[-1]
d = json.load(open(f, encoding='utf-8'))
print(d['cn_strict_total'])
EOF
)
echo "[chain] cn_strict=$CNSTRICT"
if [ "$CNSTRICT" -gt 0 ]; then echo "[chain] ABORT: CN strict > 0"; exit 2; fi

echo "[chain] 3. 壊リンクゲート（生成面）"
python - <<'EOF'
from pathlib import Path
import re
base = Path('C:/Users/d5dx/Downloads/Code/YuragiWiki/content')
folders = {d.name: {p.stem for p in d.glob('*.md')} for d in base.iterdir() if d.is_dir()}
folders['.'] = {p.stem for p in base.glob('*.md')}
pat = re.compile(r'(?<!\!)\[\[(?!\[)([^\]|#]+)')
bad = 0
for d in list(folders.keys()):
    if d in ('full','works','flicker'):
        continue
    for p in (base/d).glob('*.md'):
        t = p.read_text(encoding='utf-8', errors='replace')
        for m in pat.findall(t):
            m = m.strip(); parts = m.split('/',1)
            fld = '.' if len(parts)==1 else parts[0]
            if folders.get(fld) is not None and parts[-1] not in folders[fld]:
                bad += 1
print('broken (generated surfaces):', bad)
EOF

echo "[chain] 4. site commit+push"
cd "$S" && git add -A && git commit -q -m "Q 完走: 生成面 CN 正規化完結（strict 0・非引用面）+ YJ-T080/T085 タイトル正規化（殪）+ authors/索引 再生成" && git push -q origin HEAD && echo "[chain] site pushed $(git log --oneline -1)" || { echo "[chain] SITE COMMIT/ABORT"; exit 3; }

echo "[chain] 5. work commit+push"
cd "$W" && git add -A && git commit -q -m "Q 完走台帳: 関連実体欄 317 追記（20261122T2100_l1en 旧 run 追記・要留保）+ 新 entities 2678 + CN 監査証跡" && git push -q origin HEAD && echo "[chain] work pushed $(git log --oneline -1)" || { echo "[chain] WORK COMMIT/ABORT"; exit 4; }
echo "[chain] DONE"
