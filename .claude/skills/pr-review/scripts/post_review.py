#!/usr/bin/env python3
"""Post proposed review comments to a GitHub PR as ONE review (event COMMENT).

Each PR under review has its own review file, so several reviews can be open
at the same time without their comment numbers mixing:

    ~/.claude/pr-reviews/<owner>__<repo>/pr<number>.json

    {
      "pr_url": "https://github.com/<owner>/<repo>/pull/<number>",
      "head": "<head sha the review was made against>",
      "comments": [
        {"id": 1, "path": "src/x.py", "line": 42, "body": "...", "status": "proposed"}
      ]
    }

A comment's id is permanent inside its file: it is never renumbered or reused.
status is "proposed", "posted" or "dropped". "line" is the line number in the
PR head version of the file; an optional "start_line" makes it multi-line.

Usage:
  post_review.py <review.json>                    dry run of every proposed comment
  post_review.py <review.json> --only 1,2,4       dry run of those ids
  post_review.py <review.json> --only 1,2,4 --post    validate, then send
  post_review.py <review.json> --all --post       send every proposed comment
  post_review.py --status                         open reviews and their pending ids

Works with GitHub.com through the `gh` CLI. --post always needs --only or
--all, so comments left in the file from an earlier round are never sent by
accident.

The PR is read from the file, never from the command line, so the comments of
one PR cannot be sent to another. Nothing is posted when:
  - an id in --only does not exist or is not "proposed" (already posted or dropped);
  - the PR head moved since the review (lines may have shifted): re-check them,
    update "head" in the file, or pass --allow-new-head;
  - a line is outside the diff (GitHub can only anchor added or context lines);
  - GitHub returned no patch for the file (too large, binary), unless --force.
After posting, the file is updated: those comments become "posted" with the
review link, so a second run cannot post them twice.
"""
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REVIEWS_DIR = Path.home() / ".claude" / "pr-reviews"
FLAGS = {"--post", "--all", "--force", "--allow-new-head", "--status", "--only"}


def gh(*args, stdin=None):
    result = subprocess.run(
        ["gh", *args], input=stdin, capture_output=True, text=True, encoding="utf-8"
    )
    if result.returncode != 0:
        sys.exit(f"gh {' '.join(args[:2])} failed: {result.stderr.strip()}")
    return result.stdout


def parse_pr_url(url):
    match = re.match(r"https://github\.com/([^/]+/[^/]+)/pull/(\d+)", str(url))
    if not match:
        sys.exit(f"not a GitHub PR url: {url}")
    return match.group(1), match.group(2)


def load_review(path):
    with open(path, encoding="utf-8-sig") as handle:  # tolerate a byte-order mark
        review = json.load(handle)
    if not isinstance(review, dict):
        sys.exit(f"{path}: must be a JSON object")
    comments = review.get("comments")
    if not isinstance(comments, list) or "pr_url" not in review or not all(isinstance(c, dict) for c in comments):
        sys.exit(f"{path}: needs pr_url and a comments list")
    ids = [c.get("id") for c in comments]
    if any(not isinstance(i, int) for i in ids) or len(set(ids)) != len(ids):
        sys.exit(f"{path}: every comment needs a unique integer id")
    return review


def right_side_lines(patch):
    """Line numbers of the new file that appear in the patch (added or context)."""
    lines, current = set(), None
    for row in patch.split("\n"):  # not splitlines(): a form feed inside a line is not a line break
        hunk = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", row)
        if hunk:
            current = int(hunk.group(1))
        elif current is None or row.startswith("\\"):
            continue
        elif row.startswith("-"):
            continue
        else:  # "+" or " " (an empty row is an empty context line)
            lines.add(current)
            current += 1
    return lines


def show_status():
    files = sorted(REVIEWS_DIR.glob("*/pr*.json"))
    if not files:
        print(f"No review files under {REVIEWS_DIR}")
        return
    for path in files:
        try:
            review = load_review(path)
            repo, number = parse_pr_url(review["pr_url"])
        except (SystemExit, ValueError, OSError, KeyError, TypeError) as problem:  # one bad file must not hide the others
            print(f"SKIPPED {path}: {problem}")
            continue
        by_status = {}
        for comment in review["comments"]:
            by_status.setdefault(str(comment.get("status") or "proposed"), []).append(comment["id"])
        pending = by_status.get("proposed", [])
        summary = ", ".join(f"{len(v)} {k}" for k, v in sorted(by_status.items())) or "no comments"
        print(f"{repo}#{number}  head {str(review.get('head', ''))[:9]}  {summary}")
        for comment in review["comments"]:
            if comment["id"] in pending:
                first = (str(comment.get("body") or "").strip().split("\n") or [""])[0][:90]
                print(f"   [{number}-{comment['id']}] {comment.get('path')}:{comment.get('line')}  {first}")
        print(f"   {path}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    argv = sys.argv[1:]
    only = None
    if "--only" in argv:
        position = argv.index("--only")
        if position + 1 >= len(argv) or not re.fullmatch(r"\d+(,\d+)*", argv[position + 1]):
            sys.exit("--only needs ids such as 1,2,4")
        only = list(dict.fromkeys(int(n) for n in argv[position + 1].split(",")))  # no duplicates
        del argv[position : position + 2]
    flags = {a for a in argv if a.startswith("--")}
    args = [a for a in argv if not a.startswith("--")]
    if flags - FLAGS:
        sys.exit(__doc__)
    if "--status" in flags:
        show_status()
        return
    if len(args) != 1:
        sys.exit(__doc__)

    review_path = Path(args[0])
    review = load_review(review_path)
    repo, number = parse_pr_url(review["pr_url"])
    by_id = {c["id"]: c for c in review["comments"]}

    if only is None:
        if "--post" in flags and "--all" not in flags:
            sys.exit("NOT POSTED. With --post, name the comments with --only 1,2,4, "
                     "or pass --all to post every proposed comment in the file.")
        chosen = [c for c in review["comments"] if c.get("status", "proposed") == "proposed"]
    else:
        wrong = [
            f"{number}-{i}: " + ("no such comment" if i not in by_id else f"is {by_id[i].get('status')}")
            for i in only
            if i not in by_id or by_id[i].get("status", "proposed") != "proposed"
        ]
        if wrong:
            sys.exit("NOT POSTED. " + "; ".join(wrong))
        chosen = [by_id[i] for i in only]
    if not chosen:
        sys.exit(f"{repo}#{number}: no proposed comments to post")

    head = gh("api", f"repos/{repo}/pulls/{number}", "--jq", ".head.sha").strip()
    reviewed = str(review.get("head") or "")
    if not reviewed and "--allow-new-head" not in flags:
        sys.exit("NOT POSTED. The review file has no \"head\": the commit the comments were written against. "
                 "Add it, or pass --allow-new-head.")
    if reviewed != head and "--allow-new-head" not in flags:
        sys.exit(
            f"NOT POSTED. {repo}#{number} moved from {reviewed[:9]} to {head[:9]} since the review; "
            "re-check the lines, then update \"head\" in the file or pass --allow-new-head."
        )

    patches = {}
    listing = gh(
        "api", f"repos/{repo}/pulls/{number}/files", "--paginate",
        "--jq", ".[] | {filename, patch} | tojson",
    )
    for row in listing.split("\n"):
        if row.strip():
            item = json.loads(row)
            patches[item["filename"]] = item.get("patch")

    problems, payload = [], []
    for comment in chosen:
        path, line, body = comment.get("path"), comment.get("line"), str(comment.get("body") or "")
        label = f"[{number}-{comment['id']}] {path}:{line}"
        if not path or not isinstance(line, int) or not body.strip():
            problems.append(f"{label}: needs path, integer line and a body")
            continue
        if path not in patches:
            problems.append(f"{label}: file is not part of the PR")
            continue
        entry = {"path": path, "line": line, "side": "RIGHT", "body": body}
        wanted = [line]
        if "start_line" in comment:
            entry["start_line"], entry["start_side"] = comment["start_line"], "RIGHT"
            wanted.append(comment["start_line"])
        patch = patches[path]
        if patch is None:
            if "--force" not in flags:
                problems.append(f"{label}: GitHub returned no patch, cannot check (use --force)")
                continue
        else:
            valid = right_side_lines(patch)
            outside = [n for n in wanted if n not in valid]
            if outside:
                near = sorted(valid, key=lambda n: abs(n - line))[:1]
                hint = f"; nearest anchorable line is {near[0]}" if near else ""
                problems.append(f"{label}: line {outside[0]} is outside the diff{hint}")
                continue
        payload.append(entry)
        print(f"OK {label}\n   {body.splitlines()[0][:110]}")

    if problems:
        print("\nNOT POSTED. Fix these first:")
        for problem in problems:
            print("  " + problem)
        sys.exit(1)

    print(f"\n{len(payload)} comment(s) valid against head {head[:9]} of {repo}#{number}.")
    if "--post" not in flags:
        print("Dry run: nothing was posted. Add --post to send.")
        return
    body = {"commit_id": head, "event": "COMMENT", "comments": payload}
    response = json.loads(
        gh("api", f"repos/{repo}/pulls/{number}/reviews", "--method", "POST",
           "--input", "-", stdin=json.dumps(body))
    )
    print(f"Posted review {response.get('id')}: {response.get('html_url')}")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for comment in chosen:
        comment.update(status="posted", review_url=response.get("html_url"), posted_at=now)
    try:
        with open(review_path, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(review, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        print(f"Marked as posted in {review_path}")
    except OSError as problem:
        ids = ", ".join(str(c["id"]) for c in chosen)
        print(f"WARNING: the review WAS posted, but {review_path} could not be updated ({problem}). "
              f"Set status to \"posted\" for ids {ids} by hand before running again, or they will be posted twice.")


if __name__ == "__main__":
    main()
