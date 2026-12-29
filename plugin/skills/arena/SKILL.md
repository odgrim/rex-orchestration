---
name: arena
description: Build competing solutions to one coding task in parallel, each on a different model in its own git worktree, have a blind judge score them against a rubric, and land the best one with the strongest parts of the others grafted in. Use when a task admits more than one reasonable design and a wrong pick would be costly to undo, or when asked for an arena or to compare approaches by building them. Not for small or obvious changes.
---

# Arena

Three candidates build the same change from the same brief, each in its own worktree on
a different model. A judge that doesn't know which model wrote which scores them against
a rubric. You pick a base, graft the best of the others onto it, and land the result in
your working tree.

An arena costs several times a single attempt. It pays off when the task admits more
than one reasonable design (where errors are handled, which layer owns the logic, a new
abstraction or none) and a wrong pick would be costly to undo. For a small or obvious
change, skip it and do the task directly.

## 1. Frame

Write one brief that every candidate gets unchanged, so the brief is the contract. It
stands alone, since candidates see none of your context: the goal, the files, the
acceptance criteria, the checks to run, and any rules your role puts on edits, such as
which files you may touch.

If your prompt has you brief subagents from files, this is one `candidate` brief, which all
three candidates may use. Its keys are `type`, `piece`, `part` and `read`, with the snapshot
from step 2 in its text. Otherwise the brief is the text you give each candidate.

Then write a rubric of 3 to 6 criteria you can grade this task on, such as meets the
acceptance criteria, smallest diff, fits the existing patterns, one owner for each piece
of state. Candidates never see the rubric.

## 2. Snapshot

Candidates start from your working tree as it is now, uncommitted and untracked work
included. Record it as a commit object. This leaves the branch, the index and the
working tree untouched:

```sh
idx=$(mktemp); cp "$(git rev-parse --git-path index)" "$idx"
GIT_INDEX_FILE=$idx git add -A
snap=$(git commit-tree "$(GIT_INDEX_FILE=$idx git write-tree)" -p HEAD -m "arena base")
rm "$idx"; echo "$snap"
```

## 3. Fan out

In one message, spawn three `rex-team:candidate` subagents with `isolation: "worktree"`,
one each on `model: "fable"`, `"opus"` and `"sonnet"`, labelled A, B and C. If a model
is unavailable, use another and say so. Each gets the brief, with `<snap>` in it. The
candidate type already tells them to start from that commit, set up the worktree, commit
there, and report their path, branch, checks and rationale. A candidate has 100 turns and
returns nothing if it runs out, so a task too big for one agent is too big for an arena.

If a candidate produces nothing, continue with the rest and note the dropout.

## 4. Judge

Spawn one `rex-team:checker` subagent, on a model other than your own. In a `checker` brief,
leave out `criteria` and list the files the candidates changed under `diff`. Give it the
task, the rubric, and each candidate's label and branch, to read with
`git diff <snap> <branch>`. Don't say which model wrote which. It scores every candidate
on every criterion, recommends a base, and edits no files.

## 5. Pick

While the judge works, read every candidate's full diff and score each one criterion by
criterion, not on overall feel. Agreement with the judge confirms the pick. On
disagreement, reread both rationales before you decide.

Pick the base a later maintainer can extend most easily without breaking it. On a tie,
take the smaller API or the cleaner boundary.

If the candidates converge on one shape, that is strong agreement: take it and skip the
graft. If they diverge wildly, the brief was underspecified. Sharpen it, asking whoever
gave you the task when it is a product decision, and rerun. Never average divergent
designs.

## 6. Graft

Land the base in your working tree yourself, with
`git diff <snap> <base-branch> | git apply`. If the tree has moved since the snapshot and it
doesn't apply, a `rex-team:writer` resolves it by hand.

From each losing candidate, take the one or two things worth keeping, if any. A writer ports
each graft by hand, so the result reads as one design rather than pasted hunks.

## 7. Verify and clean up

Read the landed diff yourself and run the checks. Then, for each candidate, run
`git worktree remove --force <path>` and `git branch -D <branch>`. Remove only what this
arena created.

## Report

The base and why, the judge's verdict and whether it matched yours, each graft and its
source, what you rejected and why, any convergence or dropout, and the checks with their
results.
