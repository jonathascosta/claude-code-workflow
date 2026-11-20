#!/usr/bin/env python3
"""Install the workflow into a repository or into your user folder.

Usage:
  python install.py project <repository folder> [--apply] [--home <folder>]
  python install.py user [--apply] [--home <folder>]

project  copies .claude/ into <repository folder>/.claude/. The files that
         belong to your project (CLAUDE.md, project.md, settings.json and
         README.md in .claude/) are copied only when they do not exist yet;
         when they do, they are left alone and listed so you can merge them
         by hand.
user     copies the skills, the reviewer agents and the reference recipes into
         ~/.claude/, where they work in every repository without being
         committed. The script and agent paths inside them are rewritten from
         .claude/... to ~/.claude/... . Not installed at this level: the
         permission rules of settings.json, project.md and CLAUDE.md; the
         script says what to do with each.

Without --apply nothing is written: the script lists what it would do.
With --apply, every file it replaces is first copied to
~/.claude/claude-code-workflow-backup/<date and time>/. Nothing is ever
deleted. Inside the skill folders it installs, files this version does not
have are listed and left alone.
--home uses another folder in place of ~/.claude, both for a user install
and for the backups, to try the script out.

Only the files this repository holds are installed: when it is a git
checkout, files that git ignores are left out, and a personal
settings.local.json is never copied. Line endings are ignored when comparing,
so a CRLF checkout of an installed file is not a change. A file that is a
symbolic link is updated where it points; a hard link is replaced by a new
file, so the other name keeps its old content.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent
SOURCE = TEMPLATE / ".claude"
PROJECT_OWN = {"CLAUDE.md", "project.md", "settings.json", "README.md"}  # at the top of .claude/
USER_PARTS = ("skills", "agents", "reference")  # what a user-level install copies
NEVER_FILES = {"settings.local.json", ".DS_Store"}  # personal or system files, never copied
NEVER_DIRS = {"worktrees", "__pycache__"}
NEVER_SUFFIXES = (".pyc", ".install-tmp")
# ".claude/skills/..." and ".claude/agents/..." not already preceded by "~/" or part of a longer path.
PROJECT_PATH = re.compile(r"(?<![~\w/.-])\.claude/(skills|agents)/")


def wanted(relative):
    return not (NEVER_DIRS & set(relative.parts)) and relative.name not in NEVER_FILES \
        and not relative.name.endswith(NEVER_SUFFIXES)


def git(*args):
    """stdout of a git command run in the template, or None if git is missing or fails."""
    try:
        result = subprocess.run(["git", "-C", str(TEMPLATE), *args], capture_output=True)
    except OSError:
        return None
    return result.stdout if result.returncode == 0 else None


def source_files(parts=None):
    """Relative paths (under .claude/) of the files to install, in a stable order."""
    listed = None
    top = git("rev-parse", "--show-toplevel")
    # Use git only when the template is the root of its own checkout: inside another repository,
    # that repository's ignore rules would decide what is installed.
    try:
        own_checkout = top is not None and Path(os.fsdecode(top).strip()).resolve() == TEMPLATE.resolve()
    except (ValueError, OSError):
        own_checkout = False
    if own_checkout:
        out = git("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", ".claude")
        if out is not None:
            try:
                listed = [Path(n).relative_to(".claude") for n in os.fsdecode(out).split("\0") if n]
            except ValueError:
                listed = None
    if listed is None:  # not a git checkout (a downloaded archive): take what is on disk
        listed = [p.relative_to(SOURCE) for p in SOURCE.rglob("*")]
    found = set()
    for relative in listed:
        if parts and relative.parts[0] not in parts:
            continue
        if wanted(relative) and (SOURCE / relative).is_file():
            found.add(relative)
    return sorted(found, key=lambda p: p.as_posix())


def to_user_level(data, relative):
    """The file's content for a user-level install: script and agent paths point into ~/.claude."""
    if relative.suffix != ".md":
        return data
    return PROJECT_PATH.sub(r"~/.claude/\1/", data.decode("utf-8")).encode("utf-8")


def inside(path, folder):
    return path == folder or folder in path.parents


def same_text(a, b):
    """Equal once line endings are ignored: a CRLF checkout of an installed file is not a change."""
    return a.replace(b"\r\n", b"\n") == b.replace(b"\r\n", b"\n")


def read_settings(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def ask_rules(*files):
    """The permissions.ask rules found in these settings files (missing or unreadable files count as empty)."""
    rules = set()
    for path in files:
        permissions = read_settings(path).get("permissions")
        ask = permissions.get("ask") if isinstance(permissions, dict) else None
        if isinstance(ask, list):
            rules.update(r for r in ask if isinstance(r, str))
    return rules


def attribution_off(*files):
    """True when the first of these settings files (highest precedence first) that sets "attribution" blanks
    both the commit and the pull request attribution."""
    for path in files:
        attribution = read_settings(path).get("attribution")
        if attribution is not None:
            return isinstance(attribution, dict) and attribution.get("commit") == "" and attribution.get("pr") == ""
    return False


def extra_files(target, ours):
    """Files in the target, inside the skill folders this version installs, that this version does not have."""
    extra = []
    for folder in sorted({target / "skills" / p.parts[1] for p in ours if p.parts[0] == "skills" and len(p.parts) > 2}):
        if folder.is_dir():
            for path in sorted(folder.rglob("*")):
                relative = path.relative_to(target)
                if path.is_file() and relative not in ours and wanted(relative):
                    extra.append(relative)
    return extra


def plan(target, user_level):
    """[(action, relative path, content)] with action NEW, UPDATE, SAME or KEEP. Exits on an unsafe target."""
    if target.exists() and not target.is_dir():
        sys.exit(f"Cannot install: {target} exists and is not a folder.")
    rows = []
    template = TEMPLATE.resolve()
    for relative in source_files(USER_PARTS if user_level else None):
        data = (SOURCE / relative).read_bytes()
        if user_level:
            data = to_user_level(data, relative)
        destination = target / relative
        if inside(destination.resolve(), template):
            sys.exit(f"Cannot install: {destination} leads into this template itself ({destination.resolve()}),"
                     " probably through a link or junction. Nothing was written.")
        if destination.exists() and not destination.is_file():
            sys.exit(f"Cannot install: {destination} exists and is not a file. Nothing was written.")
        for folder in destination.parents:
            if folder == target or target in folder.parents:
                if folder.exists() and not folder.is_dir():
                    sys.exit(f"Cannot install: {folder} exists and is not a folder. Nothing was written.")
        if not destination.exists():
            action = "NEW"
        elif same_text(destination.read_bytes(), data):
            action = "SAME"
        elif not user_level and len(relative.parts) == 1 and relative.name in PROJECT_OWN:
            action = "KEEP"
        else:
            action = "UPDATE"
        rows.append((action, relative, data))
    return rows


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    argv = sys.argv[1:]
    apply = "--apply" in argv
    argv = [a for a in argv if a != "--apply"]
    home = Path.home() / ".claude"
    if "--home" in argv:
        position = argv.index("--home")
        if position + 1 >= len(argv) or not argv[position + 1].strip():
            sys.exit(__doc__)
        home = Path(argv[position + 1]).expanduser().resolve()
        del argv[position:position + 2]
    if not SOURCE.is_dir():
        sys.exit(f"Cannot find the .claude folder next to this script: {SOURCE}")

    repository = None
    if argv[:1] == ["user"] and len(argv) == 1:
        user_level, target = True, home
    elif argv[:1] == ["project"] and len(argv) == 2:
        user_level = False
        repository = Path(argv[1]).expanduser().resolve()
        if not repository.is_dir():
            sys.exit(f"Not a folder: {repository}")
        if inside(repository, TEMPLATE.resolve()):
            sys.exit("That is this template, or a folder inside it; give the path of the repository to install into.")
        if not (repository / ".git").exists():
            print(f"Note: {repository} does not look like the root of a git repository (no .git there).")
        target = repository / ".claude"
    else:
        sys.exit(__doc__)
    if inside(home, TEMPLATE.resolve()):
        sys.exit("--home points into this template itself; choose another folder.")

    rows = plan(target, user_level)
    extra = extra_files(target, {r[1] for r in rows})
    labels = {"NEW": "new      ", "UPDATE": "replace  ", "SAME": "unchanged", "KEEP": "keep     "}
    print(f"Installing into {target}\n")
    for action, relative, _ in rows:
        print(f"  {labels[action]} {relative.as_posix()}")
    counts = {a: sum(1 for r in rows if r[0] == a) for a in labels}
    print(f"\n{counts['NEW']} new, {counts['UPDATE']} to replace, {counts['SAME']} unchanged, {counts['KEEP']} kept.")
    kept = [r[1].as_posix() for r in rows if r[0] == "KEEP"]
    if kept:
        print("Kept because they are your project's own and differ from this version (merge by hand if you want the"
              " changes): " + ", ".join(kept))
    ours = ask_rules(SOURCE / "settings.json")
    if user_level:
        settings_files = [home / "settings.json"]
    elif (target / "settings.json").exists():
        # Highest precedence first, as Claude Code reads them.
        settings_files = [target / "settings.local.json", target / "settings.json", home / "settings.json"]
    else:
        settings_files = []  # this version's settings.json is installed as new
    missing = ours - ask_rules(*settings_files) if settings_files else set()
    attribution_on = bool(settings_files) and not attribution_off(*settings_files)
    if not user_level and missing:
        print(f"{len(missing)} of the {len(ours)} permission rules of this version are in none of that repository's"
              " .claude/settings.json, its .claude/settings.local.json or ~/.claude/settings.json. Until you add them,"
              " Claude Code will not ask before the commands they cover (pushes, merges, --post and others).")
    if not user_level and attribution_on:
        print("The attribution is not blanked in that repository's .claude/settings.local.json, its .claude/settings.json"
              " or ~/.claude/settings.json (the first of them that sets it wins). Add \"attribution\": {\"commit\": \"\","
              " \"pr\": \"\"} to one of them: until then Claude Code adds itself to commits and pull requests, against"
              " the rules in CLAUDE.md.")
    if extra:
        print("In the target but not in this version (left alone): " + ", ".join(p.as_posix() for p in extra))
    if repository is not None and (repository / "CLAUDE.md").is_file():
        print("Your repository also has a CLAUDE.md at its root. Claude Code loads it together with"
              " .claude/CLAUDE.md: merge the two, or check that no rule in it contradicts the golden rule.")
    if user_level:
        print("Not installed at user level, and still needed:")
        if missing:
            print(f"  - {len(missing)} of the {len(ours)} permission rules of .claude/settings.json are not in"
                  " ~/.claude/settings.json: merge them into it (every repository)\n    or into a repository's"
                  " .claude/settings.local.json. Until then Claude Code does not ask before a push, a merge or a --post;")
        if attribution_on:
            print("  - the attribution setting of .claude/settings.json (\"attribution\": {\"commit\": \"\", \"pr\": \"\"}):"
                  " add it to ~/.claude/settings.json,\n    or to a repository's .claude/settings.local.json. Without it,"
                  " Claude Code adds itself to commits and pull requests, against the rules in CLAUDE.md;")
        print("  - a .claude/project.md in each repository, with its recipe paths pointing at ~/.claude/reference/;\n"
              "  - the rules of CLAUDE.md, in the repository or merged into ~/.claude/CLAUDE.md.")

    if not apply:
        print("\nDry run: nothing was written. Add --apply to install.")
        return
    changes = [r for r in rows if r[0] in ("NEW", "UPDATE")]
    if not changes:
        print("\nNothing to write.")
        return
    backup = home / "claude-code-workflow-backup" / datetime.now().strftime("%Y%m%d-%H%M%S")
    if counts["UPDATE"]:
        print(f"\nFiles to be replaced are saved first in {backup}")
    written = []
    for action, relative, data in changes:
        destination = target / relative
        try:
            if action == "UPDATE":
                saved = backup / ("user" if user_level else target.parent.name) / relative
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(destination, saved)
            destination.parent.mkdir(parents=True, exist_ok=True)
            # A symbolic link is updated where it points (plan() checked that is not this template).
            final = destination.resolve() if destination.is_symlink() else destination
            # Write beside it, then swap: each file is replaced whole, and a hard link is broken, not written through.
            handle, name = tempfile.mkstemp(dir=str(final.parent), prefix=final.name + ".", suffix=".install-tmp")
            temporary = Path(name)
            try:
                with os.fdopen(handle, "wb") as stream:
                    stream.write(data)
                if os.name == "posix":  # mkstemp creates 0600: keep the old file's mode, or the usual default
                    if final.exists():
                        shutil.copymode(final, temporary)
                    else:
                        umask = os.umask(0)
                        os.umask(umask)
                        os.chmod(temporary, 0o666 & ~umask)
                os.replace(temporary, final)
            finally:
                if temporary.exists():
                    temporary.unlink()
        except OSError as error:
            print(f"\nSTOPPED at {relative.as_posix()}: {error}")
            print(f"Written before the error: {len(written)} file(s)"
                  + (": " + ", ".join(p.as_posix() for p in written) if written else "") + ".")
            if counts["UPDATE"]:
                print(f"Every file replaced so far is saved in {backup}.")
            print("Fix the cause and run the same command again; files already written show as unchanged.")
            sys.exit(1)
        written.append(relative)
    print(f"\nWrote {len(written)} file(s).")
    print("Start a new Claude Code session: skills and agents are loaded when a session starts.")


if __name__ == "__main__":
    main()
