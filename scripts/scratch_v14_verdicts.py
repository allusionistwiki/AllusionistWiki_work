# v14 audit round: record 51 major verdicts into system_verdicts.json
import json, re, os

ROOT = r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work"
SHEET_DIR = os.path.join(ROOT, "work/yuragi/system_index")
VERD = os.path.join(ROOT, "work/yuragi/system_verdicts.json")

# id -> world override. Category is always kept from the sheet row.
# "SERIES" = keep original series segment (only 現代系 family targets).
W = "KEEP/キトス世界"
M = "KEEP/メタ・コミュニティ"
Q = "KEEP/現代系/SERIES"
TARGETS = {
 5:W, 37:W, 38:Q, 49:Q, 48:W, 53:M, 81:Q, 89:W,
 107:W, 117:W, 118:W, 143:M, 146:W, 158:W, 174:M, 193:M, 194:M,
 201:M, 239:W, 242:M, 244:M, 252:Q, 253:W, 254:Q, 270:W, 274:M,
 279:W, 280:W, 281:W, 293:M, 315:Q, 317:W, 332:W, 333:W, 360:W,
 383:Q, 388:M, 398:M, 401:W, 402:W, 404:W, 427:W, 437:W, 439:W,
 443:W, 462:W, 463:W, 469:W, 483:W, 490:W, 499:M,
}

def parse_sheets():
    items = {}
    for n in range(1, 6):
        p = os.path.join(SHEET_DIR, f"audit_sheet_v14_{n}.md")
        txt = open(p, encoding="utf-8").read()
        for m in re.finditer(r"^## (\d{3}) (\S+\.md)(?: [^\n]*)?\nsystem: (.+?)\s*$", txt, re.M):
            items[int(m.group(1))] = (m.group(2), m.group(3).strip())
    return items

items = parse_sheets()
assert len(items) >= 498, len(items)   # 2 rows (228/362) use multi-line system format; not verdict targets
missing = [i for i in TARGETS if i not in items]
assert not missing, missing

verd = json.load(open(VERD, encoding="utf-8"))
before = len(verd)
new = 0
for iid, target in TARGETS.items():
    slug, sysv = items[iid]
    segs = sysv.split("/")
    assert len(segs) >= 2, (iid, sysv)
    parts = target.split("/")
    out = [segs[0], parts[1]]
    if len(parts) > 2 and parts[2] == "SERIES":
        assert len(segs) >= 3, (iid, sysv)
        out.append(segs[2])
    elif len(segs) >= 3:
        out.append(segs[2])  # keep grp segment: merge requires 3 parts (dom/world/grp)
    t = "/".join(out)
    key = slug
    if key not in verd:
        new += 1
    verd[key] = t

json.dump(verd, open(VERD, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("RECORDED total_entries=%d before=%d new=%d over=%d" % (len(verd), before, new, len(TARGETS)))
