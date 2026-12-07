# rex-orchestration

Scripts and prompts for running teams of Claude Code sessions in [Rex](https://www.superlogical.com/rex/docs) panes.

Rex builds the layout and Claude names each session. The sessions message each other
with Claude's own `SendMessage` and `ListAgents`. Each session's prompt lists its
teammates by name and explains how to use them.

## Quick start

```sh
bin/rex-team up devteam ~/dev/some/repo          # session "devteam-repo"
bin/rex-team up devteam ~/dev/some/repo my-name  # pick the name yourself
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
| implementor | Writes production code. The only one that edits non-test source. |
| tester | Writes and runs tests. Doesn't touch production code. |
| reviewer | Read-only review of the diff. Reports blocking issues and nits. |

Workers report to master, not to each other, unless master says otherwise.
All four share **one working tree**, so the role rules are what keep them from
overwriting each other.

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

## What each session is told

`up` writes one prompt per role to `${XDG_STATE_HOME:-~/.local/state}/rex-team/<name>/<role>.md`
and starts Claude with `--append-system-prompt-file` pointing at it. A prompt has three parts:

1. A header generated at launch: the session's own name, the repo, and every teammate's session name.
2. `teams/<class>/team-protocol.md`: how the team works and how to use `SendMessage` and `ListAgents`.
3. `teams/<class>/<role>.md`: what this role does and doesn't do.

Open the generated file to see exactly what a session was told. `down` deletes the directory.

## Adding a team class

Copy `teams/devteam` to `teams/<newclass>`, then edit:

- `team.sh`: `TEAM_ROLES` (the first role gets the initial pane and focus) and `TEAM_PLACE`
  (`role anchor direction ratio`, each anchor created earlier in the list).
- one `<role>.md` per role, and `team-protocol.md` for the shared rules.

`bin/rex-team up <newclass> <repo>` picks it up. No script changes needed.

## Notes

- `REX_TEAM_AGENT_CMD=echo bin/rex-team up ...` builds the layout and prints each launch
  command without starting Claude.
- Panes are plain shells that run `claude`, so quitting a session leaves a shell. Press
  Up and Enter to start it again.
- `down` kills every pane in the session, including any session mid-task.
- Sessions don't commit or push unless told to. The prompts say so.
- Cross-session messages need the receiving session's permission mode to allow them. All
  four sessions start with your default mode, so they match each other.
