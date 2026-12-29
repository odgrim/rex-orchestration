# shellcheck shell=bash disable=SC2034
# devteam: a master that coordinates, plus an implementor, tester and reviewer.
#
# Sourced by bin/rex-team (bash 3.2 compatible: no associative arrays).
#
#   +-----------------+-----------------+
#   | master          | implementor     |
#   +-----------------+-----------------+
#   | tester          | reviewer        |
#   +-----------------+-----------------+
#
# Each role needs a prompt file next to this one: <role>.md. team-protocol.md is
# prepended to every role's prompt.

# The first role owns the session's initial pane and takes focus.
TEAM_ROLES=(master implementor tester reviewer)

# One line per role after the first: "role anchor direction ratio".
# Panes are created in this order, so an anchor must be created before it is used.
# direction: right | left | above | below. ratio: percent of the split the new pane gets.
TEAM_PLACE=(
  "implementor master      right 50"
  "tester      master      below 50"
  "reviewer    implementor below 50"
)

# The types of subagent each role may start ("role type..." lines). A role starts them only
# from brief files, and a hook in plugin/ refuses a job that is too big or a type that isn't
# listed. The limits are in plugin/scripts/briefs.py and plugin/agents/, and `up` adds them to
# the role's prompt. These roles also load the rest of plugin/, such as rex-team:arena.
TEAM_BRIEF_ROLES=(
  "master reader checker"
  "implementor reader writer checker verifier candidate"
  "tester reader checker writer verifier"
  "reviewer reader checker verifier"
)

# A shared scratchpad for plans, rules, task files, reports, briefs and the progress log, at
# <repo>/.rex-team/<team name>/ and ignored by git. See team-protocol.md.
TEAM_SCRATCHPAD=yes

# Files loaded into the sessions when they start and after a compaction ("file role..."
# lines; no roles means every role), so a summary can't lose the rules or the plan.
TEAM_RELOAD=("rules.md" "plan.md master")

# "role model" lines: the model a role's session starts on (claude --model). A role not
# listed uses your default model. The reviewer reads
# diffs against written criteria, which suits a cheaper model, and starts a stronger
# subagent for risky changes. master, the implementor and the tester (who runs the change
# and writes tests) stay on your default, which should be a strong model.
TEAM_MODELS=(
  "reviewer sonnet"
)

# Roles master can restart with a fresh session, through the respawn command named in
# its prompt. master starts a fresh implementor before each new piece, so the
# implementor never carries one piece's context into the next.
TEAM_RESPAWN_ROLES=(implementor)

# Run every session in ultracode mode. teams/ultracode.md, which says how to work that
# way, is then added to every prompt.
TEAM_ULTRACODE=yes

# The first prompt each session starts with. make-more9s runs only when a person or a
# launch command gives it, never from a teammate's message, so it goes here. It needs the
# more9s plugin.
team_role_start() {
  local how
  case "$1" in
    master) how="use your teammates to build and check, and subagents to research, plan and check" ;;
    implementor) how="use subagents to implement" ;;
    tester) how="use subagents to check and to write tests" ;;
    reviewer) how="use subagents to review" ;;
    *) return 0 ;;
  esac
  printf '/more9s:make-more9s %s, do no work yourself. ' "$how"
  if [ "$1" = master ]; then
    printf 'This is how to work, not a task: the user gives you that next.\n'
  else
    printf 'This is how to work, not a task: wait for master to send one.\n'
  fi
}
