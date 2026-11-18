#!/usr/bin/env python3
"""Record how long each stage of a task takes, and report it.

One file per task, outside the repository:
    ~/.claude/worklog/<owner>__<repo>/<task>.jsonl

Usage:
  worklog.py start <task> <stage> [--note "..."] [--title "..."] [--story "<id> <title>"]
  worklog.py end   <task> [--note "..."]        park the task (end of day)
  worklog.py close <task> [--note "..."]        the task is finished
  worklog.py mark  <task> <label> [--note "..."]
  worklog.py open                               where each unfinished task is now
  worklog.py report [<task> ...] [--review-hours 08:00-15:00] [--all]
  worklog.py report --by-story [--columns "Development,Review,Deployment"] [--all]

Every recording command also takes --at <ISO time> (a time learned after the
fact) and --repo <owner/name> (when not run inside a clone with an `origin`).

`start` closes whatever stage is open for that task and opens the new one, so a
task is always in exactly one stage. `end` parks the task: nothing is counted
until the next `start`. `close` ends it for good. `mark` records an instant
(pr_opened, merged, review_clean, once_done). `--story` ties the task to its
story; give
it once, on the task's first `start`.

Stage names are free text, but these are the ones the reports group by:
  development, self_review, pre_pr_checks, team_review, fixes, waiting_user,
  waiting_merge, approval_<env>, deploy_<env>, tests_<env>, blocked
The stages that are a wait on someone else (team_review, waiting_user,
waiting_merge, approval_*, blocked) are reported apart from our own work.

`report --by-story` groups the tasks by story and shows, in calendar time, how
long each one spent in three phases: from the first start to the `pr_opened`
mark, from there to the `merged` mark, and from there to the last end.

`--review-hours` gives the reviewers' working window in this machine's local
time, Monday to Friday; `team_review` is then also shown counted inside that
window only. Times are stored in UTC and shown in local time. Events are kept
in time order whatever order they were recorded in.
"""
import json
import re
import subprocess
import sys
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

ROOT = Path.home() / ".claude" / "worklog"
WAITS = ("team_review", "waiting_user", "waiting_merge", "approval_", "blocked")
VALUE_OPTIONS = ("--note", "--title", "--at", "--story", "--repo", "--review-hours", "--columns")
FLAGS = ("--all", "--by-story")


def repo_dir(repo):
    if not repo:
        url = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
        match = re.search(r"[:/]([^/:]+)/([^/]+?)(?:\.git)?/?$", url)
        if not match or match.group(1) == "_git":
            sys.exit("Cannot tell which repository this is (no usable `origin` remote). Pass --repo <owner/name>.")
        repo = f"{match.group(1)}/{match.group(2)}"
    if not re.fullmatch(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+", repo) or ".." in repo:
        sys.exit("--repo must look like owner/name")
    return ROOT / repo.replace("/", "__")


def parse_time(text):
    text = text.strip().replace("Z", "+00:00")
    if not re.match(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}", text):
        raise ValueError("a date and a time are both required")
    # Python before 3.11 only accepts 3 or 6 fractional digits.
    text = re.sub(r"\.(\d+)", lambda m: "." + (m.group(1) + "000000")[:6], text, count=1)
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.astimezone()
    return moment.astimezone(timezone.utc)


def load(path):
    if not path.exists():
        return []
    events = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
            parse_time(event["ts"])
            if event["event"] not in ("start", "end", "close", "mark"):
                raise ValueError("unknown event")
            if event["event"] == "start" and not event.get("stage") or event["event"] == "mark" and not event.get("label"):
                raise ValueError("incomplete event")
            events.append(event)
        except (ValueError, KeyError, TypeError):
            print(f"WARNING: {path.name} line {number} is unreadable and was skipped.", file=sys.stderr)
    return sorted(events, key=lambda e: parse_time(e["ts"]))  # stable: equal times keep file order


def append(path, event):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")


def last_cycle(events):
    """The events after the last `close` that is followed by more work."""
    closes = [i for i, e in enumerate(events) if e["event"] == "close"]
    for index in reversed(closes):
        if any(e["event"] == "start" for e in events[index + 1:]):
            return events[index + 1:]
    return events


def spans(events, until):
    """[(stage, start, end, note, still_open)] from the start/end/close events."""
    out, current = [], None
    for event in events:
        moment = parse_time(event["ts"])
        if event["event"] in ("start", "end", "close") and current:
            out.append((current[0], current[1], moment, current[2], False))
            current = None
        if event["event"] == "start":
            current = (event["stage"], moment, event.get("note", ""))
    if current:
        out.append((current[0], current[1], until, current[2], True))
    return out


def status_of(events):
    """'open', 'parked' or 'closed', from the last start/end/close event."""
    for event in reversed(events):
        if event["event"] == "start":
            return "open"
        if event["event"] == "end":
            return "parked"
        if event["event"] == "close":
            return "closed"
    return "closed"


def fmt(delta):
    minutes = int(delta.total_seconds() // 60)
    sign, minutes = ("-" if minutes < 0 else ""), abs(minutes)
    days, rest = divmod(minutes, 1440)
    hours, mins = divmod(rest, 60)
    return sign + (f"{days}d " if days else "") + f"{hours}h{mins:02d}"


def parse_window(window):
    match = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*", window)
    if not match:
        sys.exit("--review-hours must look like 08:00-15:00")
    a, b, c, d = (int(g) for g in match.groups())
    if not (a < 24 and c < 24 and b < 60 and d < 60) or (a, b) >= (c, d):
        sys.exit("--review-hours must be a window within one day, like 08:00-15:00")
    return time(a, b), time(c, d)


def inside_window(start, end, window):
    """Time between start and end that falls inside the weekday window (local time)."""
    first, last = window
    start, end, total = start.astimezone(), end.astimezone(), timedelta()
    day = start.date()
    while day <= end.date():
        if day.weekday() < 5:
            lo = max(start, datetime.combine(day, first).astimezone())
            hi = min(end, datetime.combine(day, last).astimezone())
            if hi > lo:
                total += hi - lo
        day += timedelta(days=1)
    return total


def phase_times(events, until):
    """(development, review, deployment, total, own work) for the task's latest cycle."""
    events = last_cycle(events)
    rows = spans(events, until)
    if not rows:
        return None
    first = rows[0][1]
    end = until if rows[-1][4] else rows[-1][2]
    marks = {}
    for event in events:
        if event["event"] == "mark":
            marks.setdefault(event["label"], parse_time(event["ts"]))
    opened = marks.get("pr_opened") or next((r[1] for r in rows if r[0] == "team_review"), None)
    merged = marks.get("merged")
    if merged is None and opened is not None:
        # Only an approval gate proves the merge happened: deploys and tests also run before it.
        merged = next((r[1] for r in rows if r[1] >= opened and r[0].startswith("approval_")), None)
    if merged is not None and opened is None:
        opened = merged  # merged without a recorded pull request: no review phase
    development = (opened or end) - first
    review = ((merged or end) - opened) if opened else None
    deployment = (end - merged) if merged else None
    own = sum((r[2] - r[1] for r in rows if not r[0].startswith(WAITS)), timedelta())
    return development, review, deployment, end - first, own


def story_of(events):
    text = next((e["story"] for e in events if e.get("story")), "")
    return (text.split()[0] if text else "(no story recorded)"), text


def by_story(paths, columns, until):
    stories, titles = {}, {}
    for path in paths:
        events = load(path)
        times = phase_times(events, until)
        if not times:
            continue
        key, text = story_of(events)
        titles[key] = text or key
        title = next((e["title"] for e in reversed(events) if e.get("title")), "")
        stories.setdefault(key, []).append((path.stem, title, times))
    cell = lambda value: fmt(value) if value is not None else "-"
    for key, tasks in stories.items():
        print()
        print(f"## Story {titles[key]}")
        print()
        print(f"| Task | {columns[0]} | {columns[1]} | {columns[2]} | Total | Of which our work |")
        print("|---|---|---|---|---|---|")
        sums = [timedelta()] * 5
        for task, title, times in tasks:
            print(f"| {task} {title} | " + " | ".join(cell(t) for t in times) + " |")
            sums = [a + (b or timedelta()) for a, b in zip(sums, times)]
        print("| **Sum of the tasks** | " + " | ".join(f"**{fmt(t)}**" for t in sums) + " |")


def report(paths, window, until):
    for path in paths:
        events = load(path)
        if not events:
            print(f"\n{path.stem}: no log found.")
            continue
        title = next((e["title"] for e in reversed(events) if e.get("title")), "")
        rows = spans(events, until)
        print(f"\n## {path.stem} {title}".rstrip())
        print("\n| Stage | Start | End | Duration | Note |\n|---|---|---|---|---|")
        totals = {}
        for stage, start, end, note, still_open in rows:
            shown_end = "(open)" if still_open else end.astimezone().strftime("%d/%m %H:%M")
            duration = fmt(end - start)
            if window and stage == "team_review":
                duration += f" ({fmt(inside_window(start, end, window))} in reviewers' hours)"
            print(f"| {stage} | {start.astimezone().strftime('%d/%m %H:%M')} | {shown_end} | {duration} | {note} |")
            totals[stage] = totals.get(stage, timedelta()) + (end - start)
        marks = [e for e in events if e["event"] == "mark"]
        if marks:
            print("\nMarks: " + "; ".join(
                f"{e['label']} {parse_time(e['ts']).astimezone().strftime('%d/%m %H:%M')}"
                + (f" ({e['note']})" if e.get("note") else "") for e in marks))
        own = sum((d for s, d in totals.items() if not s.startswith(WAITS)), timedelta())
        waiting = sum((d for s, d in totals.items() if s.startswith(WAITS)), timedelta())
        print("\n| Total by stage | Time |\n|---|---|")
        for stage, duration in sorted(totals.items(), key=lambda item: -item[1]):
            print(f"| {stage} | {fmt(duration)} |")
        print(f"| **our work** | **{fmt(own)}** |\n| **waiting on others** | **{fmt(waiting)}** |")
        if rows:
            print(f"| **first start to last end** | **{fmt(rows[-1][2] - rows[0][1])}** |")
        print(f"\nStatus: {status_of(events)}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    argv = sys.argv[1:]
    options = {}
    for name in VALUE_OPTIONS:
        if name in argv:
            position = argv.index(name)
            if position + 1 >= len(argv) or argv[position + 1].startswith("--"):
                sys.exit(f"{name} needs a value")
            options[name] = argv[position + 1]
            del argv[position : position + 2]
    flags = {a for a in argv if a.startswith("--")}
    argv = [a for a in argv if not a.startswith("--")]
    if flags - set(FLAGS) or not argv or argv[0] not in ("start", "end", "close", "mark", "report", "open"):
        sys.exit(__doc__)
    command = argv[0]
    folder = repo_dir(options.get("--repo"))
    try:
        moment = parse_time(options["--at"]) if "--at" in options else datetime.now(timezone.utc)
    except ValueError:
        sys.exit("--at must be a full date and time, like 2026-01-31T14:05:00 or 2026-01-31T14:05:00Z")

    if command == "report":
        named = [folder / f"{task}.jsonl" for task in argv[1:]]
        paths = named or sorted(folder.glob("*.jsonl"))
        if not paths:
            print(f"No task logs under {folder}")
            return
        if "--by-story" in flags:
            columns = options.get("--columns", "Development,Review,Deployment").split(",")
            if len(columns) != 3:
                sys.exit("--columns needs exactly three names separated by commas")
            by_story(paths, columns, moment)
            return
        if not named and "--all" not in flags:
            live = [p for p in paths if status_of(load(p)) != "closed"]
            paths = live or sorted(paths, key=lambda p: p.stat().st_mtime)[-5:]
        window = parse_window(options["--review-hours"]) if "--review-hours" in options else None
        report(paths, window, moment)
        return

    if command == "open":
        for path in sorted(folder.glob("*.jsonl")):
            events = load(path)
            state = status_of(events)
            if state == "closed":
                continue
            rows = spans(events, moment)
            if not rows:
                continue
            stage, start, end = rows[-1][0], rows[-1][1], rows[-1][2]
            note = f" | {rows[-1][3]}" if rows[-1][3] else ""
            if state == "open":
                print(f"{path.stem}: {stage} since {start.astimezone().strftime('%d/%m %H:%M')} ({fmt(moment - start)}){note}")
            else:
                print(f"{path.stem}: PARKED since {end.astimezone().strftime('%d/%m %H:%M')}, last stage {stage}{note}")
        return

    expected = 3 if command in ("start", "mark") else 2
    if len(argv) != expected:
        sys.exit(__doc__)
    task = argv[1]
    if not re.fullmatch(r"[A-Za-z0-9._-]+", task):
        sys.exit("a task id may only contain letters, digits, dots, dashes and underscores")
    path = folder / f"{task}.jsonl"
    existing = load(path)
    if command in ("end", "close", "mark") and not existing:
        sys.exit(f"NOT RECORDED. No log exists for task {task}; check the id.")
    if command == "end" and status_of(existing) != "open":
        sys.exit(f"NOT RECORDED. Task {task} has no open stage to park (it is {status_of(existing)}).")
    if moment > datetime.now(timezone.utc) + timedelta(minutes=5):
        sys.exit("NOT RECORDED. --at is in the future.")
    event = {"ts": moment.isoformat(timespec="seconds"), "event": command}
    if command == "start":
        event["stage"] = argv[2]
    if command == "mark":
        event["label"] = argv[2]
    for name, key in (("--note", "note"), ("--title", "title"), ("--story", "story")):
        if name in options:
            event[key] = options[name]
    append(path, event)
    what = argv[2] if len(argv) > 2 else ""
    print(f"{task}: {command} {what}".rstrip() + f" at {moment.astimezone().strftime('%d/%m %H:%M')}")
    later = [e for e in existing if parse_time(e["ts"]) > moment]
    if later:
        print(f"NOTE: {len(later)} event(s) already recorded for this task are later than this one; "
              "it was placed in time order. Check `report` to see that the stages still make sense.")


if __name__ == "__main__":
    main()
