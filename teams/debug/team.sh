# shellcheck shell=bash disable=SC2034
# debug: a master, one debugger per repo, and a verifier that checks their findings.
#
# Sourced by bin/rex-team (bash 3.2 compatible: no associative arrays). Takes one or
# more repos, and each one gets a debugger session working in it:
#
#   rex-team up -n debug-login debug ~/dev/web ~/dev/api
#
#   +-----------------+-----------------+
#   | master          | <repo 1>        |
#   |                 +-----------------+
#   +-----------------+ <repo 2>        |
#   | verifier        +-----------------+
#   |                 | <repo 3>        |
#   +-----------------+-----------------+
#
# A debugger's role name is its repo's directory name. Every debugger reads debugger.md.

TEAM_REPOS=many

# A directory outside the repos, which the team leaves as it found them, for the subagents'
# briefs and for evidence too long for a message.
TEAM_WORKSPACE=1

# Called by bin/rex-team once REPOS holds the repos' absolute paths.
team_layout() {
  local n=${#REPOS[@]} i left role prev=""
  TEAM_ROLES=(master verifier)
  TEAM_PLACE=()
  # The types of subagent each role may start ("role type..." lines), from brief files that a
  # hook in plugin/ checks. See teams/devteam/team.sh. None of these edits a repo.
  TEAM_BRIEF_ROLES=("master reader" "verifier verifier reader")
  for i in "${!REPOS[@]}"; do
    role="$(printf '%s' "${REPOS[$i]##*/}" | tr -c 'A-Za-z0-9._-' '-')"
    TEAM_ROLES+=("$role")
    TEAM_BRIEF_ROLES+=("$role reader investigator verifier")
    if [ "$i" -eq 0 ]; then
      # The first repo takes the whole right column; then master and verifier split the left.
      TEAM_PLACE+=("$role master right 50")
      TEAM_PLACE+=("verifier master below 50")
    else
      # Split the pane above so every repo pane ends up the same height: the new pane
      # gets all but one share of the space that is left.
      left=$((n - i + 1))
      TEAM_PLACE+=("$role $prev below $(((100 * (left - 1) + left / 2) / left))")
    fi
    prev=$role
  done
}

# master and verifier start in the first repo and can read the rest. Each debugger
# works in its own repo. All of them reach the workspace.
team_role_dir() {
  local i
  case "$1" in
    master | verifier)
      printf '%s\n' "${REPOS[0]}"
      return 0
      ;;
  esac
  for i in "${!REPOS[@]}"; do
    if [ "$(printf '%s' "${REPOS[$i]##*/}" | tr -c 'A-Za-z0-9._-' '-')" = "$1" ]; then
      printf '%s\n' "${REPOS[$i]}"
      return 0
    fi
  done
}

team_role_add_dirs() {
  case "$1" in
    master | verifier)
      if [ "${#REPOS[@]}" -gt 1 ]; then printf '%s\n' "${REPOS[@]:1}"; fi
      ;;
  esac
  printf '%s\n' "$WORKSPACE"
}

team_role_prompt() {
  case "$1" in
    master | verifier) printf '%s.md\n' "$1" ;;
    *) printf 'debugger.md\n' ;;
  esac
}

# Run every session in ultracode mode. teams/ultracode.md, which says how to work that
# way, is then added to every prompt.
TEAM_ULTRACODE=yes

# The first prompt each session starts with. make-more9s runs only when a person or a
# launch command gives it, never from a teammate's message, so it goes here. It needs the
# more9s plugin. Any role but master and verifier is a repo's debugger.
team_role_start() {
  local how
  case "$1" in
    master) how="use your teammates to investigate and verify, and subagents to research, plan and check" ;;
    verifier) how="use subagents to verify" ;;
    *) how="use subagents to investigate" ;;
  esac
  printf '/more9s:make-more9s %s, do no work yourself. ' "$how"
  if [ "$1" = master ]; then
    printf 'This is how to work, not a task: the user gives you that next.\n'
  else
    printf 'This is how to work, not a task: wait for master to send one.\n'
  fi
}
