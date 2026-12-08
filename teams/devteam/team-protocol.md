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

Open every pull request as a draft (`gh pr create --draft`). A draft is not ready for a
human to review. Only master marks it ready (`gh pr ready <number>`), and only once the
change is ready for human review: the tester's checks passed, the reviewer reports
nothing blocking, and the PR's CI checks are green (`gh pr checks <number>`). A new push
that needs fresh verification puts it back to draft (`gh pr ready --undo <number>`)
until that verification passes.
