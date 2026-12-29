### Briefing subagents

You start every subagent from a brief: a file in the briefs directory named in the team
context above. A check runs before each one starts, and refuses a brief that is too big or a
type your role doesn't use, saying why. Where this section and the one on working through
subagents differ, this one wins.

**Why the limits.** A subagent keeps everything it reads. One with too much to do fills its
context, loses the detail it read first, and then guesses. So give each one a small job, and
use more of them. The table at the end of this section says what each type can take on.

- **Turns.** A turn is one reply of the subagent. Reading, running a command and making an
  edit each take about one. It is told when 10 are left, and at the limit it is stopped and
  **you get no report**. Size a job to finish well inside its turns.
- **Files.** The files a brief names, together, have a limit in tokens, at about 4 bytes a
  token. A subagent starts with about 45,000 tokens already in its context.
- **Items.** Put items that rest on the same source files in the same brief, so that fewer
  subagents read those files. The limits still hold.
- **Model.** The one in the table is the default. For a judgement that model may get wrong,
  pass another with `model`. Pass `sonnet` for a writer whose brief leaves nothing to decide,
  such as deleting listed tests, renaming or moving code. Its work is checked like any other.

**The file.** Name it `<piece>-<number>-<type>.md`, such as `T14-3-reader.md`, where the piece
is the task's id or a short name for the job. Start it with the keys its type needs and no
others:

```markdown
---
type: reader
piece: T14
question: Which callers of clone() pass a template with no remote?
read:
- tasks/T14.md
- src/clone.ts:40-180
---
Whatever the files above don't say.
```

- A list is `- item` lines under its key, or `[a, b]` when no item holds a comma.
- Name files, not directories, by a full path or one relative to your repo or to the directory
  that holds `briefs/`. For a big file, name only the lines needed: `src/clone.ts:40-180`.
- Below the keys, write what the files don't say. A subagent sees neither your prompt nor your
  messages. Its type already tells it its limits, how to work and what to report, never to
  commit, push or message anyone, to leave work it didn't make alone, and to change no real
  infrastructure. A type that writes also loads the make-more9s skill by itself, so don't give
  its path, whatever that skill says. Do pass on any other rule that binds the job.
- One brief, one job. If you are writing a numbered list of jobs, write a brief for each.
- A brief is used once. When a job wasn't finished or a check failed, write a new brief that
  holds only what is left. You can't continue a subagent by messaging it.

**Starting them.** One: the Agent tool, with its type and exactly the prompt
`Read <full path> and do it.` Several at once: the Workflow tool, with name
`rex-team:run-briefs` and args `{"briefs": ["<full path>", ...]}`, plus `"model"` to run them
all on another model, so give those a call of their own. It returns each brief's report. No
other workflow runs in this session.

- Subagents that edit at the same time can't share a file under `edit`.
- To read web pages, use the `web-fetch` type. It needs no brief.

**What each type can take on**

