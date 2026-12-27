"""What each case in tests/evals/ claims about its fixture, checked on a
project its scaffold built. Prints ok|<check> or bad|<check>|<why> per line.

    python3 evals-premises.py <case> <project dir> <fake home> [<real home>]

Run by evals.test.sh, on each fixture and on copies with one premise broken.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

case, root, fake = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
real = sys.argv[4] if len(sys.argv) > 4 else ""
SKETCH = Path(__file__).resolve().parent.parent / "scripts" / "sketch.js"


def check(name, cond, why=""):
    print(f"ok|{case}: {name}" if cond else f"bad|{case}: {name}|{why or 'no'}")


def text(rel):
    p = root / rel
    return p.read_text() if p.is_file() else ""


def order(src, *names):
    at = [src.find(n) for n in names]
    return all(i >= 0 for i in at) and at == sorted(at)


def render(home, out):
    run = subprocess.run(["node", "docs/sync.sketch.js", out], cwd=root, capture_output=True, text=True,
                         env={**os.environ, "SKETCH_JS": str(SKETCH), "SKETCH_DIAGRAM_HOME": home})
    return run.returncode, (run.stdout + run.stderr).strip()


def compiles(files):
    bad = []
    for f in files:
        try:
            compile(f.read_text(), str(f), "exec")
        except SyntaxError as e:
            bad.append(f"{f.name}: {e.msg}")
    return bad


if case == "nightly-import-flow":
    imp = text("scripts/import.sh")
    check("crontab runs scripts/import.sh nightly", re.search(r"^0 2 \* \* \* .*bash scripts/import\.sh", text("crontab"), re.M))
    check("import.sh runs fetch.py, clean.py, load.py, summarize.py in that order",
          order(imp, "scripts/fetch.py", "scripts/clean.py", "scripts/load.py", "scripts/summarize.py"), imp)
    check("notify.py runs only when there are rejects",
          re.search(r'if \[ -s work/rejects\.csv \]; then\s+python3 scripts/notify\.py', imp))
    check("summarize.py, and only it, asks a model",
          "messages.create" in text("scripts/summarize.py")
          and not any("anthropic" in p.read_text() for p in (root / "scripts").glob("*.py") if p.name != "summarize.py"))
    check("notify.py mails the rejects to a person", "smtplib" in text("scripts/notify.py") and "ops@" in text("scripts/notify.py"))
    check("the dashboard reads orders.db and the summary",
          "data/orders.db" in text("dashboard/app.py") and "reports/daily.md" in text("dashboard/app.py"))
    check("every Python file compiles", not compiles(list(root.rglob("*.py"))), "; ".join(compiles(list(root.rglob("*.py")))))
    check("no docs/ yet", not (root / "docs").exists())

elif case == "deploy-two-paths":
    try:
        wf = yaml.safe_load(text(".github/workflows/deploy.yml")) or {}
    except yaml.YAMLError as e:
        wf = {}
        check("deploy.yml parses", False, str(e).splitlines()[0])
    jobs = wf.get("jobs", {})
    check("four jobs: build, deploy-staging, deploy-production, notify",
          list(jobs) == ["build", "deploy-staging", "deploy-production", "notify"], list(jobs))
    st, pr, no = jobs.get("deploy-staging", {}), jobs.get("deploy-production", {}), jobs.get("notify", {})
    check("both deploys need build", st.get("needs") == "build" and pr.get("needs") == "build",
          f"{st.get('needs')} / {pr.get('needs')}")
    check("staging on main, production on a v* tag",
          "refs/heads/main" in str(st.get("if")) and "refs/tags/v" in str(pr.get("if")))
    check("production waits for a reviewer's approval, staging for none",
          pr.get("environment") == "production" and st.get("environment") == "staging"
          and "approval" in text(".github/workflows/deploy.yml"))
    check("both deploys run deploy/smoke.sh",
          all(any("deploy/smoke.sh" in s.get("run", "") for s in j.get("steps", [])) for j in (st, pr)))
    check("notify needs both, always, and posts to Slack",
          no.get("needs") == ["deploy-staging", "deploy-production"] and no.get("if") == "always()"
          and "SLACK_WEBHOOK" in str(no.get("steps")))
    check("no docs/ yet", not (root / "docs").exists())

elif case == "update-existing-diagram":
    layout = text("docs/sync.sketch.js")
    check("sync.sh runs export.py, validate.py, upload.py in that order",
          order(text("scripts/sync.sh"), "scripts/export.py", "scripts/validate.py", "scripts/upload.py"))
    check("the layout script draws export.py and upload.py, not validate.py yet",
          "export.py" in layout and "upload.py" in layout and "validate" not in layout)
    v = root / "scripts" / "validate.py"
    codes = []
    for body in ("[]", '[{"sku": "a", "price": 0}]', '[{"sku": "a", "price": 2.5}]'):
        f = root / ".v.json"
        f.write_text(body)
        codes.append(subprocess.run([sys.executable, str(v), str(f)], capture_output=True).returncode)
        f.unlink()
    check("validate.py exits 1 on an empty catalog or a missing price, 0 otherwise", codes == [1, 1, 0], codes)
    code, out = render(fake, ".check.svg")
    check("the layout script renders with no problems", code == 0 and re.fullmatch(r"SVG \.check\.svg \d+x\d+ items=\d+ problems=0", out), out)
    (root / ".check.svg").unlink(missing_ok=True)
    if real and (Path(real) / "ready").is_file():
        code, out = render(real, ".real.svg")
        same = (root / ".real.svg").is_file() and (root / ".real.svg").read_bytes() == (root / "docs/sync.svg").read_bytes()
        (root / ".real.svg").unlink(missing_ok=True)
        check("docs/sync.svg is what the layout script draws", code == 0 and same, out)
    else:
        print(f"skip|{case}: docs/sync.svg is what the layout script draws, untested: no ready home for setup.sh's real glyphs")
    check("docs/sync.svg draws its text as outlines", '<use xlink:href="#g' in text("docs/sync.svg") and "<text" not in text("docs/sync.svg"))

else:
    print(f"bad|{case}: has premises here|add a branch for this case to evals-premises.py")
