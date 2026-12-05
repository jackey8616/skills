#!/usr/bin/env bash
# Tests for skills/review-loop/scripts/lock.sh: what it fetches and how,
# through gh api or, without a gh that works, the same calls over HTTPS, what
# the lock records, where the run lives, a run that takes over from an
# unfinished one, and where an allow line came from, through every script.
# Offline: a fake gh on PATH and a stub API server on 127.0.0.1, in
# throwaway repos.
#
#   bash skills/review-loop/tests/lock.test.sh
set -uo pipefail
. "$(dirname "$0")/helpers.sh"

# No token or proxy of the session running the tests reaches a stub, and no
# fetch reaches the network: REVIEW_LOOP_GITHUB_API points every HTTPS fetch
# at the stub below unless a test says otherwise.
unset GH_TOKEN GITHUB_TOKEN GH_ENTERPRISE_TOKEN GITHUB_ENTERPRISE_TOKEN \
  http_proxy HTTP_PROXY https_proxy HTTPS_PROXY all_proxy ALL_PROXY REVIEW_LOOP_GITHUB_API
export no_proxy=127.0.0.1,localhost NO_PROXY=127.0.0.1,localhost

# A stub GitHub REST API, python's standard library only. It answers GET
# <path> from $GH_FIXTURES as the fake gh does, after an /api/v3 or /moved
# prefix; a fixture of several JSON values back to back is one page each,
# ?page=<n>, with a Link rel="next" to the next. Its state is in its own
# directory: port, log (a JSON line per request: target, auth, host) and mode,
# read on each request: serve, or one of
#   hang            never answer
#   ratelimit       403 with x-ratelimit-remaining: 0
#   ratelimit429    429
#   echo            401 whose message repeats the Authorization header
#   echo-long       the same after 284 x's, so a cut at 300 lands in it
#   drip            serve, but an answer that isn't comments in four parts,
#                   four seconds apart: 16 seconds, never 10 silent
#   badlink         serve, but comments with a Link that doesn't parse
#   deep            serve, but comments nested 200000 arrays deep
#   redirect <url>  302 to <url>/moved<path>
# It also answers a proxy's absolute-URL request, by the URL's path.
cat > "$WORK/stub.py" <<'PY'
import json, os, sys, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn

state, fixtures, lock = sys.argv[1], os.environ["GH_FIXTURES"], threading.Lock()


class Server(ThreadingMixIn, HTTPServer):
    daemon_threads = True


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def answer(self, code, value, headers=(), drip=False, raw=None):
        body = raw if raw is not None else json.dumps(value).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        if not drip:
            self.wfile.write(body)
            return
        part = len(body) // 4 + 1
        for i in range(0, len(body), part):
            time.sleep(4)
            self.wfile.write(body[i:i + part])
            self.wfile.flush()

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        with lock, open(os.path.join(state, "log"), "a") as f:
            f.write(json.dumps({"target": self.path, "auth": self.headers.get("Authorization"),
                                "host": self.headers.get("Host")}) + "\n")
        try:
            with open(os.path.join(state, "mode")) as f:
                mode = f.read().strip()
        except OSError:
            mode = "serve"
        path, query = u.path, ("?" + u.query if u.query else "")
        if mode == "hang":
            time.sleep(60)
            return
        if mode == "ratelimit":
            return self.answer(403, {"message": "API rate limit exceeded"},
                               [("x-ratelimit-remaining", "0"), ("x-ratelimit-reset", "1767225600")])
        if mode == "ratelimit429":
            return self.answer(429, {"message": "Too many requests"})
        if mode == "echo":
            return self.answer(401, {"message": "Bad credentials: %s" % self.headers.get("Authorization")})
        if mode == "echo-long":
            return self.answer(401, {"message": "x" * 284 + " %s" % self.headers.get("Authorization")})
        if mode.startswith("redirect ") and not path.startswith("/moved/"):
            self.send_response(302)
            self.send_header("Location", mode[len("redirect "):] + "/moved" + path + query)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        for prefix in ("/moved", "/api/v3"):
            if path.startswith(prefix + "/"):
                path = path[len(prefix):]
        name = os.path.join(fixtures, path.lstrip("/").replace("/", "_") + ".json")
        if not os.path.isfile(name):
            return self.answer(404, {"message": "Not Found"})
        with open(name) as f:
            data, values, dec, i = f.read(), [], json.JSONDecoder(), 0
        while i < len(data):
            v, i = dec.raw_decode(data, i)
            values.append(v)
            while i < len(data) and data[i].isspace():
                i += 1
        q = urllib.parse.parse_qs(u.query)
        page = int(q.get("page", ["1"])[0])
        headers = []
        if page < len(values):
            q["page"] = [str(page + 1)]
            headers.append(("Link", '<http://%s%s?%s>; rel="next"'
                            % (self.headers.get("Host"), u.path, urllib.parse.urlencode(q, doseq=True))))
        comments = path.endswith("/comments")
        if mode == "deep" and comments:
            return self.answer(200, None, raw=b"[" * 200000 + b"]" * 200000)
        if mode == "badlink" and comments:
            headers = [("Link", '<http://[::1>; rel="next"')]
        self.answer(200, values[page - 1], headers, drip=mode == "drip" and not comments)


srv = Server(("127.0.0.1", 0), Stub)
with open(os.path.join(state, "port.tmp"), "w") as f:
    f.write(str(srv.server_address[1]))
os.replace(os.path.join(state, "port.tmp"), os.path.join(state, "port"))
srv.serve_forever()
PY

# start_stub <name> — a stub, its state in $WORK/<name>/. Sets STUB to its
# base URL.
start_stub() {
  local d="$WORK/$1" i=0
  mkdir -p "$d"; : > "$d/log"
  python3 "$WORK/stub.py" "$d" 2> "$d/err" &
  BG_PIDS="$BG_PIDS $!"
  while [ ! -s "$d/port" ] && [ "$i" -lt 100 ]; do sleep 0.1; i=$((i + 1)); done
  [ -s "$d/port" ] || bad "stub $1 started" "$(cat "$d/err")"
  STUB="http://127.0.0.1:$(cat "$d/port")"
}
# stub_log <name> — what stub <name> was asked, a line per request:
# <target> auth=<the Authorization header, or ->.
stub_log() { python3 -c 'import json, sys
for line in open(sys.argv[1]):
    r = json.loads(line); print(r["target"], "auth=" + (r["auth"] or "-"))' "$WORK/$1/log"; }
# mode <name> <mode> — how stub <name> answers from now on; clears its log.
mode() { printf '%s\n' "$2" > "$WORK/$1/mode"; : > "$WORK/$1/log"; }
start_stub api; API="$STUB"
export REVIEW_LOOP_GITHUB_API="$API"

echo "SKILL.md"
for form in '${CLAUDE_SKILL_DIR}/scripts/lock.sh' '$HOME/.agents/skills/review-loop/scripts/lock.sh'; do
  grep -qF "$form" "$SKILL_DIR/SKILL.md" && ok "SKILL.md runs $form" || bad "SKILL.md runs $form" "not found"
done

# An issue, its comments over three pages, a PR that closes it and one more
# issue, and that issue. Bodies hold CRLFs, non-ASCII, and shell syntax, to
# show they're stored as fetched; allow lines sit in bodies and a comment.
python3 - "$GH_FIXTURES" <<'PY'
import json, os, sys
d = sys.argv[1]
def put(path, value):
    open(os.path.join(d, path.replace("/", "_") + ".json"), "w").write(json.dumps(value))
put("repos/acme/widgets/issues/7", {
    "title": "divide by zero: raise ValueError, not ZeroDivisionError",
    "html_url": "https://github.com/acme/widgets/issues/7",
    "body": "divide(a, 0) must raise ValueError.\r\n\r\nNot `$HOME` or $(whoami): café ✓\r\nreview-loop-allow: tests/old_*.py\r\n  review-loop-allow:   ci/**  \r\n"})
put("repos/acme/widgets/issues/7/comments", [
    {"user": {"login": "ann"}, "created_at": "2026-01-01T00:00:00Z", "body": "First comment, page one."}])
# The second page of comments: gh --paginate prints each page's array in turn.
open(os.path.join(d, "repos_acme_widgets_issues_7_comments.json"), "a").write(json.dumps([
    {"user": {"login": "bob"}, "created_at": "2026-01-02T00:00:00Z",
     "body": "Second comment, page two.\nreview-loop-allow: everything/**"}]))
open(os.path.join(d, "repos_acme_widgets_issues_7_comments.json"), "a").write(json.dumps([
    {"user": {"login": "cy"}, "created_at": "2026-01-03T00:00:00Z", "body": "Third comment, page three."}]))
put("repos/acme/widgets/pulls/9", {
    "title": "Raise ValueError on a zero divisor",
    "html_url": "https://github.com/acme/widgets/pull/9",
    "body": "Fixes #7, and closes acme/other#3.\r\nreview-loop-allow: docs/**\r\n"})
put("repos/acme/other/issues/3", {
    "title": "Other repo's issue", "html_url": "https://github.com/acme/other/issues/3",
    "body": "The other half.\nreview-loop-allow: other/**"})
PY

field() { python3 -c 'import json, sys; v = json.load(open(sys.argv[1]))
for k in sys.argv[2].split("."): v = v[k]
print(json.dumps(v) if not isinstance(v, str) else v)' "$RUN/lock.json" "$1"; }
contains() { python3 -c 'import sys; sys.exit(0 if sys.argv[2].encode() in open(sys.argv[1], "rb").read() else 1)' "$1" "$2"; }

echo "lock.sh --issue"
new_repo "$WORK/re po"
(cd "$REPO" && git remote add origin https://github.com/acme/widgets.git)
: > "$GH_LOG"
lock --issue 7
[[ "$LOCKED" =~ ^LOCK\ [0-9a-f]{12}\ base=[0-9a-f]{40}\ checks=0\ protected=0\ run=/.+ ]] && [ "$RC" -eq 0 ] \
  && ok "prints LOCK <lock> base=<sha> checks=0 run=<dir>, exit 0, for a base with no check list" || bad "LOCK line" "rc=$RC $OUT"
[ -f "$RUN/lock.json" ] && [ -f "$RUN/requirement.md" ] && [ -f "$RUN/state.json" ] && [ -f "$RUN/ledger.sha256" ] \
  && ok "the run holds lock.json, requirement.md, state.json, ledger.sha256" || bad "run files" "$(ls "$RUN")"
grep -qv '^api ' "$GH_LOG" && bad "only gh api" "$(cat "$GH_LOG")" || ok "every gh call is gh api: no issue view, pr view or api graphql"
grep -qx 'api --hostname github.com repos/acme/widgets/issues/7' "$GH_LOG" && grep -qx 'api --hostname github.com --paginate repos/acme/widgets/issues/7/comments' "$GH_LOG" \
  && ok "a bare number resolves owner and repo from origin; the issue, then its comments, paginated" || bad "gh calls" "$(cat "$GH_LOG")"
verbatim() { contains "$RUN/requirement.md" "$2" && ok "requirement.md holds the $1 verbatim" || bad "verbatim $1" "not in requirement.md"; }
verbatim title "divide by zero: raise ValueError, not ZeroDivisionError"
verbatim "body, CRLFs and shell syntax" "$(printf 'divide(a, 0) must raise ValueError.\r\n\r\nNot `$HOME` or $(whoami): café ✓\r\nreview-loop-allow: tests/old_*.py\r\n')"
verbatim "first page's comment" "First comment, page one."
verbatim "second page's comment" "$(printf 'Second comment, page two.\nreview-loop-allow: everything/**')"
verbatim "third page's comment" "Third comment, page three."
verbatim "issue's URL" "https://github.com/acme/widgets/issues/7"
[ "$(field source)" = script ] && ok "a fetch records source=script" || bad "source" "$(field source)"
[ "$(field allow)" = '["tests/old_*.py", "ci/**"]' ] \
  && ok "review-loop-allow: lines from the body are locked, and the one in a comment isn't" || bad "allow" "$(field allow)"
[ "$(field max_rounds)" = 10 ] && ok "the round limit is 10 by default" || bad "max_rounds" "$(field max_rounds)"
[ "$(field base)" = "$(git -C "$REPO" rev-parse HEAD)" ] && ok "--base defaults to HEAD, as a full sha" || bad "base" "$(field base)"
[ "$(field lock | cut -c1-12)" = "$(printf '%s' "$LOCKED" | cut -d' ' -f2)" ] \
  && ok "the LOCK line's lock is the first 12 of the full one" || bad "lock" "$(field lock)"

echo "lock.sh --issue <url>, gh failing"
: > "$GH_LOG"
lock --issue https://github.com/acme/widgets/issues/7
grep -qx 'api --hostname github.com repos/acme/widgets/issues/7' "$GH_LOG" && ok "a URL names owner, repo and number" || bad "URL" "$(cat "$GH_LOG")"
before="$(ls "$REVIEW_LOOP_HOME"/*/ | sort)"
try_lock --issue 404
[ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=fetch-failed" ] && printf '%s' "$OUT" | grep -q -- '--text-file' \
  && ok "gh can't fetch → LOCK fail reason=fetch-failed, pointing at --text-file" || bad "fetch failed" "rc=$RC $OUT"
[ "$(ls "$REVIEW_LOOP_HOME"/*/ | sort)" = "$before" ] && ok "and no run is created" || bad "no run" "$(ls "$REVIEW_LOOP_HOME"/*/)"

echo "lock.sh --pr"
: > "$GH_LOG"
lock --pr 9
grep -qx 'api --hostname github.com repos/acme/widgets/pulls/9' "$GH_LOG" && grep -qx 'api --hostname github.com repos/acme/widgets/issues/7' "$GH_LOG" \
  && grep -qx 'api --hostname github.com repos/acme/other/issues/3' "$GH_LOG" && ! grep -q graphql "$GH_LOG" \
  && ok "the PR, then each issue its body closes by keyword, through gh api" || bad "PR calls" "$(cat "$GH_LOG")"
contains "$RUN/requirement.md" "Raise ValueError on a zero divisor" && contains "$RUN/requirement.md" "divide(a, 0) must raise ValueError." \
  && contains "$RUN/requirement.md" "The other half." && ok "requirement.md holds the PR and both issues" || bad "PR requirement" "$(cat "$RUN/requirement.md")"
[ "$(field allow)" = '["docs/**", "tests/old_*.py", "ci/**", "other/**"]' ] \
  && ok "allow lines come from the PR body and the closed issues' bodies" || bad "PR allow" "$(field allow)"

echo "lock.sh --issue <n>, --pr <n>: origin's host"
# A stand-in for `ssh -G <host>`, which prints the config for a host:
# github-work is an alias for github.com, and broken can't be read.
cat > "$WORK/bin/ssh" <<'EOF'
#!/usr/bin/env bash
[ "$1" = -G ] || exit 255
case "$2" in
  github-work) printf 'user git\nhostname github.com\nport 22\n' ;;
  broken) exit 255 ;;
  *) printf 'user git\nhostname %s\nport 22\n' "$2" ;;
esac
EOF
chmod +x "$WORK/bin/ssh"
# origin_host <origin> <first gh call> <name>
origin_host() {
  (cd "$REPO" && git remote set-url origin "$1")
  : > "$GH_LOG"
  lock --issue 7
  [ "$(head -n 1 "$GH_LOG")" = "$2" ] && ok "$3" || bad "$3" "$(cat "$GH_LOG")"
}
ghe='api --hostname ghe.example.com repos/acme/widgets/issues/7'
origin_host https://ghe.example.com/acme/widgets.git "$ghe" "an https origin on another host → gh api --hostname <that host>"
grep -qx 'api --hostname ghe.example.com --paginate repos/acme/widgets/issues/7/comments' "$GH_LOG" \
  && ok "and the comments come from that host too" || bad "comments host" "$(cat "$GH_LOG")"
origin_host git@ghe.example.com:acme/widgets.git "$ghe" "git@<host>:owner/repo → --hostname <host>"
origin_host ssh://git@GHE.example.com:2222/acme/widgets.git "$ghe" "ssh://git@<host>:<port>/owner/repo → --hostname <host>, lowercased"
origin_host git@github-work:acme/widgets.git 'api --hostname github.com repos/acme/widgets/issues/7' "an ssh alias that ssh -G maps to github.com → --hostname github.com"
origin_host git@broken:acme/widgets.git 'api --hostname broken repos/acme/widgets/issues/7' "an alias ssh -G can't read → the alias as given"
origin_host https://GitHub.com/acme/widgets 'api --hostname github.com repos/acme/widgets/issues/7' "github.com, in any case → --hostname github.com, lowercased"
(cd "$REPO" && git remote set-url origin https://github.com/acme/widgets.git)
: > "$GH_LOG"
GH_HOST=ghe.example.com lock --issue 7
[ "$(head -n 1 "$GH_LOG")" = 'api --hostname github.com repos/acme/widgets/issues/7' ] \
  && ok "GH_HOST set elsewhere: still --hostname github.com, so gh asks the host lock.json names" || bad "GH_HOST" "$(cat "$GH_LOG")"
(cd "$REPO" && git remote set-url origin git@ghe.example.com:acme/widgets.git)
: > "$GH_LOG"
lock --pr 9
grep -qx 'api --hostname ghe.example.com repos/acme/widgets/pulls/9' "$GH_LOG" \
  && grep -qx 'api --hostname ghe.example.com repos/acme/widgets/issues/7' "$GH_LOG" \
  && grep -qx 'api --hostname ghe.example.com repos/acme/other/issues/3' "$GH_LOG" \
  && ok "--pr <n> takes origin's host for the PR and each issue it closes" || bad "PR host" "$(cat "$GH_LOG")"
rm -f "$WORK/bin/ssh"
(cd "$REPO" && git remote set-url origin https://github.com/acme/widgets.git)

echo "lock.sh with gh working: gh only"
mode api serve; : > "$GH_LOG"
lock --issue 7; cp "$RUN/requirement.md" "$WORK/gh-issue.md"; gh_lock="$(field lock)"
[ -s "$GH_LOG" ] && [ ! -s "$WORK/api/log" ] && ok "gh succeeding: the stub gets no request" || bad "gh first" "$(stub_log api)"
[ "$(field fetch.via)" = gh ] && [ "$(field fetch.api)" = https://api.github.com ] && [ "$(field fetch.default_api)" = https://api.github.com ] \
  && ok "lock.json records via gh, and the API base gh uses" || bad "gh record" "$(field fetch)"
case "$LOCKED" in *" api="*) bad "gh's LOCK line" "$LOCKED" ;; *) ok "and its LOCK line has no api=: REVIEW_LOOP_GITHUB_API is the HTTPS way's, not gh's" ;; esac
lock --pr 9; cp "$RUN/requirement.md" "$WORK/gh-pr.md"; gh_pr_allow="$(field allow)"

echo "lock.sh without a gh that works: the same calls over HTTPS"
# A gh that fails as one that isn't signed in does, saying the token it was
# given, and a PATH with no gh at all: each PATH directory that holds one
# replaced by links to everything else in it.
mkdir -p "$WORK/failgh"
cat > "$WORK/failgh/gh" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$GH_LOG"
echo "gh: token ${GH_TOKEN:-none} rejected. To get started with GitHub CLI, please run:  gh auth login" >&2
exit 4
EOF
chmod +x "$WORK/failgh/gh"
FAILGH="$WORK/failgh:$PATH"
NOGH=""; i=0
old_ifs="$IFS"; IFS=:
for d in $PATH; do
  if [ -e "$d/gh" ]; then
    i=$((i + 1)); mkdir -p "$WORK/nogh/$i"
    ln -s "$d"/* "$WORK/nogh/$i/" 2>/dev/null; rm -f "$WORK/nogh/$i/gh"
    d="$WORK/nogh/$i"
  fi
  NOGH="${NOGH:+$NOGH:}$d"
done
IFS="$old_ifs"
PATH="$NOGH" command -v gh > /dev/null && bad "a PATH with no gh" "$(PATH="$NOGH" command -v gh)" \
  || ok "a PATH with no gh on it, for the tests that need one"
same_as_gh() {
  cmp -s "$WORK/gh-issue.md" "$RUN/requirement.md" && [ "$(field lock)" = "$gh_lock" ] \
    && ok "$1: requirement.md is byte for byte the gh path's, and so is the lock" || bad "$1: same bytes" "$(diff "$WORK/gh-issue.md" "$RUN/requirement.md")"
}
pages="/repos/acme/widgets/issues/7 auth=-
/repos/acme/widgets/issues/7/comments?per_page=100 auth=-
/repos/acme/widgets/issues/7/comments?per_page=100&page=2 auth=-
/repos/acme/widgets/issues/7/comments?per_page=100&page=3 auth=-"

mode api serve
PATH="$NOGH" lock --issue 7
[ "$RC" -eq 0 ] && [ "$(field source)" = script ] && ok "no gh on PATH: the lock succeeds, source=script" || bad "no gh" "rc=$RC $OUT"
[ "$(field fetch.via)" = https ] && [ "$(field fetch.api)" = "$API" ] && [ "$(field fetch.default_api)" = https://api.github.com ] \
  && ok "lock.json records via https, the base it used, and the host's default" || bad "https record" "$(field fetch)"
[ "$(stub_log api)" = "$pages" ] \
  && ok "the issue, then its comments at per_page=100, following Link rel=\"next\" over three pages" || bad "requests" "$(stub_log api)"
same_as_gh "no gh"
python3 - "$RUN/requirement.md" <<'PY' && ok "the three pages' comments are all stored, in order" || bad "comment order" "$(cat "$RUN/requirement.md")"
import sys
t = open(sys.argv[1], encoding="utf-8").read()
at = [t.find(s) for s in ("First comment, page one.", "Second comment, page two.", "Third comment, page three.")]
sys.exit(0 if -1 not in at and at == sorted(at) else 1)
PY
[ "$(field allow)" = '["tests/old_*.py", "ci/**"]' ] && ok "allow lines count from the body, not from a comment, as on the gh path" || bad "https allow" "$(field allow)"
printf '%s\n' "$OUT" | grep -qxF "lock.sh: fetched it over HTTPS from $API; gh: can't run gh: [Errno 2] No such file or directory: 'gh'" \
  && ok "lock.sh says it fetched over HTTPS, and why gh didn't" || bad "HTTPS line" "$OUT"
case "$LOCKED" in "LOCK "*" base="*" api=$API run=$RUN") ok "a base that isn't the host's default is on the LOCK line: api=<base>" ;; *) bad "LOCK api=" "$LOCKED" ;; esac

mode api serve; : > "$GH_LOG"
PATH="$FAILGH" lock --issue 7
[ "$RC" -eq 0 ] && [ "$(field source)" = script ] && [ "$(field fetch.via)" = https ] && [ "$(stub_log api)" = "$pages" ] \
  && ok "gh on PATH but exiting non-zero: the same, over HTTPS" || bad "failing gh" "rc=$RC $OUT $(stub_log api)"
same_as_gh "failing gh"
[ "$(cat "$GH_LOG")" = "api --hostname github.com repos/acme/widgets/issues/7" ] && ok "gh is asked once: after it fails, every call goes over HTTPS" || bad "gh once" "$(cat "$GH_LOG")"

mode api serve
PATH="$FAILGH" lock --pr 9
cmp -s "$WORK/gh-pr.md" "$RUN/requirement.md" && [ "$(field allow)" = "$gh_pr_allow" ] \
  && ok "--pr over HTTPS: the PR and each issue its body closes, byte for byte the gh path's, with the same allow lines" || bad "https PR" "$(diff "$WORK/gh-pr.md" "$RUN/requirement.md")"
[ "$(stub_log api)" = "$(printf '%s\n' /repos/acme/widgets/pulls/9 /repos/acme/widgets/issues/7 /repos/acme/other/issues/3 | sed 's/$/ auth=-/')" ] \
  && ok "and it asks for the PR, then each closed issue" || bad "PR requests" "$(stub_log api)"

echo "lock.sh over HTTPS: tokens"
# auths <name> — the distinct Authorization values stub <name> saw.
auths() { stub_log "$1" | sed 's/.* auth=//' | sort -u; }
mode api serve
PATH="$FAILGH" GH_TOKEN=tok-gh GITHUB_TOKEN=tok-github lock --issue 7
[ "$RC" -eq 0 ] && [ "$(auths api)" = "Bearer tok-gh" ] && [ "$(stub_log api | wc -l | tr -d ' ')" = 4 ] \
  && ok "GH_TOKEN set: every request carries Authorization: Bearer <GH_TOKEN>, which wins over GITHUB_TOKEN, as in gh" || bad "GH_TOKEN" "$(stub_log api)"
mode api serve
PATH="$FAILGH" GITHUB_TOKEN=tok-github lock --issue 7
[ "$RC" -eq 0 ] && [ "$(auths api)" = "Bearer tok-github" ] && ok "GITHUB_TOKEN alone: the same, with it" || bad "GITHUB_TOKEN" "$(stub_log api)"
mode api serve
PATH="$FAILGH" GH_ENTERPRISE_TOKEN=tok-ghe lock --issue 7
[ "$RC" -eq 0 ] && [ "$(auths api)" = "-" ] && ok "neither: no Authorization header, and the lock still succeeds; an enterprise token isn't github.com's" || bad "no token" "rc=$RC $(stub_log api)"

start_stub elsewhere; ELSEWHERE="localhost:$(cat "$WORK/elsewhere/port")"
mode api "redirect http://$ELSEWHERE"; mode elsewhere serve
PATH="$FAILGH" GH_TOKEN=tok-gh lock --issue 7
[ "$RC" -eq 0 ] && [ "$(auths api)" = "Bearer tok-gh" ] && [ "$(auths elsewhere)" = "-" ] \
  && [ "$(stub_log elsewhere | head -n 1)" = "/moved/repos/acme/widgets/issues/7 auth=-" ] \
  && ok "a redirect to another host: followed, without the Authorization header" || bad "redirect away" "rc=$RC api: $(stub_log api) elsewhere: $(stub_log elsewhere)"
same_as_gh "redirected"
mode api "redirect $API"
PATH="$FAILGH" GH_TOKEN=tok-gh lock --issue 7
[ "$RC" -eq 0 ] && [ "$(stub_log api | sed -n 2p)" = "/moved/repos/acme/widgets/issues/7 auth=Bearer tok-gh" ] \
  && ok "a redirect on the API's own origin keeps it" || bad "redirect home" "rc=$RC $(stub_log api)"

ghe=https://ghe.example.com/acme/widgets/issues/7
mode api serve
PATH="$FAILGH" GH_TOKEN=tok-gh GH_ENTERPRISE_TOKEN=tok-ghe GITHUB_ENTERPRISE_TOKEN=tok-ghe2 REVIEW_LOOP_GITHUB_API="$API/api/v3" lock --issue "$ghe"
[ "$RC" -eq 0 ] && [ "$(stub_log api | head -n 1)" = "/api/v3/repos/acme/widgets/issues/7 auth=Bearer tok-ghe" ] && [ "$(auths api)" = "Bearer tok-ghe" ] \
  && ok "another host: GH_ENTERPRISE_TOKEN, which wins over GITHUB_ENTERPRISE_TOKEN, not GH_TOKEN" || bad "GHE token" "rc=$RC $(stub_log api)"
grep -qx "api --hostname ghe.example.com repos/acme/widgets/issues/7" "$GH_LOG" && ok "after gh api --hostname <that host>" || bad "GHE gh" "$(cat "$GH_LOG")"
mode api serve
PATH="$FAILGH" GITHUB_ENTERPRISE_TOKEN=tok-ghe2 REVIEW_LOOP_GITHUB_API="$API/api/v3" lock --issue "$ghe"
[ "$RC" -eq 0 ] && [ "$(auths api)" = "Bearer tok-ghe2" ] && ok "GITHUB_ENTERPRISE_TOKEN alone: it" || bad "GITHUB_ENTERPRISE_TOKEN" "$(stub_log api)"
mode api serve
PATH="$FAILGH" GH_TOKEN=tok-gh GITHUB_TOKEN=tok-github REVIEW_LOOP_GITHUB_API="$API/api/v3" lock --issue "$ghe"
[ "$RC" -eq 0 ] && [ "$(auths api)" = "-" ] && ok "GH_TOKEN and GITHUB_TOKEN alone: no token to another host" || bad "GHE no token" "$(stub_log api)"

# A plain-http base on a host that isn't loopback, reached through an HTTP
# proxy from the environment: the stub, as the proxy.
mode api serve
PATH="$FAILGH" GH_TOKEN=tok-gh http_proxy="$API" HTTP_PROXY="$API" REVIEW_LOOP_GITHUB_API=http://api.example.invalid lock --issue 7
[ "$RC" -eq 0 ] && [ "$(stub_log api | head -n 1)" = "http://api.example.invalid/repos/acme/widgets/issues/7 auth=-" ] \
  && ok "the environment's proxy settings apply: the request goes through http_proxy" || bad "proxy" "rc=$RC $OUT $(stub_log api)"
[ "$(auths api)" = "-" ] && ok "and no token goes over plain http to a host that isn't loopback" || bad "http token" "$(stub_log api)"
case "$LOCKED" in *" api=http://api.example.invalid run="*) ok "and the LOCK line names that base" ;; *) bad "proxy LOCK" "$LOCKED" ;; esac

for bad_base in ftp://example.com "http://exa mple.com" "https://user@example.com" https:// "http://[::1"; do
  mode api serve
  PATH="$FAILGH" REVIEW_LOOP_GITHUB_API="$bad_base" try_lock --issue 7
  [ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=usage" ] && ok "REVIEW_LOOP_GITHUB_API=$bad_base → LOCK fail reason=usage" || bad "bad base $bad_base" "rc=$RC $OUT"
done
# hidden_base <base> <what the message says> — a base that holds the token,
# or a user and password: refused before anything is sent, and not shown.
hidden_base() {
  local before; before="$(ls "$REVIEW_LOOP_HOME"/*/ | sort)"
  mode api serve
  PATH="$FAILGH" GH_TOKEN=tok-secret-4271 REVIEW_LOOP_GITHUB_API="$1" try_lock --issue 7
  [ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=usage" ] && printf '%s' "$OUT" | grep -qF "REVIEW_LOOP_GITHUB_API $2" \
    && ! printf '%s' "$OUT" | grep -qF -e tok-se -e p4ss -e x-access && [ ! -s "$WORK/api/log" ] && [ "$(ls "$REVIEW_LOOP_HOME"/*/ | sort)" = "$before" ] \
    && ok "REVIEW_LOOP_GITHUB_API $2: LOCK fail reason=usage, the base not shown, nothing sent, no run" || bad "hidden base $1" "rc=$RC $OUT $(stub_log api)"
}
hidden_base "$API/tok-secret-4271" "holds a token from the environment"
hidden_base "http://x-access-token:tok-secret-4271@127.0.0.1:1/api/v3" "holds a token from the environment"
hidden_base "http://u:p4ss@127.0.0.1:1" "has a user or password in it"

echo "lock.sh with both ways failing"
# fails <name> <want in the message> [env…] — lock.sh --issue 404, or
# $FAILS_ISSUE, with a
# failing gh fails: fetch-failed, non-zero, one line before it that names
# both ways and the wanted text, no token, and no run. The token is
# tok-secret-4271 unless the env says otherwise; no part of it as short as
# tok-se may show, so a cut through it can't pass either.
fails() {
  local name="$1" want="$2" n="${FAILS_ISSUE:-404}" before; shift 2
  before="$(ls "$REVIEW_LOOP_HOME"/*/ | sort)"
  OUT="$(cd "$REPO" && PATH="$FAILGH" GH_TOKEN=tok-secret-4271 env "$@" bash "$SCRIPTS/lock.sh" --issue "$n" 2>&1)"; RC=$?
  LAST="$(printf '%s\n' "$OUT" | tail -n 1)"
  local msg; msg="$(printf '%s\n' "$OUT" | sed -n 1p)"
  [ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=fetch-failed" ] && [ "$(printf '%s\n' "$OUT" | wc -l | tr -d ' ')" = 2 ] \
    && case "$msg" in *"gh: gh api repos/acme/widgets/issues/$n failed: "*"gh auth login"*"HTTPS from "*"$want"*"--text-file"*) true ;; *) false ;; esac \
    && ok "$name: LOCK fail reason=fetch-failed, non-zero, one line naming both failures" || bad "$name" "rc=$RC $OUT"
  printf '%s' "$OUT" | grep -qF tok-se && bad "$name: the token" "$OUT" || ok "$name: the token isn't in what it prints, not even in part"
  [ "$(ls "$REVIEW_LOOP_HOME"/*/ | sort)" = "$before" ] && ok "$name: no run" || bad "$name: no run" "$(ls "$REVIEW_LOOP_HOME"/*/)"
}
mode api serve; fails "not found" "HTTP 404: Not Found"
mode api ratelimit; fails "rate-limited" "rate-limited (HTTP 403, until 2026-01-01T00:00:00Z): API rate limit exceeded"
mode api ratelimit429; fails "429" "rate-limited (HTTP 429): Too many requests"
mode api echo; fails "a server that repeats the token" "HTTP 401: Bad credentials: Bearer <token>"
mode api echo-long; fails "a long message that repeats it where the cut falls" "xxx Bearer <token>."
mode api echo; fails "a token ending in CR, as \$(cat file) leaves a CRLF file's" "HTTP 401: Bad credentials: Bearer <token>" \
  GH_TOKEN="$(printf 'tok-secret-4271\r')"
[ "$(auths api)" = "Bearer tok-secret-4271" ] && ok "and that token goes in the header trimmed" || bad "trimmed" "$(stub_log api)"
mode api serve; fails "a token holding a space" "HTTP 404: Not Found; GH_TOKEN wasn't sent: it holds a space or a control character." \
  GH_TOKEN="tok-secret 4271"
[ "$(auths api)" = "-" ] && ok "and that token isn't sent at all" || bad "not sent" "$(stub_log api)"
mode api badlink; FAILS_ISSUE=7 fails "a next page whose URL doesn't parse" "its next page's URL doesn't parse."
mode api deep; FAILS_ISSUE=7 fails "a page nested too deep" "isn't JSON, or nests too deep."
gone="$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
fails "nothing listening" "http://127.0.0.1:$gone: " REVIEW_LOOP_GITHUB_API="http://127.0.0.1:$gone"
mode api hang; start=$SECONDS
fails "a server that never answers" "no answer within"
[ $((SECONDS - start)) -le 30 ] && ok "and that one fails within 30 seconds, not a hang: $((SECONDS - start))s" || bad "hang" "$((SECONDS - start))s"
mode api serve

echo "lock.sh with a gh that's slow, never answers, or fails partway"
# A gh that never answers, as one that can sign in does on a server that
# doesn't; exec, so stopping it stops the sleep too.
mkdir -p "$WORK/slowgh" "$WORK/halfgh" "$WORK/tricklegh"
printf '#!/usr/bin/env bash\nprintf "%%s\\n" "$*" >> "$GH_LOG"\nexec sleep 60\n' > "$WORK/slowgh/gh"
# A gh that answers for the issue and fails on its comments.
cat > "$WORK/halfgh/gh" <<EOF
#!/usr/bin/env bash
case " \$* " in *" --paginate "*) printf '%s\n' "\$*" >> "\$GH_LOG"; echo "gh: HTTP 502: Bad Gateway" >&2; exit 1 ;; esac
exec "$WORK/bin/gh" "\$@"
EOF
# A gh that prints the comments in three parts, eight seconds apart: 16
# seconds in all, and never 12 without a word.
cat > "$WORK/tricklegh/gh" <<EOF
#!/usr/bin/env bash
case " \$* " in *" --paginate "*) ;; *) exec "$WORK/bin/gh" "\$@" ;; esac
out="\$("$WORK/bin/gh" "\$@")" || exit \$?
third=\$((\${#out} / 3))
printf '%s' "\${out:0:\$third}"; sleep 8
printf '%s' "\${out:\$third:\$third}"; sleep 8
printf '%s' "\${out:\$((2 * third))}"
EOF
chmod +x "$WORK/slowgh/gh" "$WORK/halfgh/gh" "$WORK/tricklegh/gh"
mode api serve; : > "$GH_LOG"; start=$SECONDS
PATH="$WORK/tricklegh:$PATH" lock --issue 7; took=$((SECONDS - start))
[ "$RC" -eq 0 ] && [ "$(field fetch.via)" = gh ] && [ ! -s "$WORK/api/log" ] && [ "$took" -ge 16 ] \
  && ok "gh still printing, page after page, for ${took}s in all: it isn't stopped, and the stub gets no request" || bad "slow but talking gh" "rc=$RC ${took}s $OUT $(stub_log api)"
same_as_gh "gh printing slowly"
mode api drip; start=$SECONDS
PATH="$FAILGH" lock --issue 7; took=$((SECONDS - start))
[ "$RC" -eq 0 ] && [ "$(field fetch.via)" = https ] && [ "$took" -ge 16 ] \
  && ok "a server still sending the issue, in parts, for ${took}s in all: HTTPS isn't cut off" || bad "drip" "rc=$RC ${took}s $OUT"
same_as_gh "a server sending slowly"
mode api serve; : > "$GH_LOG"; start=$SECONDS
PATH="$WORK/slowgh:$PATH" lock --issue 7; took=$((SECONDS - start))
[ "$RC" -eq 0 ] && [ "$(field fetch.via)" = https ] && [ "$(stub_log api)" = "$pages" ] && [ "$took" -lt 30 ] \
  && ok "gh never answering: it's stopped, and HTTPS stands in, in ${took}s" || bad "slow gh" "rc=$RC ${took}s $OUT $(stub_log api)"
same_as_gh "gh stopped"
printf '%s\n' "$OUT" | grep -qxF "lock.sh: fetched it over HTTPS from $API; gh: gh api repos/acme/widgets/issues/7 printed nothing for 12s, so it was stopped" \
  && [ "$(wc -l < "$GH_LOG" | tr -d ' ')" = 1 ] && ok "and lock.sh says so, and asks gh only once" || bad "slow gh line" "$OUT $(cat "$GH_LOG")"
mode api hang; before="$(ls "$REVIEW_LOOP_HOME"/*/ | sort)"; start=$SECONDS
PATH="$WORK/slowgh:$PATH" try_lock --issue 7; took=$((SECONDS - start))
[ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=fetch-failed" ] && [ "$took" -le 30 ] \
  && case "$OUT" in *"gh: gh api repos/acme/widgets/issues/7 printed nothing for 12s"*"HTTPS from $API: no answer within 10s"*) true ;; *) false ;; esac \
  && ok "gh and the server both silent: LOCK fail reason=fetch-failed, naming both, within 30 seconds in total: ${took}s" || bad "both silent" "rc=$RC ${took}s $OUT"
[ "$(ls "$REVIEW_LOOP_HOME"/*/ | sort)" = "$before" ] && ok "and no run" || bad "both silent: no run" "$(ls "$REVIEW_LOOP_HOME"/*/)"
# A host with three addresses that all drop packets: lock.sh in process, with
# each connect waiting out its timeout at three addresses in turn, as
# socket.create_connection does.
cat > "$WORK/addresses.py" <<'PY'
import socket, sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import review_loop as r


def connect(address, timeout=None, *args, **kwargs):
    for _ in range(3):
        time.sleep(timeout)
    raise socket.timeout("timed out")


socket.create_connection = connect
sys.exit(r.main(["lock"] + sys.argv[2:]))
PY
start=$SECONDS
OUT="$(cd "$REPO" && PATH="$WORK/slowgh:$PATH" REVIEW_LOOP_GITHUB_API=http://three.example.invalid python3 "$WORK/addresses.py" "$SCRIPTS" --issue 7 2>&1)"; RC=$?
took=$((SECONDS - start)); LAST="$(printf '%s\n' "$OUT" | tail -n 1)"
[ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=fetch-failed" ] && [ "$took" -le 30 ] \
  && case "$OUT" in *"printed nothing for 12s"*"HTTPS from http://three.example.invalid: no answer within 10s"*) true ;; *) false ;; esac \
  && ok "gh silent and a host of three silent addresses: fetch-failed within 30 seconds in total, 10s for HTTPS, not 10 an address: ${took}s" || bad "three addresses" "rc=$RC ${took}s $OUT"
mode api serve; : > "$GH_LOG"
PATH="$WORK/halfgh:$PATH" lock --issue 7
[ "$RC" -eq 0 ] && [ "$(field fetch.via)" = gh+https ] && [ "$(field fetch.api)" = "$API" ] \
  && [ "$(stub_log api)" = "$(printf '%s\n' "$pages" | sed 1d)" ] \
  && ok "gh failing partway: the issue through gh, the comments over HTTPS, recorded as via gh+https" || bad "partway" "rc=$RC $OUT $(field fetch) $(stub_log api)"
same_as_gh "gh failing partway"
printf '%s\n' "$OUT" | grep -qxF "lock.sh: fetched the rest, once gh failed partway, over HTTPS from $API; gh: gh api repos/acme/widgets/issues/7/comments failed: gh: HTTP 502: Bad Gateway" \
  && case "$LOCKED" in *" api=$API run="*) true ;; *) false ;; esac \
  && ok "and lock.sh says only the rest came over HTTPS, and LOCK carries the base it came from" || bad "partway line" "$OUT"
# A gh that answers for the issue and prints its comments nested too deep.
mkdir -p "$WORK/deepgh"
cat > "$WORK/deepgh/gh" <<EOF
#!/usr/bin/env bash
case " \$* " in *" --paginate "*) python3 -c 'import sys; sys.stdout.write("[" * 200000 + "]" * 200000)'; exit 0 ;; esac
exec "$WORK/bin/gh" "\$@"
EOF
chmod +x "$WORK/deepgh/gh"
mode api serve
PATH="$WORK/deepgh:$PATH" lock --issue 7
[ "$RC" -eq 0 ] && [ "$(field fetch.via)" = gh+https ] && printf '%s\n' "$OUT" | grep -qF "printed something that isn't JSON, or nests too deep" \
  && ok "gh printing JSON nested too deep: a reason gh failed, not a traceback, and HTTPS stands in" || bad "deep gh" "rc=$RC $OUT"
same_as_gh "gh nesting too deep"

echo "lock.sh over HTTPS: the record, and api= on every line that carries source="
new_repo "$WORK/api repo"
(cd "$REPO" && git remote add origin https://github.com/acme/widgets.git)
PATH="$FAILGH" GH_TOKEN=tok-secret-4271 lock --issue 7
case "$LOCKED" in "LOCK "*" api=$API run="*) ok "LOCK carries api=<base>" ;; *) bad "LOCK api=" "$LOCKED" ;; esac
grep -rqF tok-se "$RUN" && bad "the token on disk" "$(grep -rlF tok-se "$RUN")" || ok "the token is nowhere in the run: not in lock.json, requirement.md or state.json"
printf '%s' "$OUT" | grep -qF tok-se && bad "the token printed" "$OUT" || ok "nor in what lock.sh printed, gh's failure included"
mode api serve; : > "$GH_LOG"
echo "# change" >> "$REPO/calc.py"
PATH="$FAILGH" gate
case "$GATED" in "GATE pass round=1 "*" source=script api=$API prompt="*) ok "GATE pass carries api=<base>" ;; *) bad "GATE api=" "$GATED" ;; esac
grep -qF "## Requirement (issue acme/widgets#7, as lock.sh fetched it, from $API, not the host's usual API)" "$RUN/round-1/prompt.md" \
  && ok "and prompt.md tells the reviewer where the requirement came from" || bad "prompt api" "$(sed -n '/^## Requirement/p' "$RUN/round-1/prompt.md")"
report "Meets requirement"; PATH="$FAILGH" run verdict.sh
case "$LAST" in "REVIEW-LOOP PASS round=1 "*" source=script api=$API") ok "REVIEW-LOOP PASS carries api=<base>" ;; *) bad "PASS api=" "$LAST" ;; esac
PATH="$FAILGH" run verify.sh
case "$LAST" in "REVIEW-LOOP VERIFIED round=1 "*" source=script api=$API") ok "REVIEW-LOOP VERIFIED carries api=<base>" ;; *) bad "VERIFIED api=" "$LAST" ;; esac
[ ! -s "$WORK/api/log" ] && [ ! -s "$GH_LOG" ] && ok "gate.sh, verdict.sh and verify.sh fetch nothing: lock.sh is the only script on the network" \
  || bad "only lock.sh fetches" "$(stub_log api) $(cat "$GH_LOG")"
new_repo "$WORK/api checks repo"
(cd "$REPO" && git remote add origin https://github.com/acme/widgets.git)
mkdir -p "$REPO/.agents/review-loop" && printf 'ok: true\n' > "$REPO/.agents/review-loop/checks.txt" && commit_all "a check list"
mode api serve
PATH="$FAILGH" lock --issue 7
case "$LOCKED" in "LOCK "*" base="*" checks=1 protected=0 api=$API run=$RUN") ok "with a check list as well: LOCK … checks=1 api=<base> run=<dir>" ;; *) bad "LOCK checks api=" "$LOCKED" ;; esac
echo "# change" >> "$REPO/calc.py"
PATH="$FAILGH" gate
case "$GATED" in "GATE pass round=1 "*" source=script api=$API prompt="*) [ -f "$RUN/round-1/checks/ok.log" ] ;; *) false ;; esac \
  && ok "and GATE pass, after running the check, still carries api=<base>" || bad "GATE checks api=" "$OUT"
report "Meets requirement"; PATH="$FAILGH" run verdict.sh
case "$LAST" in "REVIEW-LOOP PASS round=1 "*" source=script api=$API") ok "and so does its PASS" ;; *) bad "PASS checks api=" "$LAST" ;; esac

# The default bases, which need TLS to a real host: lock.sh's own code, in
# process, with urllib's opener swapped for one that answers from the
# fixtures and records what it was asked and how it was built.
cat > "$WORK/inproc.py" <<'PY'
import http.client, io, json, os, sys, urllib.parse, urllib.request, urllib.response
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import review_loop as r

seen, built = [], []


class Opener:
    def open(self, req, timeout=None):
        u = urllib.parse.urlsplit(req.full_url)
        seen.append({"url": req.full_url, "auth": req.get_header("Authorization"), "timeout": timeout})
        path = u.path[len("/api/v3"):] if u.path.startswith("/api/v3/") else u.path
        with open(os.path.join(os.environ["GH_FIXTURES"], path.lstrip("/").replace("/", "_") + ".json")) as f:
            values = r.json_values(f.read())
        q = urllib.parse.parse_qs(u.query)
        page = int(q.get("page", ["1"])[0])
        headers = http.client.HTTPMessage()
        if page < len(values):
            q["page"] = [str(page + 1)]
            headers["Link"] = '<%s://%s%s?%s>; rel="next"' % (u.scheme, u.netloc, u.path, urllib.parse.urlencode(q, doseq=True))
        return urllib.response.addinfourl(io.BytesIO(json.dumps(values[page - 1]).encode()), headers, req.full_url, 200)


def build_opener(*handlers):
    built.append([type(h).__name__ for h in handlers])
    return Opener()


urllib.request.build_opener = build_opener
status = r.main(["lock"] + sys.argv[3:])
with open(sys.argv[2], "w") as f:
    json.dump({"seen": seen, "built": built}, f)
sys.exit(status)
PY
# inproc_lock [args…] — lock.sh's lock in process, as above, with a failing
# gh and no REVIEW_LOOP_GITHUB_API. Sets what try_lock does, and SEEN.
inproc_lock() {
  OUT="$(cd "$REPO" && env -u REVIEW_LOOP_GITHUB_API PATH="$FAILGH" python3 "$WORK/inproc.py" "$SCRIPTS" "$WORK/seen.json" "$@" 2>&1)"; RC=$?
  LAST="$(printf '%s\n' "$OUT" | tail -n 1)"; LOCKED="$LAST"; RUN="$(run_dir)"; [ -n "$RUN" ] || RUN="$WORK/no run"
  SEEN="$(python3 -c 'import json, sys; [print(s["url"], "auth=" + (s["auth"] or "-"), "timeout=%s" % s["timeout"]) for s in json.load(open(sys.argv[1]))["seen"]]' "$WORK/seen.json")"
}
git -C "$REPO" checkout -q -- .
GH_TOKEN=tok-gh inproc_lock --issue 7
[ "$RC" -eq 0 ] && [ "$SEEN" = "$(printf '%s\n' "$pages" | sed 's|^|https://api.github.com|; s|auth=-|auth=Bearer tok-gh timeout=10|')" ] \
  && ok "github.com's default base: https://api.github.com/<path>, with the token, and a timeout on every request" || bad "default base" "rc=$RC $OUT $SEEN"
[ "$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["built"])' "$WORK/seen.json")" = "[['Redirect']]" ] \
  && ok "the opener is build_opener's with only the redirect handler added: urllib's own proxy and TLS handling stay" || bad "opener" "$(cat "$WORK/seen.json")"
cmp -s "$WORK/gh-issue.md" "$RUN/requirement.md" && ok "the default base: requirement.md is byte for byte the gh path's" || bad "default bytes" "$(diff "$WORK/gh-issue.md" "$RUN/requirement.md")"
[ "$(field fetch.api)" = https://api.github.com ] && [ "$(field fetch.via)" = https ] && ok "lock.json records via https and the default base" || bad "default record" "$(field fetch)"
case "$LOCKED" in *" api="*) bad "default LOCK" "$LOCKED" ;; "LOCK "*) ok "with the default base, LOCK has no api=" ;; *) bad "default LOCK" "$LOCKED" ;; esac
echo "# change" >> "$REPO/calc.py"; gate
case "$GATED" in "GATE pass "*" source=script prompt="*) ok "nor GATE pass" ;; *) bad "default GATE" "$GATED" ;; esac
report "Meets requirement"; run verdict.sh
case "$LAST" in "REVIEW-LOOP PASS round=1 "*" source=script") ok "nor REVIEW-LOOP PASS" ;; *) bad "default PASS" "$LAST" ;; esac
git -C "$REPO" checkout -q -- .
GH_TOKEN=tok-gh GH_ENTERPRISE_TOKEN=tok-ghe inproc_lock --issue "$ghe"
[ "$RC" -eq 0 ] && [ "$(printf '%s\n' "$SEEN" | head -n 1)" = "https://ghe.example.com/api/v3/repos/acme/widgets/issues/7 auth=Bearer tok-ghe timeout=10" ] \
  && ok "another host's default base: https://<host>/api/v3/<path>, with the enterprise token" || bad "GHE default" "rc=$RC $OUT $SEEN"
[ "$(field fetch.api)" = https://ghe.example.com/api/v3 ] && case "$LOCKED" in *" api="*) false ;; *) true ;; esac \
  && ok "and that base is that host's default: no api=" || bad "GHE default record" "$(field fetch) $LOCKED"

echo "lock.sh --text-file"
printf 'Purpose: a zero divisor raises ValueError.\r\nreview-loop-allow: legacy/\nbytes: \377\n' > "$WORK/purpose.txt"
lock --text-file "$WORK/purpose.txt"
cmp -s "$WORK/purpose.txt" "$RUN/requirement.md" && ok "locks the file's bytes as they are" || bad "bytes" "$(od -c "$RUN/requirement.md" | head -3)"
[ "$(field source)" = agent ] && ok "records source=agent" || bad "source" "$(field source)"
[ "$(field allow)" = '["legacy/"]' ] && ok "takes review-loop-allow: lines from the file" || bad "allow" "$(field allow)"
printf '# A title\n\nhttps://example.com/i/1\n\nThe body.\nreview-loop-allow: from-body/\n\n## Comment by drive-by, 2026-01-01T00:00:00Z\n\nreview-loop-allow: tests/**\n' > "$WORK/fallback.md"
lock --text-file "$WORK/fallback.md"
[ "$(field allow)" = '["from-body/"]' ] \
  && ok "a file in lock.sh's own layout: allow lines under a ## Comment by heading don't count" || bad "fallback allow" "$(field allow)"
lock --issue 7; fetched="$(field allow)"; cp "$RUN/requirement.md" "$WORK/refetched.md"
lock --text-file "$WORK/refetched.md"
[ "$(field allow)" = "$fetched" ] && ok "an issue as lock.sh fetched it, locked as a file, allows what the fetch did" || bad "same allow" "$fetched / $(field allow)"
: > "$WORK/empty.txt"; try_lock --text-file "$WORK/empty.txt"
[ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=usage" ] && ok "an empty file → LOCK fail, nothing to review against" || bad "empty" "rc=$RC $OUT"
try_lock --issue 7 --text-file "$WORK/purpose.txt"
[ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=usage" ] && ok "two sources → LOCK fail reason=usage" || bad "two sources" "rc=$RC $OUT"

echo "lock.sh --base, --max-rounds"
first="$(git -C "$REPO" rev-parse HEAD)"
echo more >> "$REPO/calc.py"; commit_all second
lock --text-file "$WORK/purpose.txt" --base "${first:0:7}"
[ "$(field base)" = "$first" ] && ok "--base <short sha> is stored as the full sha" || bad "short base" "$(field base)"
lock --text-file "$WORK/purpose.txt" --base main~1
[ "$(field base)" = "$first" ] && ok "--base <revision> is stored as the commit's full sha" || bad "rev base" "$(field base)"
before="$(ls "$REVIEW_LOOP_HOME"/*/ | sort)"; cur="$(cat "$REVIEW_LOOP_HOME"/*/current)"
for rev in no-such-branch -x "$(git -C "$REPO" rev-parse HEAD^{tree})"; do
  try_lock --text-file "$WORK/purpose.txt" --base "$rev"
  [ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=bad-base" ] && ok "--base $rev → LOCK fail reason=bad-base" || bad "bad base $rev" "rc=$RC $OUT"
done
[ "$(ls "$REVIEW_LOOP_HOME"/*/ | sort)" = "$before" ] && [ "$(cat "$REVIEW_LOOP_HOME"/*/current)" = "$cur" ] \
  && ok "a base that doesn't resolve creates no run, and the current run stays" || bad "no run" "$(ls "$REVIEW_LOOP_HOME"/*/)"
try_lock --text-file "$WORK/purpose.txt" --max-rounds 0
[ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=usage" ] && ok "--max-rounds 0 → LOCK fail reason=usage" || bad "max-rounds 0" "rc=$RC $OUT"
lock --text-file "$WORK/purpose.txt" --max-rounds 3
[ "$(field max_rounds)" = 3 ] && ok "--max-rounds sets the limit" || bad "max-rounds" "$(field max_rounds)"
a="$(field lock)"; lock --text-file "$WORK/purpose.txt" --max-rounds 3
[ -n "$a" ] && [ "$(field lock)" = "$a" ] && ok "the same requirement, base and limit lock the same" || bad "same lock" "$a $(field lock)"
lock --text-file "$WORK/purpose.txt" --max-rounds 4
[ "$(field lock)" != "$a" ] && ok "the lock covers the round limit" || bad "lock and limit" "$(field lock)"
lock --text-file "$WORK/purpose.txt" --max-rounds 3 --base main~1
[ "$(field lock)" != "$a" ] && ok "the lock covers the base" || bad "lock and base" "$(field lock)"
printf 'Purpose: a zero divisor raises ValueError.\r\nreview-loop-allow: legacy/\nbytes: \376\n' > "$WORK/purpose2.txt"
lock --text-file "$WORK/purpose2.txt" --max-rounds 3
[ "$(field lock)" != "$a" ] && ok "the lock covers the requirement's bytes" || bad "lock and bytes" "$(field lock)"

echo "where the run lives"
f0="$(fp)"
lock
case "$RUN" in "$REVIEW_LOOP_HOME"/*) ok "REVIEW_LOOP_HOME holds the run" ;; *) bad "REVIEW_LOOP_HOME" "$RUN" ;; esac
case "$RUN/" in "$REPO"/*|"$(cd "$REPO" && cd "$(git rev-parse --git-dir)" && pwd)"/*) bad "outside the repo" "$RUN" ;; *) ok "the run is outside the working tree and .git/" ;; esac
[ "$(fp)" = "$f0" ] && ok "lock.sh leaves the fingerprint as it was" || bad "fingerprint" "$(fp)"
[ "$(cat "$(dirname "$RUN")/repo")" = "$(cd "$REPO" && git rev-parse --show-toplevel)" ] \
  && ok "the repo's directory names the repo it's for" || bad "repo file" "$(cat "$(dirname "$RUN")/repo")"
mkdir -p "$WORK/tmp dir"
run_default() { OUT="$(cd "$REPO" && env -u REVIEW_LOOP_HOME TMPDIR="$WORK/tmp dir" bash "$SCRIPTS/lock.sh" --text-file "$WORK/purpose.txt" 2>&1)"; RC=$?; }
run_default
case "$OUT" in *" run=$WORK/tmp dir/review-loop/"*) ok "unset, the root is \$TMPDIR/review-loop" ;; *) bad "default root" "$OUT" ;; esac
: > "$WORK/a-file"
for home in "$WORK/a-file/home" "$REPO/.review-loop" "$REPO/.git/review-loop"; do
  for s in lock.sh gate.sh verdict.sh; do
    args=(); [ "$s" = lock.sh ] && args=(--text-file "$WORK/purpose.txt")
    OUT="$(cd "$REPO" && REVIEW_LOOP_HOME="$home" bash "$SCRIPTS/$s" ${args[@]+"${args[@]}"} 2>&1)"; RC=$?
    [ "$RC" -ne 0 ] && [ "$(printf '%s\n' "$OUT" | wc -l | tr -d ' ')" = 1 ] && case "$OUT" in "REVIEW-LOOP ERROR reason=no-run-dir"*) true ;; *) false ;; esac \
      && ok "$s, root ${home#"$WORK"/} unusable → one line, REVIEW-LOOP ERROR reason=no-run-dir, non-zero" || bad "$s root $home" "rc=$RC $OUT"
  done
done
[ ! -e "$REPO/.review-loop" ] && [ ! -e "$REPO/.git/review-loop" ] && [ "$(fp)" = "$f0" ] \
  && ok "and it writes nothing in the working tree or .git/" || bad "wrote in the repo" "$(ls -a "$REPO" "$REPO/.git")"

echo "superseding an unfinished run"
lock; old="$RUN"
lock
[ "$(field supersedes)" = "$old" ] && ok "locking over a run with no terminal line records supersedes" || bad "supersedes" "$(field supersedes)"
[ -f "$old/lock.json" ] && [ -f "$old/requirement.md" ] && ok "the old run's files stay" || bad "old run" "$(ls "$old")"
printf '%s' "$OUT" | grep -qF "supersedes $old" && ok "lock.sh says which run it superseded" || bad "says" "$OUT"
gate
run verdict.sh
[ "$LAST" = "REVIEW-LOOP ERROR reason=no-report superseded=1" ] && ok "the new run's REVIEW-LOOP lines carry superseded=1" || bad "superseded=1" "$LAST"
run verify.sh
case "$LAST" in *" superseded=1") ok "verify.sh's too" ;; *) bad "verify superseded" "$LAST" ;; esac
report "Cannot determine — no runner"; run verdict.sh
[ "$LAST" = "REVIEW-LOOP BLOCKED round=1 reason=cannot-determine superseded=1" ] || bad "blocked" "$LAST"
lock
[ "$(field supersedes)" = "null" ] && ok "locking over a run that ended doesn't supersede it" || bad "after terminal" "$(field supersedes)"
run gate.sh
case "$LAST" in "GATE pass round=1 "*) ok "and the new run starts at round 1" ;; *) bad "new run" "$LAST" ;; esac

echo "allow lines, and where they came from"
new_repo "$WORK/allow repo"
(cd "$REPO" && git remote add origin https://github.com/acme/widgets.git)
printf 'def test_old():\n    pass\n' > "$REPO/tests/old_calc.py"; commit_all "an old test"
printf 'Retire the old test.\nreview-loop-allow: tests/old_*.py\n' > "$WORK/allow.txt"
# through <want source> <want lock.sh line> <want prompt line> — lock.sh's
# allow line, then a round that deletes tests/old_calc.py and passes, and
# the lines each script prints for it.
through() {
  printf '%s\n' "$OUT" | grep -qxF "$2" && ok "source=$1: lock.sh says where the allow line came from" || bad "lock.sh line, $1" "$OUT"
  rm "$REPO/tests/old_calc.py"
  gate
  case "$GATED" in "GATE pass round=1 tree="*" allowed=1 source=$1 prompt="*) ok "source=$1: GATE pass carries allowed=1 source=$1" ;; *) bad "GATE, $1" "$OUT" ;; esac
  printf '%s\n' "$OUT" | grep -qx 'allowed deleted-test tests/old_calc.py' || bad "allowed line, $1" "$OUT"
  P="$RUN/round-1/prompt.md"
  grep -qxF -- '- deleted-test `tests/old_calc.py`' "$P" && grep -qF "The lock's allow pathspecs: \`tests/old_*.py\`" "$P" && grep -qF "$3" "$P" \
    && ok "source=$1: prompt.md lists the allowed finding, and where its allow line came from" || bad "prompt, $1" "$(cat "$P")"
  report "Meets requirement"; run verdict.sh
  case "$LAST" in "REVIEW-LOOP PASS round=1 "*" allowed=1 source=$1") ok "source=$1: REVIEW-LOOP PASS carries allowed=1 source=$1" ;; *) bad "PASS, $1" "$LAST" ;; esac
  run verify.sh
  case "$LAST" in "REVIEW-LOOP VERIFIED round=1 "*" allowed=1 source=$1") ok "source=$1: REVIEW-LOOP VERIFIED carries allowed=1 source=$1" ;; *) bad "VERIFIED, $1" "$LAST" ;; esac
  git -C "$REPO" checkout -q -- .
}
lock --text-file "$WORK/allow.txt"
through agent "lock.sh: allows tests/old_*.py (review-loop-allow, from a file the implementer supplied: $WORK/allow.txt)" \
  "They came through the implementer: it wrote the file lock.sh locked, so they aren't from lock.sh's own fetch"
lock --issue 7
through script "lock.sh: allows tests/old_*.py (review-loop-allow, from issue acme/widgets#7 as lock.sh fetched it)" \
  "They came from issue acme/widgets#7, as lock.sh fetched it."

echo "a git on PATH that can't run"
new_repo "$WORK/badgit repo"
mkdir -p "$WORK/badgit"
printf '#!/bin/sh\necho "xcode-select: Failed to locate git" >&2\nexit 72\n' > "$WORK/badgit/git"; chmod +x "$WORK/badgit/git"
realgit="$(command -v git)"
in_sandbox() { (cd "$REPO" && PATH="$WORK/badgit:$PATH" "$@" 2>&1); }
# No git that runs at all: a copy of the scripts whose fallbacks don't exist,
# so a Mac's Command Line Tools or Xcode git doesn't step in.
cp -R "$SCRIPTS" "$WORK/nogit-scripts"
for f in review_loop.py fingerprint.sh; do
  sed -i.bak 's|/Library/Developer/CommandLineTools/usr/bin/git|/nonexistent/clt/git|; s|/Applications/Xcode.app/Contents/Developer/usr/bin/git|/nonexistent/xcode/git|' \
    "$WORK/nogit-scripts/$f" && rm "$WORK/nogit-scripts/$f.bak"
done
! grep -q "/Library/Developer\|/Applications/Xcode" "$WORK/nogit-scripts/review_loop.py" "$WORK/nogit-scripts/fingerprint.sh" \
  || bad "nogit copy" "a fallback path is left"
OUT="$(in_sandbox env REVIEW_LOOP_GIT="$WORK/badgit/git" bash "$WORK/nogit-scripts/lock.sh" --text-file "$WORK/purpose.txt")"; RC=$?
[ "$RC" -ne 0 ] && [ "$(printf '%s\n' "$OUT" | tail -n 1)" = "LOCK fail reason=no-git" ] \
  && ok "no git that runs → LOCK fail reason=no-git, not not-a-repo" || bad "no-git" "rc=$RC $OUT"
for s in gate.sh verdict.sh verify.sh; do
  OUT="$(in_sandbox env REVIEW_LOOP_GIT="$WORK/badgit/git" bash "$WORK/nogit-scripts/$s")"
  [ "$(printf '%s\n' "$OUT" | tail -n 1)" = "REVIEW-LOOP ERROR reason=no-git" ] && ok "and $s → REVIEW-LOOP ERROR reason=no-git" || bad "$s no-git" "$OUT"
done
echo "# change" >> "$REPO/calc.py"
OUT="$(in_sandbox env REVIEW_LOOP_GIT="$realgit" bash "$SCRIPTS/lock.sh" --text-file "$WORK/purpose.txt")"; RUN="$(printf '%s\n' "$OUT" | sed -n 's/^LOCK .* run=//p')"
OUT="$(in_sandbox env REVIEW_LOOP_GIT="$realgit" bash "$SCRIPTS/gate.sh")"
n_line="$(printf '%s\n' "$OUT" | tail -n 1)"
# The reviewer's side: the prompt's own fingerprint command, run where the
# git on PATH can't run and REVIEW_LOOP_GIT isn't set.
cmd="$(sed -n 's/^    \(.*fingerprint\.sh.*\)$/\1/p' "$RUN/round-1/prompt.md")"
case "$cmd" in "REVIEW_LOOP_GIT="*" bash "*) ok "the prompt's fingerprint command names the git the scripts use" ;; *) bad "prompt command" "$cmd" ;; esac
tree="$(in_sandbox env -u REVIEW_LOOP_GIT bash -c "$cmd")"
# And its report.sh command, the same way: the reply piped through
# test-first-code-review's report.sh, then in on stdin.
rcmd="$(sed -n "s/^    bash <test-first-code-review's report\.sh> <<'REVIEW_LOOP_REPORT' | \(.*\)\$/\1/p" "$RUN/round-1/prompt.md")"
case "$rcmd" in "REVIEW_LOOP_GIT="*" bash "*) ok "the prompt's report.sh command names the git the scripts use too" ;; *) bad "report command" "$rcmd" ;; esac
reply "Meets requirement" "$tree" | bash "$TFCR_REPORT" | in_sandbox env -u REVIEW_LOOP_GIT bash -c "$rcmd" >/dev/null
OUT="$(in_sandbox env REVIEW_LOOP_GIT="$realgit" bash "$SCRIPTS/verdict.sh")"
v_line="$(printf '%s\n' "$OUT" | tail -n 1)"
OUT="$(in_sandbox env REVIEW_LOOP_GIT="$realgit" bash "$SCRIPTS/verify.sh")"
case "$n_line|$v_line|$(printf '%s\n' "$OUT" | tail -n 1)" in "GATE pass round=1 "*"|REVIEW-LOOP PASS round=1 "*"|REVIEW-LOOP VERIFIED round=1 "*) ok "REVIEW_LOOP_GIT names one that runs: lock, gate, verdict and verify all work" ;; *) bad "REVIEW_LOOP_GIT run" "$n_line / $v_line / $OUT" ;; esac
python3 - "$SCRIPTS" "$WORK/badgit" "$realgit" <<'PY' && ok "with no REVIEW_LOOP_GIT, review_loop.py falls back to the first of GIT_FALLBACKS that runs" || bad "fallback" "git_path() didn't fall back"
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
os.environ["PATH"] = sys.argv[2] + os.pathsep + os.environ["PATH"]
os.environ.pop("REVIEW_LOOP_GIT", None)
import review_loop as r
assert r.GIT_FALLBACKS[0] == "/Library/Developer/CommandLineTools/usr/bin/git", r.GIT_FALLBACKS
r.GIT_FALLBACKS = ("/nonexistent/git", sys.argv[3])
assert r.git_path() == sys.argv[3], r.git_path()
PY

finish
