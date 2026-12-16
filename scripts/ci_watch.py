#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ci_watch.py — site CI 完了監視（head_sha フィルタ・success 確認まで）。

usage: ci_watch.py <repo org/repo> <full_sha40> [poll_seconds] [max_polls]
Token は git credential-manager からこのプロセス内で取得し shell に出さない。
出力: CIWATCH <run_id> <status> <conclusion> / CIWATCH_DONE <conclusion>
"""
import json
import subprocess
import sys
import time
import urllib.request


def get_token():
    out = subprocess.run(["git", "credential-manager", "get", "--no-ui"],
                         input="protocol=https\nhost=github.com\n\n",
                         capture_output=True, text=True).stdout
    for line in out.splitlines():
        if line.startswith("password="):
            return line[len("password="):].strip()
    raise RuntimeError("NO_TOKEN")


def main():
    repo = sys.argv[1]
    sha = sys.argv[2]
    poll = int(sys.argv[3]) if len(sys.argv) > 3 else 60
    maxp = int(sys.argv[4]) if len(sys.argv) > 4 else 90
    tok = get_token()

    def api(path):
        req = urllib.request.Request("https://api.github.com" + path,
                                     headers={"Authorization": "Bearer " + tok,
                                              "User-Agent": "hermes-chain"})
        return json.load(urllib.request.urlopen(req))

    target = None
    for i in range(maxp):
        try:
            runs = api("/repos/%s/actions/runs?per_page=10" % repo)["workflow_runs"]
        except Exception as e:
            print("CIWATCH API_ERR %s" % e, flush=True)
            time.sleep(poll)
            continue
        fresh = [r for r in runs if r.get("head_sha") == sha and r["name"].startswith("Deploy")]
        if fresh:
            target = max(fresh, key=lambda r: r["run_number"])
            print("CIWATCH %s %s %s" % (target["id"], target["status"],
                                         target.get("conclusion")), flush=True)
            if target["status"] == "completed":
                c = target.get("conclusion")
                print("CIWATCH_DONE %s" % c, flush=True)
                return 0 if c == "success" else 2
        time.sleep(poll)
    print("CIWATCH_TIMEOUT sha=%s target=%s" % (sha[:8], target and target["id"]), flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
