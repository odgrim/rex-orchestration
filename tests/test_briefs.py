#!/usr/bin/env python3
"""Tests of plugin/scripts/briefs.py, run as Claude Code runs it: JSON on stdin.

    python3 tests/test_briefs.py
"""
import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "plugin/scripts/briefs.py"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parent))
import briefs as b  # noqa: E402

ALL = " ".join(b.KINDS)
# A brief of each type that passes.
GOOD = {
    "reader": "question: What calls clone()?\nread: [src/a.ts]",
    "writer": "part: Refuse it\ncriteria: [1, 2]\nedit: [src/a.ts, src/new.ts]",
    "checker": "part: Refuse it\ndiff: [src/a.ts, src/gone.ts]\ncriteria: [1]",
    "verifier": "claims:\n- a.ts:1 throws, always\nref: app@v1.2.0",
    "investigator": "hypothesis: The cache is stale\nref: app@v1.2.0",
    "drafter": "part: Option B\nedit: [design/b/options.md]",
    "participant": "persona: A new user\ntasks:\n- Get it running\nkit:\n- run ./app\nplace: sessions/r1-new-run",
    "expert": "lens: accessibility\nkit:\n- run ./app\nplace: sessions/r1-access",
    "candidate": "part: The whole piece",
}


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve() / "repo"
        self.files = self.repo / ".rex-team/t"
        self.briefs = self.files / "briefs/role"
        self.briefs.mkdir(parents=True)
        (self.repo / "src").mkdir()
        (self.repo / "src/a.ts").write_text("x\n" * 1000)
        self.transcript = Path(tmp.name) / "session.jsonl"
        self.subagents = Path(tmp.name) / "session/subagents"
        self.n = 0

    def brief(self, kind, keys=None, name=None, text="Do it."):
        self.n += 1
        path = self.briefs / (name or f"T1-{self.n}-{kind}.md")
        path.write_text(f"---\ntype: {kind}\npiece: T1\n{GOOD[kind] if keys is None else keys}\n---\n{text}\n")
        return path

    def hook(self, what, types=ALL, **call):
        env = {**os.environ, "REX_TEAM_BRIEFS": str(self.briefs), "REX_TEAM_TYPES": types, "CLAUDE_PROJECT_DIR": str(self.repo)}
        call = {"session_id": "s", "transcript_path": str(self.transcript), "cwd": str(self.repo), **call}
        run = subprocess.run([sys.executable, "-B", SCRIPT, what], input=json.dumps(call), env=env, capture_output=True, text=True)
        self.assertEqual((run.returncode, run.stderr), (0, ""))
        return json.loads(run.stdout)["hookSpecificOutput"] if run.stdout else None

    def start(self, path, kind=None, types=ALL, **given):
        kind = kind or path.stem.rsplit("-", 1)[-1]
        if kind == "candidate":
            given.setdefault("isolation", "worktree")
        given = {"subagent_type": f"rex-team:{kind}", "prompt": f"Read {path} and do it.", **given}
        return self.reason(self.hook("gate", types, tool_name="Agent", tool_input=given))

    def workflow(self, types=ALL, **given):
        return self.reason(self.hook("gate", types, tool_name="Workflow", tool_input=given))

    def reason(self, answer):
        if answer is None:
            return None
        self.assertEqual(answer["permissionDecision"], "deny")
        return answer["permissionDecisionReason"]

    def ran(self, path, turns, agent="a0123456789abcdef", under="."):
        """Write the transcript of a subagent that was started from a brief."""
        t = self.subagents / under / f"agent-{agent}.jsonl"
        t.parent.mkdir(parents=True, exist_ok=True)
        lines = [{"type": "user", "message": {"content": f"Read {path} and do it."}}]
        for i in range(turns):  # each reply is two records with one id
            lines += [{"type": "assistant", "message": {"id": f"m{i}"}}] * 2
        t.write_text("".join(json.dumps(x) + "\n" for x in lines))
        return t


class Types(Case):
    def test_each_type_starts_from_a_good_brief(self):
        for kind in b.KINDS:
            with self.subTest(kind):
                self.assertIsNone(self.start(self.brief(kind)))

    def test_each_type_needs_each_of_its_keys(self):
        for kind, rules in b.KINDS.items():
            for key in rules.must:
                with self.subTest(kind=kind, key=key):
                    keys = re.sub(rf"^{key}:.*\n?(- .*\n?)*", "", GOOD[kind], flags=re.M)
                    self.assertIn(f"needs: {key}", self.start(self.brief(kind, keys)))

    def test_each_list_has_its_limit(self):
        for kind, rules in b.KINDS.items():
            for key, limit in rules.limits.items():
                base = re.sub(rf"^{key}:.*\n?(- .*\n?)*", "", GOOD[kind], flags=re.M).strip()
                for n, ok in ((limit, True), (limit + 1, False)):
                    with self.subTest(kind=kind, key=key, n=n):
                        items = "\n".join(f"- {key}{self.n}-{i}" for i in range(n))
                        keys = f"{base}\n{key}:\n{items}".replace("sessions/r1-new-run", f"sessions/{kind}{n}")
                        why = self.start(self.brief(kind, keys))
                        self.assertIsNone(why) if ok else self.assertIn(f"limit is {limit}", why)

    def test_agent_files_state_the_limits_the_checker_holds(self):
        self.assertEqual({p.stem for p in b.AGENTS.glob("*.md")}, set(b.KINDS))
        for kind in b.KINDS:
            with self.subTest(kind):
                text = (b.AGENTS / f"{kind}.md").read_text()
                self.assertEqual(b.setting(kind, "name"), kind)
                self.assertIn(f"{b.turn_limit(kind)} turns", text.split("---", 2)[2])
                self.assertIn("told when 10 are left", re.sub(r"\s+", " ", text).replace("may be told", "are told").replace("are told", "told"))
                self.assertRegex(text, r"disallowedTools: .*Agent, Workflow, SendMessage")
                self.assertIn("starts from the directory that holds `briefs/`", re.sub(r"\s+", " ", text))

    def test_only_types_that_write_can_edit_or_load_more9s(self):
        for kind in b.KINDS:
            with self.subTest(kind):
                text = (b.AGENTS / f"{kind}.md").read_text()
                writes = kind in ("writer", "drafter", "candidate")
                self.assertEqual("print_more9s.py" in text, writes)
                if kind not in ("participant", "expert"):  # these write in a directory of their own
                    self.assertEqual("disallowedTools: Edit, Write" in text, not writes)

    def test_types_prints_only_the_types_asked_for(self):
        text = b.types_text(["reader", "verifier"])
        self.assertIn("| `rex-team:reader` | one question", text)
        self.assertIn("5 `claims`", text)
        self.assertIn("Every brief must have `type` and `piece`", text)
        self.assertNotIn("writer", text)
        self.assertNotIn("`persona`", text)


class Gate(Case):
    def test_a_role_starts_only_its_own_types(self):
        why = self.start(self.brief("writer"), types="reader checker")
        self.assertIn("starts only these agent types: rex-team:reader, rex-team:checker", why)
        why = self.workflow("reader", name="rex-team:run-briefs", args={"briefs": [str(self.brief("writer"))]})
        self.assertIn("doesn't start a writer", why)

    def test_other_agent_types_are_refused_but_web_pages_are_not(self):
        self.assertIn("starts only", self.start(self.brief("reader"), subagent_type="general-purpose"))
        self.assertIn("starts only", self.start(self.brief("reader"), subagent_type=""))
        self.assertIsNone(self.hook("gate", tool_name="Agent", tool_input={"subagent_type": "web-fetch", "prompt": "Read x"}))

    def test_the_prompt_is_only_the_brief(self):
        path = self.brief("reader")
        self.assertIn("The prompt is then only", self.start(path, prompt=f"Read {path} and do it. Also fix the tests."))
        self.assertIn("full path", self.start(path, prompt=f"Read .rex-team/t/briefs/role/{path.name} and do it."))
        self.assertIsNone(self.start(path, prompt=f"Read `{path}` and do it"))

    def test_type_file_name_and_agent_type_agree(self):
        self.assertIn("must end in -writer.md", self.start(self.brief("writer", name="T1-1-reader.md")))
        self.assertIn("is a reader brief", self.start(self.brief("reader"), kind="checker"))

    def test_a_brief_elsewhere_or_missing_is_refused(self):
        other = self.files / "briefs/other"
        other.mkdir()
        path = self.brief("reader").rename(other / "T1-1-reader.md")
        self.assertIn("your briefs go directly in", self.start(path))
        self.assertIn("can't read it", self.start(self.briefs / "no-reader.md"))

    def test_bad_front_matter_is_explained(self):
        for keys, why in (
            ("question: a\nquestion: b", "twice"),
            ("question: a\nread: src/a.ts", "must be a list"),
            ("question: a\nmodel: opus", "no key: model"),
            ("question: a\n  what is this", "can't read this line"),
            ("question: a\nread: [src]", "is a directory"),
            ("question: a\nread: [src/no.ts]", "no such file: src/no.ts"),
        ):
            with self.subTest(keys):
                self.assertIn(why, self.start(self.brief("reader", keys)))
        path = self.briefs / "T1-99-reader.md"
        path.write_text("Just read it.")
        self.assertIn("no front matter", self.start(path))

    def test_files_are_counted_together_and_by_line_range(self):
        big = self.repo / "src/big.ts"
        big.write_text(("x" * 99 + "\n") * 5000)  # 125k tokens
        self.assertIn("limit is 100k", self.start(self.brief("reader", "question: a\nread: [src/big.ts]")))
        self.assertIsNone(self.start(self.brief("reader", "question: a\nread: [src/big.ts:1-3000]")))
        # A writer gets less, and the files it edits count.
        why = self.start(self.brief("writer", "part: a\ncriteria: [1]\nedit: [src/big.ts:1-3000]"))
        self.assertIn("a writer's limit is 60k", why)
        self.assertIn("big.ts (75k)", why)

    def test_a_file_can_be_relative_to_the_scratchpad(self):
        (self.files / "tasks").mkdir()
        (self.files / "tasks/T1.md").write_text("1. It works")
        self.assertIsNone(self.start(self.brief("reader", "question: a\nread: [tasks/T1.md]")))

    def test_a_brief_is_used_once_and_a_candidate_brief_three_times(self):
        path = self.brief("reader")
        self.assertIsNone(self.start(path))
        self.assertIn("already used", self.start(path))
        path = self.brief("candidate")
        self.assertEqual([self.start(path) is None for _ in range(4)], [True, True, True, False])

    def test_calls_made_at_the_same_moment_take_turns(self):
        path = self.brief("reader")
        with ThreadPoolExecutor(1) as pool, (self.briefs / ".started.jsonl").open("a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            waiting = pool.submit(self.start, path)
            with self.assertRaises(TimeoutError):
                waiting.result(timeout=1)
            f.write(json.dumps({"brief": path.name}) + "\n")  # another call starts it first
            f.flush()
            fcntl.flock(f, fcntl.LOCK_UN)
            self.assertIn("already used", waiting.result())

    def test_only_a_candidate_gets_a_worktree(self):
        self.assertIn("isolation", self.start(self.brief("writer"), isolation="worktree"))
        self.assertIn("isolation", self.start(self.brief("candidate"), isolation=None))

    def test_a_drafter_stays_out_of_the_repo(self):
        why = self.start(self.brief("drafter", f"part: a\nedit: [{self.repo}/src/a.ts]"))
        self.assertIn("a drafter writes only in", why)

    def test_each_participant_gets_a_directory_of_its_own(self):
        self.assertIsNone(self.start(self.brief("participant")))
        self.assertIn("another subagent worked in", self.start(self.brief("participant")))
        self.assertIn("must be a directory in", self.start(self.brief("expert", "lens: a\nkit: [b]\nplace: /elsewhere")))

    def test_a_subagent_is_not_continued_but_teammates_get_messages(self):
        send = lambda to: self.reason(self.hook("gate", tool_name="SendMessage", tool_input={"to": to}))
        self.assertIn("isn't continued", send("a631b96f1d34137f1"))
        self.assertIsNone(send("t-master"))

    def test_a_broken_call_is_refused_not_let_through(self):
        self.assertIn("check itself failed", self.reason(self.hook("gate", tool_name="Agent", tool_input=[1])))

    def test_without_the_variable_nothing_is_checked(self):
        hooks = json.loads((ROOT / "plugin/hooks/hooks.json").read_text())["hooks"]
        env = {k: v for k, v in os.environ.items() if not k.startswith("REX_TEAM_")}
        for event in hooks.values():
            for hook in event[0]["hooks"]:
                run = subprocess.run(["sh", "-c", hook["command"]], input="not json", env=env, capture_output=True, text=True)
                self.assertEqual((run.returncode, run.stdout, run.stderr), (0, "", ""))


class Workflow(Case):
    def test_only_run_briefs_runs(self):
        path = str(self.brief("reader"))
        self.assertIn("only workflow", self.workflow(script="export const meta = {}"))
        self.assertIn("only workflow", self.workflow(name="other", args={"briefs": [path]}))
        self.assertIn("only workflow", self.workflow(name="rex-team:run-briefs", script="x", args={"briefs": [path]}))
        self.assertIn("takes args", self.workflow(name="rex-team:run-briefs", args={"briefs": []}))
        self.assertIn("model must be", self.workflow(name="rex-team:run-briefs", args={"briefs": [path], "model": "gpt"}))
        self.assertIsNone(self.workflow(name="rex-team:run-briefs", args={"briefs": [path], "model": "opus"}))

    def test_one_bad_brief_stops_them_all_and_uses_none(self):
        good, bad = self.brief("reader"), self.brief("reader", "items: [a]")
        args = {"briefs": [str(good), str(bad)]}
        self.assertIn("needs: question", self.workflow(name="rex-team:run-briefs", args=args))
        self.assertIsNone(self.workflow(name="rex-team:run-briefs", args=json.dumps({"briefs": [str(good)]})))

    def test_candidates_need_the_agent_tool(self):
        why = self.workflow(name="rex-team:run-briefs", args={"briefs": [str(self.brief("candidate"))]})
        self.assertIn("isolation: worktree", why)


class Writers(Case):
    def setUp(self):
        super().setUp()
        self.first = self.brief("writer")
        self.assertIsNone(self.start(self.first))

    def test_two_at_once_cannot_share_a_file(self):
        self.assertIn("edits " + str(self.repo / "src/a.ts"), self.start(self.brief("writer")))
        self.assertIsNone(self.start(self.brief("writer", "part: a\ncriteria: [1]\nedit: [src/b.ts]")))

    def test_nor_in_one_workflow(self):
        pair = [str(self.brief("writer", "part: a\ncriteria: [1]\nedit: [src/c.ts]")) for _ in range(2)]
        self.assertIn("at the same time", self.workflow(name="rex-team:run-briefs", args={"briefs": pair}))

    def test_finishing_frees_the_files(self):
        t = self.ran(self.first, 3)
        self.assertIn("at the same time", self.start(self.brief("writer")))
        self.hook("stop", agent_type="rex-team:writer", agent_transcript_path=str(t))
        self.assertIsNone(self.start(self.brief("writer")))

    def test_running_out_of_turns_frees_them_too(self):
        self.ran(self.first, b.turn_limit("writer"), under="workflows/wf_1")
        self.assertIsNone(self.start(self.brief("writer")))

    def test_a_killed_one_is_freed_by_hand(self):
        why = self.start(self.brief("writer"))
        done = re.search(r"python3 \S+ done \S+\.md", why).group(0).split()
        env = {**os.environ, "REX_TEAM_BRIEFS": str(self.briefs)}
        subprocess.run([sys.executable, "-B", *done[1:]], env=env, check=True)
        self.assertIsNone(self.start(self.brief("writer")))

    def test_another_session_starts_afresh(self):
        path = self.brief("writer")
        given = {"subagent_type": "rex-team:writer", "prompt": f"Read {path} and do it."}
        self.assertIsNone(self.hook("gate", session_id="restarted", tool_name="Agent", tool_input=given))


class Turns(Case):
    def told(self, turns, kind="reader", under="."):
        self.ran("x", turns, under=under)
        answer = self.hook("turns", agent_id="a0123456789abcdef", agent_type=f"rex-team:{kind}", tool_name="Bash")
        return answer and answer["additionalContext"]

    def test_a_subagent_is_told_when_its_turns_run_low(self):
        limit = b.turn_limit("reader")
        self.assertIsNone(self.told(5))
        self.assertIn(f"10 of your {limit} turns are left", self.told(limit - 10))
        self.assertIsNone(self.told(limit - 8))
        self.assertIn("Send your report now", self.told(limit - 3))
        self.assertIn("Send your report now", self.told(limit - 1, under="workflows/wf_1"))

    def test_the_session_itself_and_other_agents_are_not(self):
        self.ran("x", 39)
        self.assertIsNone(self.hook("turns", tool_name="Bash"))
        self.assertIsNone(self.hook("turns", agent_id="a0123456789abcdef", agent_type="web-fetch", tool_name="WebFetch"))


if __name__ == "__main__":
    unittest.main()
