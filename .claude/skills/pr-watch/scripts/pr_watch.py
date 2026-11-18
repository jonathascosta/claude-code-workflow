#!/usr/bin/env python3
"""Watch the signed-in user's open pull requests and exit when something changes.

Works with GitHub.com through the `gh` CLI.

Usage:
  pr_watch.py <owner/repo> [--interval 15] [--hours 08:00-17:00]
  pr_watch.py <owner/repo> --once       one comparison, then exit (ignores --hours)
  pr_watch.py <owner/repo> --ack        the printed news was seen: move the baseline to it

Every --interval minutes it reads the user's open pull requests and compares
them with the baseline kept in ~/.claude/pr-watch/<owner>__<repo>.json. It
prints what changed and exits as soon as there is news from someone else:
  - a new review (approved, changes requested, commented);
  - a new inline or general comment by another person;
  - the review decision changed on the same head;
  - a check is failing that was not failing before;
  - a pull request was merged or closed by someone else.
The user's own comments and pushes are not news. A pull request the user merged
or closed themselves is reported as information (once, or on each run while
other news is unacknowledged), so the steps that follow a merge are not
forgotten. A pull request first seen with reviews, comments or
failing checks already on it reports them, so nothing that arrived while no
watcher was running is lost.

News is repeated on every run until it is acknowledged with --ack. --ack moves
the baseline to exactly what was last printed, never further: anything that
arrived after that report is still news on the next run.

Run it in the background: its exit is the signal to look at the pull request.
--hours is the window, in this machine's local time, Monday to Friday, in which
watching makes sense; it must not cross midnight. Outside it the script checks
once and exits; when the window closes it exits and says to resume on the next
working day. If the pull requests cannot be read (an expired login, no
network) it says so and exits at once, so the problem is seen. It always exits
with code 0 and a line saying why.
"""
import json
import re
import subprocess
import sys
import time as clock
from datetime import datetime, time
from pathlib import Path

STATE = Path.home() / ".claude" / "pr-watch"
FAILING = ("FAILURE", "ERROR", "TIMED_OUT", "CANCELLED", "STARTUP_FAILURE", "ACTION_REQUIRED")
REVIEWER_DECISIONS = ("APPROVED", "CHANGES_REQUESTED")
EMPTY = {"reviews": {}, "inline": {}, "general": {}, "failing": [], "decision": ""}


def gh(*args):
    try:
        result = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    except OSError as error:  # gh is not installed or cannot start
        raise RuntimeError(f"cannot run gh: {error}")
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip()[:300] or "gh failed")
    return result.stdout


def gh_rows(path, jq):
    """All pages of a list endpoint, one JSON object per output line."""
    out = gh("api", path, "--paginate", "--jq", f".[] | {jq} | tojson")
    return [json.loads(line) for line in out.split("\n") if line.strip()]


def snapshot(repo, viewer):
    pulls = json.loads(gh("pr", "list", "-R", repo, "--author", "@me", "--state", "open", "--limit", "50",
                          "--json", "number,title,reviewDecision,statusCheckRollup,url,headRefOid"))
    out = {}
    for pull in pulls:
        number = str(pull["number"])
        base = f"repos/{repo}"
        reviews = gh_rows(f"{base}/pulls/{number}/reviews", '{id, user: (.user.login // ""), state, at: .submitted_at}')
        inline = gh_rows(f"{base}/pulls/{number}/comments", '{id, user: (.user.login // ""), path, line, at: .created_at}')
        general = gh_rows(f"{base}/issues/{number}/comments", '{id, user: (.user.login // ""), at: .created_at}')

        def others(items):
            return [i for i in items if i["user"] and i["user"] != viewer and not i["user"].endswith("[bot]")]

        out[number] = {
            "title": pull["title"], "url": pull["url"], "head": pull["headRefOid"],
            "decision": pull["reviewDecision"] or "",
            "reviews": {str(r["id"]): f"{r['user']} {r['state']} at {r['at']}" for r in others(reviews)},
            "inline": {str(c["id"]): f"{c['user']} {c['path']}:{c['line']} at {c['at']}" for c in others(inline)},
            "general": {str(c["id"]): f"{c['user']} at {c['at']}" for c in others(general)},
            "failing": sorted({c.get("name") or c.get("context") or "?" for c in pull["statusCheckRollup"] or []
                               if (c.get("conclusion") or c.get("state")) in FAILING}),
        }
    return out


def changes(repo, viewer, old, new):
    """(news from other people, information about the user's own merges and closes)."""
    news, info = [], []
    for number, before in old.items():
        if number in new:
            continue
        state = json.loads(gh("pr", "view", number, "-R", repo, "--json", "state,mergedAt,mergedBy,closedAt"))
        if state["state"] == "MERGED":
            who = (state.get("mergedBy") or {}).get("login") or "?"
            when = state.get("mergedAt")
        else:
            who = gh("api", f"repos/{repo}/issues/{number}", "--jq", '.closed_by.login // "?"').strip()
            when = state.get("closedAt")
        line = f"#{number} {before['title']}: {state['state']} by {'you' if who == viewer else who} at {when}"
        (info if who == viewer else news).append(line)
    for number, after in new.items():
        first_seen = number not in old
        before = old.get(number) or dict(EMPTY, head=after["head"])
        head = f"#{number} {after['title']}"
        for key, label in (("reviews", "review"), ("inline", "inline comment"), ("general", "comment")):
            for item_id, text in after[key].items():
                if item_id not in before[key]:
                    news.append(f"{head}: new {label}, {text}")
        if not first_seen and after["decision"] != before["decision"]:
            # A push by the user resets the decision; that is their own action, not news.
            if after["head"] == before.get("head") or after["decision"] in REVIEWER_DECISIONS:
                news.append(f"{head}: review decision {before['decision'] or 'none'} -> {after['decision'] or 'none'}")
        newly_failing = [c for c in after["failing"] if c not in before["failing"]]
        if newly_failing:
            news.append(f"{head}: check failing, {', '.join(newly_failing)}")
    return news, info


def parse_window(window):
    match = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*", window)
    if not match:
        return None
    a, b, c, d = (int(g) for g in match.groups())
    if not (a < 24 and c < 24 and b < 60 and d < 60) or (a, b) >= (c, d):
        return None
    return time(a, b), time(c, d)


def in_window(window):
    now = datetime.now()
    return now.weekday() < 5 and window[0] <= now.time() < window[1]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    argv = sys.argv[1:]
    values = {"--interval": "15", "--hours": "08:00-17:00"}
    for name in list(values):
        if name in argv:
            position = argv.index(name)
            if position + 1 >= len(argv):
                print(__doc__)
                return
            values[name] = argv[position + 1]
            del argv[position : position + 2]
    flags = {a for a in argv if a.startswith("--")}
    args = [a for a in argv if not a.startswith("--")]
    window = parse_window(values["--hours"])
    if (len(args) != 1 or not re.fullmatch(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+", args[0]) or flags - {"--once", "--ack"}
            or not values["--interval"].isdigit() or window is None):
        print(__doc__)
        if window is None:
            print(f"--hours must look like 08:00-17:00, within one day: got {values['--hours']!r}")
        return
    repo, interval = args[0], max(1, int(values["--interval"]))
    once, ack = "--once" in flags, "--ack" in flags
    state_file = STATE / (repo.replace("/", "__") + ".json")
    stamp = lambda: datetime.now().strftime("%d/%m %H:%M")

    # State: the acknowledged baseline, and the snapshot that the last printed news was computed from.
    baseline, pending = None, None
    if state_file.exists():
        try:
            data = json.loads(state_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "baseline" in data:
                baseline, pending = data["baseline"], data.get("pending")
                if not isinstance(baseline, dict):
                    baseline = None
                if not isinstance(pending, dict):
                    pending = None
            elif isinstance(data, dict):
                baseline = data  # file written by an earlier version: a plain snapshot
        except (ValueError, OSError):
            print(f"{stamp()} the state file was unreadable and is ignored: {state_file}")

    def save(new_baseline, new_pending=None):
        try:
            STATE.mkdir(parents=True, exist_ok=True)
            state_file.write_text(json.dumps({"baseline": new_baseline, "pending": new_pending},
                                             indent=1, ensure_ascii=False), encoding="utf-8")
        except OSError as error:
            print(f"{stamp()} WARNING: could not save the watcher's state ({error}); the next run will repeat this report.")

    if ack:
        if pending is None:
            print(f"{stamp()} nothing to acknowledge: no news has been printed since the last acknowledgement.")
            return
        save(pending)
        print(f"{stamp()} acknowledged: the baseline is now what the last report showed. "
              "Anything that arrived after that report will be reported on the next run.")
        return

    while True:
        try:
            viewer = gh("api", "user", "--jq", ".login").strip()
            new = snapshot(repo, viewer)
            news, info = changes(repo, viewer, baseline if baseline is not None else {}, new)
        except (RuntimeError, ValueError, KeyError, TypeError, AttributeError) as error:
            # Exit at once: the exit is what gets this seen. Waiting would hide an expired login.
            print(f"{stamp()} could not read the pull requests, stopped: {error}")
            return

        if baseline is None and not news:
            print(f"{stamp()} baseline: {len(new)} open pull request(s) of {viewer} in {repo}")
            for number, pull in new.items():
                print(f"  #{number} {pull['title']} | decision {pull['decision'] or 'none'}")
        if info:
            print(f"{stamp()} FOR YOUR INFORMATION (your own action; the steps after a merge may be waiting):")
            for line in info:
                print("  " + line)
        if news:
            save(baseline if baseline is not None else {}, new)  # remember exactly what is being reported
            print(f"{stamp()} NEWS (repeated until acknowledged with --ack):")
            for line in news:
                print("  " + line)
            return
        save(new)  # nothing from other people: keep the baseline current
        baseline = new
        if info:
            return
        if once:
            print(f"{stamp()} no news on {len(new)} open pull request(s).")
            return
        if not new:
            print(f"{stamp()} no open pull requests left to watch.")
            return
        if not in_window(window):
            print(f"{stamp()} outside the watching hours ({values['--hours']}, Monday to Friday). "
                  "Stopped; resume on the next working day.")
            return
        clock.sleep(interval * 60)


if __name__ == "__main__":
    main()
