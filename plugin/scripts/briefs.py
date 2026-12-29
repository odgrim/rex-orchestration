#!/usr/bin/env python3
"""Keeps each subagent's job small.

A session that briefs its subagents through files has two variables set by rex-team:
REX_TEAM_BRIEFS, the directory its briefs go in (<files>/briefs/<role>, where <files> is the
team's scratchpad or workspace), and REX_TEAM_TYPES, the types of subagent it may start. In
that session this script runs as three hooks (see ../hooks/hooks.json):

  gate   before a subagent or workflow starts: refuses a brief that is too big
  turns  after each tool call a subagent makes: tells it when its turns run low
  stop   when a subagent finishes: frees the files its brief had it edit

and as commands:

  briefs.py check <brief>...   say whether each brief would pass, without starting it
  briefs.py done <brief>...    free the files of a writer that was killed
  briefs.py types <type>...    print what each type takes on, for a session's prompt

Without REX_TEAM_BRIEFS the hooks do nothing. The limits are the ones in KINDS and in each
agent's front matter. `rex-team up` puts them in the session's prompt with `types`.
"""
import fcntl
import json
import os
import re
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

BYTES_PER_TOKEN = 4
CANDIDATES = 3  # how many arena candidates may build from one brief
LOW_TURNS = 10  # when a subagent is first told that its turns run low
LAST_TURNS = 3  # from here on it is told after every tool call

PREFIX = "rex-team:"
WORKFLOW = "rex-team:run-briefs"
MODELS = ("fable", "opus", "sonnet", "haiku")
# Agent types that need no brief: they only read web pages.
FREE_AGENTS = ("web-fetch",)
PROMPT = re.compile(r"Read `?(?P<path>[^`\n]+\.md)`? and do it\.?")
AGENT_ID = re.compile(r"a[0-9a-f]{16}")


class Kind(NamedTuple):
    takes: str  # what one subagent of this type takes on
    must: tuple  # the keys its brief must have, besides type and piece
    may: tuple = ()  # the keys it may have
    limits: dict = {}  # how many entries a list may hold
    tokens: int = 100_000  # all the files its brief names, together


KINDS = {
    "reader": Kind("one question, or one test run or build", ("question",), ("items", "read"), {"items": 25}),
    # A writer compacts at about 165,000 tokens and starts with about 45,000, so it gets less to read.
    "writer": Kind("one part of a change", ("part", "criteria", "edit"), ("read",), {"criteria": 3, "edit": 5}, 60_000),
    "checker": Kind("one part's diff, or how the parts fit together", ("part", "diff"), ("criteria", "read"), {"criteria": 3}),
    "verifier": Kind("findings somebody else made, to confirm or refute", ("claims",), ("ref", "read"), {"claims": 5}),
    "investigator": Kind("one possible cause of a problem", ("hypothesis", "ref"), ("read",)),
    "drafter": Kind("one option, or one part of a document, in the team's own files", ("part", "edit"), ("read",), {"edit": 5}),
    "participant": Kind("one persona using the product", ("persona", "tasks", "kit", "place"), (), {"tasks": 6}),
    "expert": Kind("one kind of review of the product from outside", ("lens", "kit", "place")),
    "candidate": Kind("a whole piece, only in an arena", ("part",), ("criteria", "edit", "read")),
}
EDITORS = ("writer", "drafter")  # they share a tree, so two at once can't share a file
LISTS = ("criteria", "edit", "read", "items", "diff", "claims", "tasks", "kit")
MEANING = {
    "part": "the part, in one line",
    "question": "the one question, or the one command to run",
    "items": "the things to answer the question for",
    "criteria": "what has to be true: numbers from the task file, or a sentence each",
    "edit": "the files it may edit, new ones included",
    "diff": "the changed files it checks",
    "claims": "the findings to check, a sentence each",
    "hypothesis": "the possible cause, in one line",
    "ref": "the version to read, as `<repo>@<tag or commit>`",
    "persona": "who they are, in one line",
    "tasks": "what they came to do, each as a goal and never as steps",
    "lens": "what to review for, such as usability or accessibility",
    "kit": "how a user gets and runs the product, and the docs a user would find",
    "place": "the directory it works in, which no other subagent has used",
    "read": "the files it needs",
}
AGENTS = Path(__file__).resolve().parent.parent / "agents"


class Refused(Exception):
    """Why a subagent may not start, in words the session can act on."""


def setting(kind, name):
    """A setting of an agent type, from the front matter of its own file."""
    return re.search(rf"^{name}:\s*(\S+)$", (AGENTS / f"{kind}.md").read_text(), re.M).group(1)


def turn_limit(kind):
    return int(setting(kind, "maxTurns"))


def front_matter(text):
    """The keys at the top of a brief: "key: text", "key: [a, b]", or a key with "- item"
    lines under it."""
    m = re.match(r"---\n(.*?)\n---(?:\n|$)", text, re.S)
    if not m:
        raise Refused("it has no front matter: start it with a line ---, the keys, and another line ---")
    keys, current = {}, None
    for line in m.group(1).split("\n"):
        if not line.strip():
            continue
        item = re.match(r"\s*-\s+(.*)$", line)
        pair = re.match(r"([a-z]+):\s*(.*)$", line)
        if item and current in LISTS and isinstance(keys[current], list):
            keys[current].append(unquote(item.group(1)))
        elif pair:
            current, value = pair.group(1), pair.group(2).strip()
            if current in keys:
                raise Refused(f"it has the key '{current}' twice")
            if current not in LISTS:
                keys[current] = unquote(value)
            elif not value:
                keys[current] = []
            elif value.startswith("[") and value.endswith("]"):
                keys[current] = [unquote(v) for v in value[1:-1].split(",") if v.strip()]
            else:
                raise Refused(f"'{current}' must be a list: [a, b], with nothing after it on the line")
        else:
            raise Refused(f"can't read this line of its front matter: {line.strip()}")
    return keys


def unquote(value):
    value = value.strip()
    return value[1:-1] if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'" else value


class Brief:
    """A brief file that passed its checks. Raises Refused for one that doesn't."""

    def __init__(self, path, briefs, cwd):
        self.path = full(path, cwd)
        self.name = self.path.name
        try:
            self._load(briefs, cwd)
        except Refused as e:
            raise Refused(f"{self.name}: {e}") from None

    def _load(self, briefs, cwd):
        if self.path.parent != briefs:
            raise Refused(f"your briefs go directly in {briefs}")
        try:
            text = self.path.read_text()
        except OSError as e:
            raise Refused(f"can't read it: {e.strerror}") from None
        keys = front_matter(text)
        self.kind = keys.get("type")
        if self.kind not in KINDS:
            raise Refused(f"its type must be one of: {', '.join(allowed())}")
        if not self.name.endswith(f"-{self.kind}.md"):
            raise Refused(f"its file name must end in -{self.kind}.md, to match its type")
        kind = KINDS[self.kind]
        must = ("type", "piece") + kind.must
        missing = [k for k in must if not keys.get(k)]
        if missing:
            raise Refused(f"a {self.kind} brief needs: {', '.join(missing)}")
        extra = [k for k in keys if k not in must + kind.may]
        if extra:
            raise Refused(f"a {self.kind} brief has no key: {', '.join(extra)}")
        for key, limit in kind.limits.items():
            n = len(keys.get(key, []))
            if n > limit:
                raise Refused(f"it has {n} entries under '{key}' and the limit is {limit}: split it into smaller briefs")

        files = briefs.parent.parent  # the team's scratchpad or workspace
        repo = Path(os.environ.get("CLAUDE_PROJECT_DIR") or cwd)
        roots = [files, repo, Path(cwd)]  # what a file's name can be relative to
        # A file that doesn't exist yet: a drafter writes in the team's files, others in the repo.
        new = files if self.kind == "drafter" else repo
        sizes, self.edit = {self.path: len(text.encode())}, []
        for key in ("read", "edit", "diff"):
            for entry in keys.get(key, []):
                file, size = measure(entry, roots)
                if file is None and key == "read":
                    raise Refused(f"no such file: {entry}")
                file = file or full(entry, new)
                sizes[file] = max(size, sizes.get(file, 0))
                if key == "edit":
                    self.edit.append(str(file))
        if self.kind == "drafter":
            for f in self.edit:
                if files not in Path(f).parents:
                    raise Refused(f"a drafter writes only in {files}, not {f}")
        self.place = str(full(keys["place"], files)) if "place" in keys else None
        if self.place and files not in Path(self.place).parents:
            raise Refused(f"its place must be a directory in {files}")

        self.tokens = sum(sizes.values()) // BYTES_PER_TOKEN
        if self.tokens > kind.tokens:
            big = sorted(sizes, key=sizes.get, reverse=True)[:3]
            raise Refused(
                f"its files come to about {self.tokens // 1000}k tokens and a {self.kind}'s limit is {kind.tokens // 1000}k. "
                "Split the job, or name only the lines it needs, as path:10-200. Largest: "
                + ", ".join(f"{f.name} ({sizes[f] // BYTES_PER_TOKEN // 1000}k)" for f in big)
            )


def full(path, root):
    """A path as an absolute one: from the home directory after ~/, otherwise from root."""
    return (Path(root) / os.path.expanduser(path)).resolve()


def measure(entry, roots):
    """The file a brief's entry names and how many bytes of it count, or (None, 0) for one
    that doesn't exist. An entry is a path, or path:first-last for some of its lines."""
    name, first, last = re.fullmatch(r"(.+?)(?::(\d+)-(\d+))?", entry).groups()
    file = next((f for f in (full(name, root) for root in roots) if f.exists()), None)
    if file is None:
        return None, 0
    if not file.is_file():
        raise Refused(f"{name} is a directory: name the files")
    if not first:
        return file, file.stat().st_size
    with file.open("rb") as f:
        return file, sum(len(line) for n, line in enumerate(f, 1) if int(first) <= n <= int(last))


def allowed():
    """The types this session may start."""
    return os.environ.get("REX_TEAM_TYPES", "").split() or list(KINDS)


@contextmanager
def ledger(briefs):
    """The briefs started so far, as (events, add). Locked, because calls made together run
    their hooks at the same time."""
    briefs.mkdir(parents=True, exist_ok=True)
    with (briefs / ".started.jsonl").open("a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        events = [json.loads(line) for line in f if line.strip()]

        def add(**event):
            f.write(json.dumps(event) + "\n")

        yield events, add


def transcripts(transcript_path, agent="*"):
    """The transcripts of a session's subagents, those in workflows included."""
    return Path(transcript_path).with_suffix("").joinpath("subagents").rglob(f"agent-{agent}.jsonl")


def turns_taken(transcript):
    """How many replies a subagent has made. A reply can be several records with one id."""
    ids = set()
    with open(transcript, "rb") as f:
        for line in f:
            if b'"assistant"' in line:
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue  # a line still being written
                if rec.get("type") == "assistant":
                    ids.add((rec.get("message") or {}).get("id"))
    return len(ids)


def brief_of(transcript):
    """The file name of the brief a subagent was started with, or None."""
    with open(transcript, "rb") as f:
        for line in f:
            if b'"user"' in line:
                m = re.search(r"Read `?([^`\n\"]+\.md)`? and do it", line.decode("utf-8", "replace"))
                if m:
                    return Path(m.group(1)).name
            elif b'"assistant"' in line:
                return None
    return None


def still_running(events, session, transcript_path):
    """The start events of this session's writers and drafters that haven't finished. One
    stopped at its turn limit fires no stop hook, so its turns are counted."""
    done = {e["done"] for e in events if "done" in e}
    running = [e for e in events if e.get("edit") and e.get("session") == session and e["brief"] not in done]
    if not running:
        return []
    files = {brief_of(t): t for t in transcripts(transcript_path)}

    def out_of_turns(name):
        kind = name[: -len(".md")].rsplit("-", 1)[-1]
        return name in files and turns_taken(files[name]) >= turn_limit(kind)

    return [e for e in running if not out_of_turns(e["brief"])]


def start(briefs, dir_, call):
    """Record briefs as started, or refuse them all."""
    names = [b.name for b in briefs]
    twice = {n for n in names if names.count(n) > 1}
    if twice:
        raise Refused(f"the list names a brief twice: {', '.join(sorted(twice))}")
    with ledger(dir_) as (events, add):
        for b in briefs:
            used = sum(e.get("brief") == b.name for e in events)
            if b.kind == "candidate" and used >= CANDIDATES:
                raise Refused(f"{b.name}: {CANDIDATES} candidates have already started from it")
            if b.kind != "candidate" and used:
                raise Refused(f"{b.name}: it was already used. Write a new brief, under a new name, that holds only what is left to do")
        places = [e["place"] for e in events if e.get("place")]
        for b in briefs:
            if b.place in places:
                raise Refused(f"{b.name}: another subagent worked in {b.place}. Give this one a directory of its own")
            if b.place:
                places.append(b.place)
        writers = [b for b in briefs if b.kind in EDITORS]
        busy = [(e["brief"], e["edit"]) for e in still_running(events, call["session_id"], call["transcript_path"])] if writers else []
        for b in writers:
            for other, files in busy:
                shared = sorted(set(b.edit) & set(files))
                if shared:
                    raise Refused(
                        f"{b.name}: {other} edits {shared[0]} at the same time. Start it when {other} has finished. "
                        f"If {other} was killed, first run: python3 {Path(__file__).resolve()} done {other}"
                    )
            busy.append((b.name, b.edit))
        for b in briefs:
            # A candidate edits its own worktree, so its files don't clash with a writer's.
            add(brief=b.name, session=call["session_id"], at=int(time.time()), edit=b.edit if b.kind in EDITORS else [], place=b.place)


def gate(call, dir_):
    """Raise Refused unless the call starts subagents from briefs that fit."""
    tool, given, cwd = call["tool_name"], call.get("tool_input") or {}, call.get("cwd") or os.getcwd()
    if tool == "SendMessage":
        if AGENT_ID.fullmatch(str(given.get("to") or "")):
            raise Refused("a subagent isn't continued. Write a new brief that holds only what is left to do")
        return
    if tool == "Workflow":
        if given.get("name") != WORKFLOW or given.get("script") or given.get("scriptPath"):
            raise Refused(f'the only workflow this session runs is name "{WORKFLOW}", with args {{"briefs": ["<path>", ...]}}')
        args = given.get("args")
        try:
            args = json.loads(args) if isinstance(args, str) else args
        except ValueError:
            args = None
        paths = args.get("briefs") if isinstance(args, dict) else None
        if not isinstance(paths, list) or not paths or not all(isinstance(p, str) for p in paths):
            raise Refused(f'{WORKFLOW} takes args {{"briefs": ["<path>", ...]}}')
        if args.get("model") not in (None,) + MODELS:
            raise Refused(f"its model must be one of: {', '.join(MODELS)}")
        briefs = [permitted(Brief(full_path(p), dir_, cwd)) for p in paths]
        if any(b.kind == "candidate" for b in briefs):
            raise Refused("start candidates with the Agent tool, each with isolation: worktree")
        start(briefs, dir_, call)
        return

    kind = str(given.get("subagent_type") or "")
    if kind in FREE_AGENTS:
        return
    if kind not in [PREFIX + k for k in allowed()]:
        raise Refused(f"your role starts only these agent types: {', '.join(PREFIX + k for k in allowed())}")
    m = PROMPT.fullmatch(str(given.get("prompt") or "").strip())
    if not m:
        raise Refused(f'write the brief to a file in {dir_}. The prompt is then only: Read <path> and do it.')
    brief = permitted(Brief(full_path(m.group("path")), dir_, cwd))
    if brief.kind != kind.removeprefix(PREFIX):
        raise Refused(f"{brief.name} is a {brief.kind} brief, so start it with {PREFIX}{brief.kind}")
    if (given.get("isolation") == "worktree") != (brief.kind == "candidate"):
        raise Refused("a candidate needs isolation: worktree, and no other type may have it")
    start([brief], dir_, call)


def full_path(path):
    """The path, if a subagent can open it from any directory: a candidate starts in another."""
    if not path.startswith(("/", "~/")):
        raise Refused(f"give the brief's full path, not {path}")
    return path


def permitted(brief):
    if brief.kind not in allowed():
        raise Refused(f"{brief.name}: your role doesn't start a {brief.kind}, only: {', '.join(allowed())}")
    return brief


def hook_gate(call, dir_):
    try:
        gate(call, dir_)
    except Refused as e:
        reason = str(e)
    except Exception as e:  # a broken gate must not become an open one
        reason = f"the brief check itself failed ({type(e).__name__}: {e}). Tell master"
    else:
        return
    answer = {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": f"Not started: {reason}."}
    print(json.dumps({"hookSpecificOutput": answer}))


def hook_turns(call, dir_):
    kind = str(call.get("agent_type") or "").removeprefix(PREFIX)
    if kind not in KINDS:
        return
    mine = next(transcripts(call["transcript_path"], call.get("agent_id")), None)
    if not mine:
        return
    limit = turn_limit(kind)
    left = limit - turns_taken(mine)
    if left <= LAST_TURNS:
        text = f"{max(left, 0)} of your {limit} turns are left. Send your report now, with what is done and what isn't: when they run out you are stopped, and anything you haven't reported is lost."
    elif left == LOW_TURNS:
        text = f"{left} of your {limit} turns are left. Keep working, with the most important part first, and keep the last {LAST_TURNS} for your report. Say in it what you didn't get to."
    else:
        return
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}))


def hook_stop(call, dir_):
    path = call.get("agent_transcript_path")
    name = brief_of(path) if path and os.path.exists(path) else None
    if name:
        with ledger(dir_) as (_, add):
            add(done=name, at=int(time.time()))


def types_text(kinds):
    """What each type takes on, as Markdown for the prompt of a session that may start them."""
    lines = ["| Type | One takes on | Its brief must also have | It may have | Limits | Turns | Model |", "|---|---|---|---|---|---|---|"]
    code = lambda names: ", ".join(f"`{n}`" for n in names)
    for name in kinds:
        k = KINDS[name]
        limits = [f"{n} `{key}`" for key, n in k.limits.items()]
        if {"read", "edit", "diff"} & {*k.must, *k.may}:
            limits.append(f"files of {k.tokens // 1000}k tokens")
        model = setting(name, "model")
        model = "the arena's choice" if name == "candidate" else "yours" if model == "inherit" else model.capitalize()
        lines.append(f"| `{PREFIX}{name}` | {k.takes} | {code(k.must)} | {code(k.may)} | {', '.join(limits)} | {turn_limit(name)} | {model} |")
    lines += ["", "**Every brief must have `type` and `piece`,** besides the keys in the table.", ""]
    lines += ["What the keys hold. Those marked with * are lists:", ""]
    lines += ["- `type`: the type's name, without `rex-team:`", "- `piece`: the task's id, or a short name for the job"]
    used = {key for name in kinds for key in KINDS[name].must + KINDS[name].may}
    lines += [f"- `{key}`{'*' if key in LISTS else ''}: {text}" for key, text in MEANING.items() if key in used]
    return "\n".join(lines)


def main():
    what, names = (sys.argv[1:2] or [""])[0], sys.argv[2:]
    dir_ = os.environ.get("REX_TEAM_BRIEFS")
    hooks = {"gate": hook_gate, "turns": hook_turns, "stop": hook_stop}
    if what in hooks:
        if dir_:
            hooks[what](json.load(sys.stdin), Path(dir_).resolve())
        return 0
    if what == "types" and names and all(n in KINDS for n in names):
        print(types_text(names))
        return 0
    if what not in ("check", "done") or not names:
        print(f"usage: briefs.py check|done <brief>..., or types <type>... (types: {', '.join(KINDS)})", file=sys.stderr)
        return 2
    if not dir_:
        print("briefs.py: REX_TEAM_BRIEFS isn't set, so this session has no briefs", file=sys.stderr)
        return 2
    dir_, bad = Path(dir_).resolve(), 0
    for name in names:
        if what == "done":
            with ledger(dir_) as (_, add):
                add(done=Path(name).name, at=int(time.time()))
            continue
        try:
            b = permitted(Brief(name if "/" in name else dir_ / name, dir_, os.getcwd()))
            print(f"{b.name}: fits, about {b.tokens // 1000}k tokens of files")
        except Refused as e:
            bad = 1
            print(e)
    return bad


if __name__ == "__main__":
    sys.exit(main())
