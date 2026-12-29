#!/usr/bin/env python3
"""Starts every team class with a stand-in for rex, so no pane opens and no session runs, and
checks what each role was given.

    python3 tests/test_up.py
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "plugin/scripts"))
import briefs as b  # noqa: E402

REX = """#!/bin/sh
echo "$*" >>"$REX_LOG"
n=$(wc -l <"$REX_LOG" | tr -d ' ')
case "$1" in
  ls) echo '{"sessions":[]}' ;;
  new) echo "{\\"session_id\\":\\"s\\",\\"initial_windows\\":[{\\"block_ids\\":[\\"b$n\\"]}]}" ;;
  split) echo "{\\"block_ids\\":[\\"b$n\\"]}" ;;
esac
"""


class Up(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.tmp = Path(tmp.name).resolve()
        (cls.tmp / "bin").mkdir()
        (cls.tmp / "bin/rex").write_text(REX)
        (cls.tmp / "bin/rex").chmod(0o755)
        cls.classes = sorted(p.parent.name for p in ROOT.glob("teams/*/team.sh"))
        with ThreadPoolExecutor() as pool:
            cls.runs = dict(zip(cls.classes, pool.map(cls.up, cls.classes)))

    @classmethod
    def up(cls, name):
        many = "TEAM_REPOS=many" in (ROOT / f"teams/{name}/team.sh").read_text()
        repos = [cls.tmp / name / r for r in (("api", "web") if many else ("api",))]
        for r in repos:
            r.mkdir(parents=True)
            subprocess.run(["git", "init", "-q", r], check=True)
        env = {**os.environ, "PATH": f"{cls.tmp}/bin:{os.environ['PATH']}", "XDG_STATE_HOME": f"{cls.tmp}/state",
               "XDG_DATA_HOME": f"{cls.tmp}/data", "REX_TEAM_AGENT_CMD": "echo", "REX_LOG": f"{cls.tmp}/{name}.log"}
        run = subprocess.run([ROOT / "bin/rex-team", "up", "-n", f"t-{name}", name, *repos], env=env, capture_output=True, text=True)
        return run, repos

    def roles(self):
        for name in self.classes:
            for prompt in sorted((self.tmp / f"state/rex-team/t-{name}").glob("*.md")):
                yield name, prompt.stem, prompt.read_text(), json.loads(prompt.with_suffix(".settings.json").read_text())

    def test_every_class_starts_and_leaves_its_repos_clean(self):
        for name, (run, repos) in self.runs.items():
            with self.subTest(name):
                self.assertEqual(run.returncode, 0, run.stderr)
                for r in repos:
                    self.assertEqual(subprocess.run(["git", "-C", r, "status", "--short"], capture_output=True, text=True).stdout, "")

    def test_every_role_is_told_the_limits_of_the_types_it_may_start(self):
        for name, role, prompt, settings in self.roles():
            with self.subTest(f"{name} {role}"):
                types = settings["env"]["REX_TEAM_TYPES"].split()
                self.assertTrue(types)
                self.assertIn(b.types_text(types), prompt)
                self.assertTrue(Path(settings["env"]["REX_TEAM_BRIEFS"]).is_dir())
                self.assertIn(f"briefs for subagents go in `{settings['env']['REX_TEAM_BRIEFS']}`", prompt)
                self.assertRegex((self.tmp / f"{name}.log").read_text(), rf"-n t-{name}-{role} .*--plugin-dir")

    def test_roles_that_change_no_repo_cannot_start_a_writer(self):
        for name, role, _, settings in self.roles():
            types = settings["env"]["REX_TEAM_TYPES"].split()
            if name == "debug" or role in ("master", "reviewer", "designer", "researcher"):
                with self.subTest(f"{name} {role}"):
                    self.assertFalse({"writer", "candidate"} & set(types))

    def test_the_researcher_keeps_its_briefs_away_from_the_design(self):
        settings = json.loads((self.tmp / "state/rex-team/t-uxteam/researcher.settings.json").read_text())
        self.assertTrue(settings["env"]["REX_TEAM_BRIEFS"].endswith("/t-uxteam/research/briefs/researcher"))

    def test_the_readme_table_has_every_type_and_its_turns(self):
        readme = (ROOT / "README.md").read_text()
        for kind in b.KINDS:
            with self.subTest(kind):
                row = re.search(rf"^\| `{kind}` \|.*$", readme, re.M)
                self.assertIsNotNone(row)
                self.assertIn(f"| {b.turn_limit(kind)} |", row.group(0))


if __name__ == "__main__":
    unittest.main()
