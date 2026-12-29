# shellcheck shell=bash disable=SC2034
# multidev: a devteam across several repos. A master, tester and reviewer cover every
# repo, and each repo gets its own implementor.
#
# Sourced by bin/rex-team (bash 3.2 compatible: no associative arrays). Takes one or
# more repos:
#
#   rex-team up -n devteam-search multidev ~/dev/api ~/dev/web
#
#   +-----------------+-----------------+
#   | master          | <repo 1>        |
#   +-----------------+-----------------+
#   | tester          | <repo 2>        |
#   +-----------------+-----------------+
#   | reviewer        | <repo 3>        |
#   +-----------------+-----------------+
#
# An implementor's role name is its repo's directory name. Every implementor reads
# implementor.md.

TEAM_REPOS=many

# A shared scratchpad for plans, rules, task files, reports, briefs and the progress log, at
# <first repo>/.rex-team/<team name>/ and ignored by git. See team-protocol.md.
TEAM_SCRATCHPAD=yes

# Files loaded into the sessions when they start and after a compaction ("file role..."
# lines; no roles means every role), so a summary can't lose the rules or the plan.
TEAM_RELOAD=("rules.md" "plan.md master")

# "role model" lines: the model a role's session starts on (claude --model). A role not
# listed uses your default model, which should be a strong one. The reviewer reads
# diffs against written criteria, and starts a stronger subagent for risky changes.
TEAM_MODELS=("reviewer sonnet")

# The role name for repo $1: its directory name, made safe for a session name.
repo_role() { printf '%s' "${1##*/}" | tr -c 'A-Za-z0-9._-' '-'; }

# Called by bin/rex-team once REPOS holds the repos' absolute paths.
team_layout() {
  local n=${#REPOS[@]} i left role prev=""
  TEAM_ROLES=(master tester reviewer)
  TEAM_PLACE=()
  # The types of subagent each role may start ("role type..." lines), from brief files that a
  # hook in plugin/ checks. See teams/devteam/team.sh.
  TEAM_BRIEF_ROLES=(
    "master reader checker"
    "tester reader checker writer verifier"
    "reviewer reader checker verifier"
  )
  for i in "${!REPOS[@]}"; do
    role="$(repo_role "${REPOS[$i]}")"
    TEAM_ROLES+=("$role")
    TEAM_BRIEF_ROLES+=("$role reader writer checker verifier candidate")
    if [ "$i" -eq 0 ]; then
      # The first repo takes the whole right column; then the left column splits in three.
      TEAM_PLACE+=("$role master right 50")
      TEAM_PLACE+=("tester master below 67")
      TEAM_PLACE+=("reviewer tester below 50")
    else
      # Split the pane above so every repo pane ends up the same height: the new pane
      # gets all but one share of the space that is left.
      left=$((n - i + 1))
      TEAM_PLACE+=("$role $prev below $(((100 * (left - 1) + left / 2) / left))")
    fi
    prev=$role
  done
}

# master, tester and reviewer start in the first repo and can read the rest. Each
# implementor works in its own repo and can also reach the scratchpad.
team_role_dir() {
  local i
  case "$1" in
    master | tester | reviewer)
      printf '%s\n' "${REPOS[0]}"
      return 0
      ;;
  esac
  for i in "${!REPOS[@]}"; do
    if [ "$(repo_role "${REPOS[$i]}")" = "$1" ]; then
      printf '%s\n' "${REPOS[$i]}"
      return 0
    fi
  done
}

team_role_add_dirs() {
  case "$1" in
    master | tester | reviewer)
      if [ "${#REPOS[@]}" -gt 1 ]; then printf '%s\n' "${REPOS[@]:1}"; fi
      ;;
    # The first repo's implementor already has the scratchpad in its working directory.
    "$(repo_role "${REPOS[0]}")") ;;
    *) printf '%s\n' "$SCRATCHPAD" ;;
  esac
}

team_role_prompt() {
  case "$1" in
    master | tester | reviewer) printf '%s.md\n' "$1" ;;
    *) printf 'implementor.md\n' ;;
  esac
}

# Run every session in ultracode mode. teams/ultracode.md, which says how to work that
# way, is then added to every prompt.
TEAM_ULTRACODE=yes

# The first prompt each session starts with. make-more9s runs only when a person or a
# launch command gives it, never from a teammate's message, so it goes here. It needs the
# more9s plugin. Any role but master, tester and reviewer is a repo's implementor.
team_role_start() {
  local how
  case "$1" in
    master) how="use your teammates to build and check, and subagents to research, plan and check" ;;
    tester) how="use subagents to check and to write tests" ;;
    reviewer) how="use subagents to review" ;;
    *) how="use subagents to implement" ;;
  esac
  printf '/more9s:make-more9s %s, do no work yourself. ' "$how"
  if [ "$1" = master ]; then
    printf 'This is how to work, not a task: the user gives you that next.\n'
  else
    printf 'This is how to work, not a task: wait for master to send one.\n'
  fi
}
