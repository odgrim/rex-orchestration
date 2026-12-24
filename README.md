# rex-orchestration

Scripts and prompts for running teams of Claude Code sessions in [Rex](https://www.superlogical.com/rex/docs) panes.

Rex builds the layout and Claude names each session. The sessions message each other
with Claude's own `SendMessage` and `ListAgents`. Each session's prompt lists its
teammates by name and explains how to use them.

## Quick start

```sh
bin/rex-team up devteam ~/dev/some/repo          # session "devteam-repo"
bin/rex-team up devteam ~/dev/some/repo my-name  # pick the name yourself
bin/rex-team up -n debug-login debug ~/dev/web ~/dev/api  # one debugger per repo
bin/rex-team up -n ux-onboarding uxteam ~/dev/cli ~/dev/docs  # design and prototype
bin/rex-team down devteam-repo                   # kill the Rex session
```

`up` creates a Rex session rooted in the repo and starts one Claude Code session per pane.
It doesn't switch your Rex app to the new session. Select it yourself, then talk to the
**master** pane (top left).

To run it from anywhere, link it onto your `PATH`: `ln -s "$PWD/bin/rex-team" ~/bin/rex-team`.

## devteam

```
+-----------------+-----------------+
| master          | implementor     |
+-----------------+-----------------+
| tester          | reviewer        |
+-----------------+-----------------+
```

| Role | Does |
|---|---|
| master | Plans, delegates, checks the tree, reports to you. Doesn't edit files. |
| implementor | Writes production code, giving each task to fresh subagents. master restarts its session before each new piece. When it judges a task has more than one reasonable design, it runs the `rex-team:arena` skill (see [Skills](#skills)). The only one that edits non-test source. |
| tester | The independent check on each `standard` or `high` piece, through fresh subagents: reviews the diff, runs the change, adds the missing tests. Doesn't touch production code. |
| reviewer | Read-only second review of `high` pieces, and of milestones, through fresh subagents on Sonnet (Opus for risky changes). Reports blocking issues and nits. |

Workers report to master, not to each other, unless master says otherwise.
All four share **one working tree**, so the role rules are what keep them from
overwriting each other.

**Scratchpad.** Plans, rules and acceptance criteria live in files, not in messages:
`<repo>/.rex-team/<name>/` holds `rules.md` (your standing rules, in your words),
`plan.md`, one `tasks/<id>.md` per piece with its acceptance criteria, each worker's
`reports/`, and an append-only `log.md` with tokens per piece. Messages point to these
files. `up` creates the directory and adds `.rex-team/` to the repo's
`.git/info/exclude`, so it never lands in a commit. `down` leaves it in place, so a
team you start again with the same name picks up where it stopped. Delete it yourself
when the job is done.

`up` also adds a Claude Code hook that loads `rules.md` into every session, and `plan.md`
into master's, at the start and after each compaction. A summary can't lose them, and a
restarted master finds the unfinished plan and asks whether to resume it.

**Fresh implementor per piece.** The implementor's pane runs its session in a loop.
`up` writes a `respawn` command to the team's state directory and names it in master's
prompt. Before each new piece, master runs `respawn implementor`: it marks the pane,
sends the session `/exit`, and the loop starts a fresh session with the same name and
prompt. Quitting the implementor by hand still leaves a shell, as in the other panes.

**Tiers.** master gives every piece a tier before it is built, and the tier decides who
checks it:

| Tier | Checks |
|---|---|
| `docs` | None. Changes to docs or comments get no tester, no reviewer and no test runs. |
| `low` | The implementor runs the full test suite. |
| `standard` | The tester reviews the diff, runs the change and adds the missing tests. |
| `high` | The same, then a separate review by the reviewer, on Opus where it touches security, auth, data loss or concurrency. |

No piece starts on top of a `standard` or `high` piece until that piece's checks pass. At
milestones master marks in the plan, and before a pull request is marked ready, the
reviewer covers the `low` pieces and how all the pieces fit together. For a migration, the
tester also tests old against new, checks ported tests for weakened assertions, and at each
milestone has an independent subagent write behavior tests from the old system alone.

## debug

```
+-----------------+-----------------+
| master          | <repo 1>        |
|                 +-----------------+
+-----------------+ <repo 2>        |
| verifier        +-----------------+
|                 | <repo 3>        |
+-----------------+-----------------+
```

For a problem that crosses repos. Give it any number of repos; each gets its own
debugger session, stacked down the right side in the order you list them.

| Role | Does |
|---|---|
| master | Pins down the symptom and versions, asks each debugger about its repo, reports to you. Doesn't edit files. |
| one debugger per repo | Researches its own repo at the ref you actually run. The role is named after the repo's directory. |
| verifier | Re-checks each finding against the source as it arrives, before anyone builds on it, through fresh subagents: confirmed, refuted or unverified. |

The whole team is read-only. Nobody edits, commits or switches branches, and nobody
runs anything that changes real infrastructure. Read-only calls against a real account
or cluster wait for your go-ahead. master and the verifier start in the first repo and
can read the others (`claude --add-dir`).

## multidev

```
+-----------------+-----------------+
| master          | <repo 1>        |
+-----------------+-----------------+
| tester          | <repo 2>        |
+-----------------+-----------------+
| reviewer        | <repo 3>        |
+-----------------+-----------------+
```

devteam across several repos, for a change that spans them:

```sh
bin/rex-team up -n devteam-search multidev ~/dev/api ~/dev/web
```

| Role | Does |
|---|---|
| master | Plans the change repo by repo, settles the interface and the pinned ref between a producer and its consumers, delegates, reports to you. Doesn't edit files. |
| one implementor per repo | Writes production code in its own repo only, through subagents, with the `rex-team:arena` skill. The role is named after the repo's directory. |
| tester | The independent check on each piece, as in devteam, in any repo. Checks each consumer against the producer's changed version. |
| reviewer | Read-only second review of `high` pieces, and of milestones, including the seams between repos. |

master, tester and reviewer start in the first repo and can read the others. Nobody
switches branches, stashes or discards work the team didn't make, nobody runs anything
that changes real infrastructure, and read-only calls against a real account wait for
your go-ahead. Pull requests open as drafts, as in devteam.

multidev uses devteam's tiers and scratchpad. The scratchpad is in the first repo, at
`<first repo>/.rex-team/<name>/`, and every session can reach it.

## uxteam

```
+-----------------+-----------------+
| master          | designer        |
|                 +-----------------+
|                 | writer          |
|                 +-----------------+
|                 | researcher      |
|                 +-----------------+
|                 | <repo 1>        |
|                 +-----------------+
|                 | <repo 2>        |
+-----------------+-----------------+
```

A UX and developer-experience team for a CLI, API, config, docs or web UI, across one or
more repos:

```sh
bin/rex-team up -n ux-onboarding uxteam ~/dev/cli ~/dev/docs
```

It finds where users struggle, designs a fix, builds a prototype and tests it again with
new participants. It ends with a `ux/<topic>` branch in each repo and a handoff for
devteam or multidev to turn into production code.

| Role | Model | Does |
|---|---|---|
| master | Opus | Design lead. Writes the brief (users, tasks, measures, compatibility constraints), chooses among the designs, takes product decisions to you, writes the handoff. Doesn't edit the repos. |
| designer | Fable | Brings 2 or 3 options with their tradeoffs, shown as CLI transcripts, before-and-after config or API calls, or HTML mockups. Then writes the spec. Doesn't edit the repos. |
| writer | Opus | Names, help text, error messages and docs: a terminology list and a copy deck the prototypers apply verbatim. In the repos it edits documentation only. |
| researcher | Opus | Tests the product from the outside. It never reads the source, the design or the copy. It sends tasks to participants (fresh Sonnet subagents that have never seen the product), has other fresh subagents review usability and accessibility, and reports findings by severity. |
| one prototyper per repo | Sonnet | Builds the chosen design on the prototype branch through subagents, takes shortcuts where users won't see them and lists each one, has a fresh subagent check the build against the spec and copy, and commits when master says. The role is named after the repo's directory. |

The models follow what leaves the team as is. The design, the copy and the findings
that drive the decisions get the stronger models. The prototypes, which the dev team
rebuilds, get Sonnet. The designer gets Fable because its options decide the result more
than any other role's work. The participants run on Sonnet because a capable user stands
in for real users better than the strongest model, which works its way past friction a
person would stop at. To change a role's model, edit `TEAM_MODELS` in
`team_layout` in `teams/uxteam/team.sh`.

The team shares a workspace, `~/.local/share/rex-team/<name>`, that `down` leaves in
place. It holds `brief.md`, `research/`, `design/`, `copy/` and `handoff.md`. The
researcher works in `research/` and can reach no repo. Only master messages it, so it
never learns what the team intends. `brief.md` is loaded into every other session at the
start and after a compaction. master, designer and writer start in the first repo
and can reach the others. Nobody pushes or opens pull requests unless you say so. The
rules on real infrastructure are the same as multidev's, and participants never use a
real account.

## Names

For `rex-team up devteam ~/dev/foo`:

| Thing | Name |
|---|---|
| Rex session | `devteam-foo` |
| Rex tab | `Team` |
| Rex pane labels | `master`, `implementor`, `tester`, `reviewer` |
| Claude sessions (`claude -n`) | `devteam-foo-master`, `devteam-foo-implementor`, ... |

`ListAgents` in any Claude session on the machine shows these names, and
`SendMessage` addresses them.

## Ultracode

Every class here runs its sessions in Claude Code's ultracode mode (`TEAM_ULTRACODE=yes`),
so a session answers each substantive task with a workflow of subagents. No session does
hands-on work: subagents research, build and check, and the session briefs them and
decides. `teams/ultracode.md` says how, and `up` adds it to every prompt.

`up` also opens each session with a slash command that sets how it works, such as this one
for an implementor:

```
/more9s:make-more9s use subagents to implement, do no work yourself.
```

That skill runs only when a person or a launch command gives it, so master can't pass it on
in a message. It needs the [more9s](https://github.com/odgrim/more9s) plugin on the machine
the team runs on. uxteam's researcher gets no opening command, because it must stay blind to
the product.

Expect a team to use many more tokens this way. `rex-team tokens` shows how many. To turn
it off for a class, remove `TEAM_ULTRACODE` and `team_role_start` from its `team.sh`. For
one running session, type `/effort ultracode off`.

## What a team cost

```sh
bin/rex-team tokens                        # list the teams with transcripts on this machine
bin/rex-team tokens devteam-foo            # tokens and cost by role, piece and model
bin/rex-team tokens devteam-foo --since 2026-12-21 --json
```

It reads Claude Code's own transcripts, so it works while a team runs and after `down`, and
counts everything: each session, its subagents and its compactions. It needs `python3`.

- **Cost** is the list API price of the tokens, not what a subscription is charged. Prices
  are in a table at the top of `bin/rex-team-tokens`; a model that isn't in it shows `?`.
- **By piece:** a worker's use counts toward the last piece master messaged it about, which
  the script finds from ids such as `T01`. This is an estimate. master's own use is listed as
  coordination. For a team with other ids, pass `--ids`, such as `--ids 'U[0-9]+'`.
- **Compactions and peak context** show which sessions fill up.
- Teams started again with the same name are added together. Use `--since` and `--until` to
  separate them.
- For a team on a host, run it on that host.

## What each session is told

`up` writes one prompt per role to `${XDG_STATE_HOME:-~/.local/state}/rex-team/<name>/<role>.md`
and starts Claude with `--append-system-prompt-file` pointing at it. A prompt has these parts:

1. A header generated at launch: the session's own name, the repo, the team's scratchpad and workspace if the class has them, and every teammate's session name.
2. `teams/<class>/team-protocol.md`: how the team works and how to use `SendMessage` and `ListAgents`.
3. `teams/ultracode.md`, if the class runs in ultracode: how to work through subagents.
4. `teams/<class>/<role>.md`: what this role does and doesn't do.

Open the generated file to see exactly what a session was told. `down` deletes the directory.

## Skills

`plugin/` is a Claude Code plugin named `rex-team`. `up` loads it (`claude --plugin-dir`)
into the roles a class lists in `TEAM_PLUGIN_ROLES`, from a copy in the team's state
directory, so a running team keeps the version it started with. devteam loads it into
the implementor only.

| Skill | Does |
|---|---|
| `rex-team:arena` | Builds competing solutions to one task: three candidates on Fable, Opus and Sonnet, each in its own worktree from a snapshot of the shared tree. A judge that doesn't know which model wrote which scores them against a rubric. The best one lands in the working tree with the strongest parts of the others grafted on, and the candidate worktrees are removed. Costs several times a single run. |

To use the skills in any other session: `claude --plugin-dir <path to this repo>/plugin`.
Check the plugin after a change with `claude plugin validate plugin`.

## Adding a team class

Copy `teams/devteam` to `teams/<newclass>`, then edit:

- `team.sh`: `TEAM_ROLES` (the first role gets the initial pane and focus) and `TEAM_PLACE`
  (`role anchor direction ratio`, each anchor created earlier in the list).
- one `<role>.md` per role, and `team-protocol.md` for the shared rules.

`bin/rex-team up <newclass> <repo>` picks it up. No script changes needed.

A class can also work across several repos, as `debug` does. Its `team.sh` sets
`TEAM_REPOS=many`, so `up` takes a list of repos and the team name only with `-n`. It
builds its roles from `REPOS` in a `team_layout` function. It can also define
`team_role_dir`, `team_role_prompt` and `team_role_add_dirs` to give a role its own
directory, prompt file and extra readable directories. See `teams/debug/team.sh`.

To give roles the skills in `plugin/`, list them in `TEAM_PLUGIN_ROLES` in `team.sh`.

To start a role on a particular model, add a `"role model"` line to `TEAM_MODELS` in
`team.sh` (passed as `claude --model`). Roles not listed use your default model. A class
whose roles depend on its repos can fill `TEAM_MODELS` in `team_layout`, as uxteam does.

To run a class in [ultracode](#ultracode), set `TEAM_ULTRACODE=yes` in `team.sh`. To open
sessions with a first prompt, define `team_role_start`, which prints the prompt for the role
it is given, or nothing. It can be a slash command. A restarted session gets it again.

To let the first role restart a role's session, list the role in `TEAM_RESPAWN_ROLES` in
`team.sh`. `up` then writes `<state dir>/respawn` and names it in the first role's prompt.

To give the team a shared scratchpad at `<first repo>/.rex-team/<name>/`, set
`TEAM_SCRATCHPAD=yes` in `team.sh`. Its prompts then say what goes in it. `team.sh` can use
`$SCRATCHPAD` in `team_role_add_dirs`.

To load shared files into sessions when they start and after a compaction, list them in
`TEAM_RELOAD` as `"file role..."` lines (no roles means every role). Files are relative to
the scratchpad, or to the workspace if the class has no scratchpad. `up` writes the hooks
to `<state dir>/<role>.settings.json`, with the ultracode setting if the class has it, and
passes it with `claude --settings`. Claude Code
cuts a hook's output off at 10,000 characters, so keep these files short.

A class that sets `TEAM_WORKSPACE=1` gets a directory the whole team shares and that
outlives it: `~/.local/share/rex-team/<name>`, or `~/.local/share/rex-team-<name>` on a
host. `down` leaves it, and a later team of the same name picks it up. `team.sh` can use
`$WORKSPACE` in `team_role_dir` and `team_role_add_dirs`. `up` creates any role
directory inside it, and every prompt names it. See `teams/uxteam/team.sh`.

A class written for one particular repo can stay on your machine: keep it under `teams/`
and list its directory in `.git/info/exclude`, so git ignores it and `up` still finds it.

## Rex config

`config/rex/init.lua` is a Rex config: tmux-style keybindings on a `ctrl+a` prefix. Rex
reads `~/.config/rex/init.lua`, so link that path to this file:

```sh
mkdir -p ~/.config/rex
ln -sf "$PWD/config/rex/init.lua" ~/.config/rex/init.lua
rex config check    # what Rex loaded
rex config reload   # apply an edit to a running Rex
```

## Notes

- `REX_TEAM_AGENT_CMD=echo bin/rex-team up ...` builds the layout and prints each launch
  command without starting Claude.
- Panes are plain shells that run `claude`, so quitting a session leaves a shell. Press
  Up and Enter to start it again.
- `down` kills every pane in the session, including any session mid-task.
- Sessions don't commit or push unless told to. The prompts say so.
- devteam opens pull requests as drafts. master marks one ready (`gh pr ready`) once every
  piece passed the checks its tier calls for, any milestone review it needs reports
  nothing blocking and CI is green, then tells you it's ready for your review. A
  docs-only pull request needs only green CI.
- Cross-session messages need the receiving session's permission mode to allow them. All
  four sessions start with your default mode, so they match each other.
