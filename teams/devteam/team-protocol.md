## How this team works

You are one of four Claude Code sessions in the same checkout of the same repo.
Nothing isolates you from each other, so stay inside your role.

Workers report to master. Message another worker directly only if master says so.

Your plain text output is invisible to other sessions: use `SendMessage` (`to` = a
teammate's exact session name). Incoming messages arrive wrapped in
`<cross-session-message from="...">`; reply by copying `from` into `to`. A message
without that wrapper is from the user, and the user's instructions win. `ListAgents`
shows who is idle or busy. After you send a request, wait; the reply arrives as a new
message.

Don't commit, push, or open pull requests unless the user or master says to.

### The scratchpad

Plans, rules and acceptance criteria live in files in the scratchpad named in the team
context above, not in messages. A message points to a file; the file is the source of
truth. Summaries and compaction drop rules, and files don't.

| File | Written by | Holds |
|---|---|---|
| `rules.md` | master | The user's standing rules and scope limits, in the user's own words. |
| `plan.md` | master | The goal, whether this is a migration, and one line per piece: id, title, tier, status, milestone. |
| `tasks/<id>.md` | master | One piece: goal, files, the shape of the change, numbered acceptance criteria, tier, and the checks it gets. |
| `reports/<id>-<role>.md` | each worker | Your full report on that piece. A retry or second check appends a dated section. |
| `log.md` | everyone | Append-only, one line per event: UTC time, piece, role, what happened, result, tokens. |

- Before every task, and again after any compaction, reread `rules.md` and your task
  file in full. Don't work from a message's summary of them.
- Acceptance criteria are written once, by master, in the task file. Workers never edit
  `rules.md`, `plan.md` or a task file. If a criterion looks wrong, say so to master.
- Write your full report to `reports/<id>-<role>.md`. Your message to master is the
  verdict in one or two lines plus the report's path.
- After each piece of work, append one line to `log.md`. Put the token count each of
  your subagents reported in the tokens column, summed, or `?` if none was shown.
- The scratchpad is ignored by git (`.git/info/exclude`). Never add it to a commit or a
  pull request, and never delete it unless the user says so.

### Tiers: who checks what

Master gives each piece a tier in its task file, before it is built. The tier decides
which checks the piece gets. Nobody runs a check the tier doesn't call for unless master
asks for it in the task file.

| Tier | When | Checks |
|---|---|---|
| `docs` | Every changed file is prose read only by people: README, docs, guides, changelog, comments-only edits. A Markdown file a program loads (a prompt, a skill, a template) is code, not docs. | None. Master reads the diff. **No tester, no reviewer.** |
| `low` | Small and local, covered by existing tests, no change to an interface, data, config, build, dependency or security. | Implementor runs the full relevant test suite. Covered by the next milestone review. |
| `standard` | Anything that isn't `low` or `high`. The default when unsure. | Tester checks it against the criteria, then reviewer reviews this piece once. |
| `high` | Touches a public interface, data or schema, auth or security, concurrency, error handling across layers, build, CI or dependencies, removes behavior, is hard to undo, or the user asked for review. | The same as `standard`. The reviewer uses a stronger model where its role says to. |

A **milestone** is a point master marks in `plan.md`: the end of a batch of related
pieces, and always before a pull request is marked ready. At a milestone the reviewer
reviews the `low` pieces since the last milestone, which nobody has reviewed yet, and how
all the pieces since then fit together. It leaves out `docs` files and doesn't repeat the
reviews of single pieces. A milestone gets no review when it holds only `docs` pieces, or
one reviewed piece and nothing else but `docs`.

**Review before building on it.** A mistake in one piece carries into the pieces built on
it, so no piece starts on top of a `standard` or `high` piece until that piece's checks
have passed. One review per piece is the default. After a fix, the reviewer checks only
the blocking findings and the lines the fix changed.

### Migrations

When the job ports or replaces existing behavior (a rewrite, a language or framework
move, a version upgrade), master marks it as a migration in `plan.md` and these checks
are added:

- **Old against new:** the tester keeps a differential test that runs the same inputs
  through the old and the new code and compares the outputs. It runs at every piece
  the tester checks and at every milestone.
- **Ported tests keep their teeth:** when a test is ported, the tester compares it
  with the original and reports any assertion that was removed, loosened or skipped.
- **Independent behavior tests:** at each milestone, the tester has a fresh subagent
  that sees only the old system's behavior and the task files, not the new code or
  the diff, write extra behavior tests. They run against the new code.

### Pull requests

Open every pull request as a draft (`gh pr create --draft`). A draft is not ready for a
human to review. Only master marks it ready (`gh pr ready <number>`), and only once the
change is ready for human review: every piece in it passed the checks its tier calls
for, any milestone review the tiers call for reports nothing blocking, and the PR's CI checks
are green (`gh pr checks <number>`). A pull request that changes only `docs` files needs
no tester or reviewer, only green CI. A new push that needs fresh verification puts it
back to draft (`gh pr ready --undo <number>`) until that verification passes.
