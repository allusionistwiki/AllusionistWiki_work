#!/usr/bin/env python
# chain_v149b: v149 bash 連鎖の lane 部分を python 直走で完結させる（bash 殺し回避）。
# 手順: lane2-4 再判定(resume) -> aggregate v32 -> V148 DONE 待ち -> apply_v30_majors(v32) -> leaf gate -> DONE マーカー
#  publish 連鎖は次 tick の v149c 側（apply 後）。マーカーは chain_v149.log 同一語で watchdog と互換。
import subprocess, sys, time, os
from pathlib import Path
import datetime as dt

W = Path("C:/Users/d5dx/Downloads/Code/AllusionistWiki_work")
LOG = W / "data/chain_v149.log"
PY = sys.executable

def log(msg):
    line = f"{msg} {dt.datetime.now().strftime('%H:%M:%S')}"
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")

env = dict(os.environ)
env["YJ_CTX"] = "1"; env["YJ_RAG"] = "1"; env["YJ_BATCH"] = "6"

def run(args, env_extra=None):
    e = dict(env)
    if env_extra: e.update(env_extra)
    with LOG.open("a", encoding="utf-8") as f:
        rc = subprocess.call([PY, "-u"] + args, cwd=str(W), stdout=f, stderr=subprocess.STDOUT, env=e)
    return rc

log("V149B_START")
os.chdir(W)

for lane in (2, 3, 4):
    rc = run(["scripts/audit_v27_lanes.py", "--lane", str(lane), "--ver", "v32"])
    log(f"REJUDGE_LANE{lane}_EXIT {rc}")

rc = run(["scripts/aggregate_v27_verdicts.py", "--ver", "v32"])
log(f"AGG_EXIT {rc}")
if rc != 0:
    log("V149B_FAIL aggregate")
    sys.exit(1)

# publish 併走禁止: v148 完走待ち（V148 DONE + lock 解放）
converged = False
for i in range(120):
    try:
        txt = (W / "data/chain_v148.log").read_text(encoding="utf-8", errors="replace")
    except Exception:
        txt = ""
    if "V148 DONE" in txt and not (W / "data/v148.lock").exists():
        converged = True
        break
    time.sleep(120)
if not converged:
    log("V149B_TIMEOUT_v148")
    sys.exit(1)
log("V148_CONVERGED")

env_extra = {"YJ_APPLY_VER": "v32"}
rc = run(["scripts/apply_v30_majors.py"], env_extra)
log(f"APPLY_EXIT {rc}")
if rc != 0:
    log("V149B_FAIL apply_v32")
    sys.exit(1)

import json
try:
    sm = json.loads((W / "work/yuragi/system_index/system_map.json").read_text(encoding="utf-8"))
    pages = 0
    for dom in sm.values():
        for leaf in (dom.get("leaves", {}) or {}).values():
            pages += len(leaf.get("members", []) or [])
        for leaf in (dom.get("system", {}) or {}).values():
            pages += len(leaf.get("members", []) or [])
except Exception as e:
    pages = 0
    log(f"LEAFGATE_PAGES_FAIL {e}")
rc = run(["scripts/check_leaf_gate.py", str(pages)])
log(f"LEAFGATE_EXIT {rc} pages={pages}")

log("V149B LANES+APPLY DONE")
