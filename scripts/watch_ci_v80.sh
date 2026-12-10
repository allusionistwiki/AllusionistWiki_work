#!/usr/bin/env bash
TOKF_OUT="$TMPDIR/run_v80.out"
PY="$(echo /c/Users/d5dx/AppData/Local/hermes/tools/python-3.14.7*/python)"
for i in $(seq 1 40); do
  R=$("$PY" - <<'PYEOF'
import subprocess, json, urllib.request
p = subprocess.run(["git","credential-manager","get","--no-ui"], input="protocol=https\nhost=github.com\n\n", capture_output=True, text=True, cwd=r"C:/Users/d5dx/Downloads/Code/YuragiWiki")
tok = next((l.split("=",1)[1].strip() for l in p.stdout.splitlines() if l.startswith("password=")), "")
req = urllib.request.Request("https://api.github.com/repos/allusionistwiki/YuragiWiki/actions/runs/48456710259", headers={"Authorization":"Bearer "+tok,"User-Agent":"hermes"})
d = json.loads(urllib.request.urlopen(req).read().decode())
print(d["status"], d.get("conclusion"))
PYEOF
)
  echo "poll $i: $R" >> "$TOKF_OUT"
  case "$R" in
    *completed*) echo "CI_DONE $R $(date +%H:%M:%S)" >> "$TOKF_OUT"; exit 0;;
  esac
  sleep 30
done
echo "CI_TIMEOUT $(date +%H:%M:%S)" >> "$TOKF_OUT"
