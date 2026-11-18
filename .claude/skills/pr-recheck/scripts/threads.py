#!/usr/bin/env python3
"""List the review threads of a GitHub PR, resolve the verified ones, reply in them.

Works with GitHub.com through the `gh` CLI.

Usage:
  threads.py list <pr-url> [--open] [--mine]
  threads.py resolve <pr-url> t1,t3 [--count N] [--others]            dry run
  threads.py resolve <pr-url> t1,t3 [--count N] [--others] --apply    resolves them
  threads.py reply <pr-url> <replies.json>                dry run
  threads.py reply <pr-url> <replies.json> --apply        posts the replies

A thread is named <PR number>-t<n>, where n is its position in creation order
(t1 is the oldest). New threads are added at the end, so a name normally stays
valid; it shifts only if an earlier thread is deleted. `resolve --count N`
(N = the number of threads `list` printed) refuses when the number of threads
has changed since, and `reply` checks each thread's first line. `--open` lists only unresolved threads, `--mine`
only threads started by the signed-in user.

`resolve` never guesses: an unknown name stops everything, and the first line
of each thread is printed so the caller can see what is being resolved. By
default it refuses threads started by someone else; pass --others when the
user asked for those to be resolved too. Resolving can be undone on GitHub.

`reply` posts one reply per thread, from a file:
    [{"thread": "t3", "first_line": "<start of the thread's first comment>", "body": "Agreed, fixed in abc1234."}]
`first_line` is required with --apply: the reply is refused unless the
thread's first comment starts with it, which protects against the names having
shifted since the replies were written. Each reply is posted once: after
posting, the entry is marked in the file and a second run skips it.
"""
import json
import os
import re
import subprocess
import sys

QUERY = """
query($owner: String!, $name: String!, $number: Int!) {
  viewer { login }
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) {
      headRefOid
      reviewThreads(first: 100) {
        pageInfo { hasNextPage }
        nodes {
          id isResolved isOutdated path line originalLine
          first: comments(first: 1) { totalCount nodes { databaseId author { login } body } }
          last: comments(last: 1) { nodes { author { login } body } }
        }
      }
    }
  }
}
"""
RESOLVE = """
mutation($id: ID!) {
  resolveReviewThread(input: {threadId: $id}) { thread { isResolved } }
}
"""


def gh(*args, stdin=None):
    result = subprocess.run(["gh", *args], input=stdin, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        sys.exit(f"gh {' '.join(args[:2])} failed: {result.stderr.strip()}")
    return result.stdout


def one_line(text, width):
    return " ".join(str(text).split())[:width]


def load(url):
    match = re.match(r"https://github\.com/([^/]+)/([^/]+)/pull/(\d+)", url)
    if not match:
        sys.exit(f"not a GitHub.com PR url: {url}")
    owner, name, number = match.group(1), match.group(2), int(match.group(3))
    data = json.loads(
        gh("api", "graphql", "-f", f"query={QUERY}", "-f", f"owner={owner}",
           "-f", f"name={name}", "-F", f"number={number}")
    )["data"]
    pull = data["repository"]["pullRequest"]
    threads = pull["reviewThreads"]
    if threads["pageInfo"]["hasNextPage"]:
        print("WARNING: more than 100 threads; only the first 100 can be listed or changed.")
    return f"{owner}/{name}", number, data["viewer"]["login"], pull["headRefOid"], threads["nodes"]


def author_of(thread):
    return ((thread["first"]["nodes"][0].get("author") or {}).get("login")) or "?"


def describe(number, index, thread):
    first, last = thread["first"]["nodes"][0], thread["last"]["nodes"][0]
    state = "resolved" if thread["isResolved"] else "OPEN"
    where = f"{thread['path']}:{thread['line'] or thread['originalLine']}"
    outdated = " (outdated)" if thread["isOutdated"] else ""
    replies = thread["first"]["totalCount"] - 1
    lines = [f"[{number}-t{index}] {state}  by {author_of(thread)}  {where}{outdated}  replies={replies}",
             f"    {one_line(first['body'], 110)}"]
    if replies:
        last_author = (last.get("author") or {}).get("login", "?")
        lines.append(f"    last reply, {last_author}: {one_line(last['body'], 110)}")
    return "\n".join(lines)


def names_to_indexes(text, count, number):
    if not re.fullmatch(r"t\d+(,t\d+)*", text):
        sys.exit("thread names look like t1,t3")
    wanted = list(dict.fromkeys(int(name[1:]) for name in text.split(",")))
    unknown = [f"{number}-t{n}" for n in wanted if n < 1 or n > count]
    if unknown:
        sys.exit("NOTHING DONE. No such thread: " + ", ".join(unknown))
    return wanted


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    argv = sys.argv[1:]
    count = None
    if "--count" in argv:
        position = argv.index("--count")
        if position + 1 >= len(argv) or not argv[position + 1].isdigit():
            sys.exit("--count needs the number of threads that `list` printed")
        count = int(argv[position + 1])
        del argv[position : position + 2]
    flags = {a for a in argv if a.startswith("--")}
    args = [a for a in argv if not a.startswith("--")]
    allowed = {"list": {"--open", "--mine"}, "resolve": {"--apply", "--others"}, "reply": {"--apply"}}
    if not args or args[0] not in allowed or flags - allowed[args[0]] or (count is not None and args[0] != "resolve"):
        sys.exit(__doc__)

    if args[0] == "list":
        if len(args) != 2:
            sys.exit(__doc__)
        _repo, number, viewer, head, threads = load(args[1])
        print(f"PR {number}, head {head[:9]}, {len(threads)} thread(s), signed in as {viewer}")
        for index, thread in enumerate(threads, 1):
            if "--open" in flags and thread["isResolved"]:
                continue
            if "--mine" in flags and author_of(thread) != viewer:
                continue
            print(describe(number, index, thread))
        return

    if len(args) != 3:
        sys.exit(__doc__)
    repo, number, viewer, _head, threads = load(args[1])

    if args[0] == "resolve":
        if count is not None and count != len(threads):
            sys.exit(f"NOTHING DONE. The pull request has {len(threads)} thread(s) now, not {count}: "
                     "the names may point at different threads. List them again.")
        wanted = names_to_indexes(args[2], len(threads), number)
        foreign = [f"{number}-t{n}" for n in wanted if author_of(threads[n - 1]) != viewer]
        if foreign and "--others" not in flags:
            sys.exit("NOTHING DONE. Started by someone else: " + ", ".join(foreign)
                     + ". Pass --others only if the user asked for these to be resolved.")
        todo = []
        for n in wanted:
            thread = threads[n - 1]
            print(describe(number, n, thread))
            if thread["isResolved"]:
                print("    already resolved, skipped")
            else:
                todo.append((n, thread))
        if "--apply" not in flags:
            print(f"\nDry run: {len(todo)} thread(s) would be resolved. Add --apply to do it.")
            return
        for n, thread in todo:
            gh("api", "graphql", "-f", f"query={RESOLVE}", "-f", f"id={thread['id']}")
            print(f"Resolved {number}-t{n}")
        return

    # reply
    with open(args[2], encoding="utf-8-sig") as handle:  # tolerate a byte-order mark
        replies = json.load(handle)
    if not isinstance(replies, list) or not replies or not all(isinstance(e, dict) for e in replies):
        sys.exit("the replies file must be a non-empty list of objects")
    plan, problems, seen = [], [], set()
    for entry in replies:
        name, body = str(entry.get("thread", "")), entry.get("body")
        if not isinstance(body, str):
            problems.append(f"{number}-{name}: body must be text")
            continue
        body = body.strip()
        if entry.get("posted"):
            print(f"[{number}-{name}] already posted, skipped")
            continue
        if not re.fullmatch(r"t\d+", name) or not 1 <= int(name[1:]) <= len(threads):
            problems.append(f"{number}-{name}: no such thread")
            continue
        if name in seen:
            problems.append(f"{number}-{name}: listed twice")
            continue
        seen.add(name)
        thread = threads[int(name[1:]) - 1]
        first = thread["first"]["nodes"][0]
        expected = one_line(entry.get("first_line", ""), 60)
        if not expected and "--apply" in flags:
            problems.append(f"{number}-{name}: first_line is required with --apply")
            continue
        if expected and not one_line(first["body"], 400).startswith(expected):
            problems.append(f"{number}-{name}: its first comment does not start with the recorded first_line "
                            "(the thread names may have shifted; list the threads again)")
            continue
        if not body:
            problems.append(f"{number}-{name}: empty body")
            continue
        plan.append((entry, name, first["databaseId"], body))
        print(describe(number, int(name[1:]), thread))
        print(f"    REPLY: {one_line(body, 200)}")
    if problems:
        print("\nNOTHING POSTED. Fix these first:")
        for problem in problems:
            print("  " + problem)
        sys.exit(1)
    if "--apply" not in flags:
        print(f"\nDry run: {len(plan)} reply(ies) would be posted. Add --apply to post them.")
        return
    for entry, name, comment_id, body in plan:
        response = json.loads(gh("api", f"repos/{repo}/pulls/{number}/comments/{comment_id}/replies",
                                 "--method", "POST", "--input", "-", stdin=json.dumps({"body": body})))
        entry["posted"] = response.get("html_url") or True
        print(f"Replied in {number}-{name}: {response.get('html_url')}")
        try:  # after each one, through a temporary file, so a failure cannot repeat a reply
            temporary = args[2] + ".tmp"
            with open(temporary, "w", encoding="utf-8", newline="\n") as handle:
                json.dump(replies, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
            os.replace(temporary, args[2])
        except OSError as problem:
            sys.exit(f"STOPPED. The reply in {number}-{name} WAS posted, but {args[2]} could not be updated ({problem}). "
                     "Mark that entry as posted by hand before running again, or it will be posted twice.")


if __name__ == "__main__":
    main()
