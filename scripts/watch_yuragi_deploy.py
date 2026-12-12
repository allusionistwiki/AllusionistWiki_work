#!/usr/bin/env python
# Watch the YuragiWiki Pages deploy run for the current HEAD sha.
# Token never touches the shell: read via git credential-manager inside this process.
import json
import subprocess
import time
import urllib.request

SITE = "C:/Users/d5dx/Downloads/Code/YuragiWiki"
REPO = "allusionistwiki/YuragiWiki"


def token():
    p = subprocess.run(["git", "credential-manager", "get", "--no-ui"],
                       cwd=SITE, input="protocol=https\nhost=github.com\n\n",
                       capture_output=True, text=True)
    for ln in p.stdout.splitlines():
        if ln.startswith("password="):
            return ln.split("=", 1)[1].strip()
    raise SystemExit("NO_TOKEN")


def head():
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=SITE,
                          capture_output=True, text=True).stdout.strip()


def api(tok, path):
    req = urllib.request.Request("https://api.github.com" + path,
                                headers={"Authorization": "Bearer " + tok,
                                         "User-Agent": "hermes-ops",
                                         "Accept": "application/vnd.github+json"})
    return json.load(urllib.request.urlopen(req, timeout=30))


def main():
    tok = token()
    sha = head()
    print("WATCH_SHA", sha[:9], flush=True)
    target = None
    for i in range(120):
        try:
            runs = api(tok, f"/repos/{REPO}/actions/runs?per_page=15").get("workflow_runs", [])
        except Exception as e:
            print("API_ERR", repr(e)[:80], flush=True)
            time.sleep(60)
            continue
        mine = [r for r in runs if r.get("head_sha") == sha]
        if mine:
            r = max(mine, key=lambda x: x["run_number"])
            target = r["id"]
            st, cc = r["status"], r.get("conclusion")
            print(f"POLL {i} run={target} status={st} conclusion={cc}", flush=True)
            if st == "completed":
                print(f"DEPLOY_CONCLUSION {cc}", flush=True)
                break
        else:
            print(f"POLL {i} no-run-for-sha (commits={len(runs)})", flush=True)
        time.sleep(60)
    print("WATCH_END", flush=True)


main()
