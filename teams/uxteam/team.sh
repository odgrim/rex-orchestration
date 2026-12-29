# shellcheck shell=bash disable=SC2034
# uxteam: a UX and developer-experience team across one or more repos. A design lead,
# designer, writer and researcher cover every repo, and each repo gets its own prototyper.
# The team finds where users struggle, designs a fix, prototypes it and re-tests it. It
# ends with a prototype branch in each repo and a handoff that devteam or multidev turns
# into production code.
#
# Sourced by bin/rex-team (bash 3.2 compatible: no associative arrays). Takes one or
# more repos:
#
#   rex-team up -n ux-onboarding uxteam ~/dev/cli ~/dev/docs
#
#   +-----------------+-----------------+
#   | master          | designer        |
#   |                 +-----------------+
#   |                 | writer          |
#   |                 +-----------------+
#   |                 | researcher      |
#   |                 +-----------------+
#   |                 | <repo 1>        |
#   |                 +-----------------+
#   |                 | <repo 2>        |
#   +-----------------+-----------------+
#
# master has the left column to itself. Everyone it delegates to is stacked down the
# right, at equal heights: designer, writer, researcher, then one prototyper per repo in
# the order the repos are given. A prototyper's role name is its repo's directory name.
# Every prototyper reads prototyper.md.
#
# The team shares a workspace (see TEAM_WORKSPACE in bin/rex-team) that holds the brief,
# the research, the design, the copy and the handoff, and that outlives the team. The
# researcher works inside it and reads no repo, so it meets the product as users do.

TEAM_REPOS=many
TEAM_WORKSPACE=1

# The role name for repo $1: its directory name, made safe for a session name.
repo_role() { printf '%s' "${1##*/}" | tr -c 'A-Za-z0-9._-' '-'; }

# Called by bin/rex-team once REPOS holds the repos' absolute paths.
team_layout() {
  local n i left role prev="" right=(designer writer researcher)
  for i in "${!REPOS[@]}"; do right+=("$(repo_role "${REPOS[$i]}")"); done
  n=${#right[@]}
  TEAM_ROLES=(master "${right[@]}")
  TEAM_PLACE=()
  # The types of subagent each role may start ("role type..." lines), from brief files that a
  # hook in plugin/ checks. See teams/devteam/team.sh.
  TEAM_BRIEF_ROLES=(
    "master reader checker"
    "designer reader drafter checker"
    "writer reader drafter writer checker"
    "researcher participant expert reader verifier"
  )
  for i in "${!REPOS[@]}"; do TEAM_BRIEF_ROLES+=("$(repo_role "${REPOS[$i]}") reader writer checker"); done
  for i in "${!right[@]}"; do
    role=${right[$i]}
    if [ "$i" -eq 0 ]; then
      # The first worker takes the whole right column.
      TEAM_PLACE+=("$role master right 50")
    else
      # Split the pane above so every worker ends up the same height: the new pane gets
      # all but one share of the space that is left.
      left=$((n - i + 1))
      TEAM_PLACE+=("$role $prev below $(((100 * (left - 1) + left / 2) / left))")
    fi
    prev=$role
  done

  # Each role's model ("role model" lines). The design and the findings the decisions rest
  # on get a stronger model. The copy, which new participants try out in the prototype, and
  # the prototypes, which the dev team rebuilds, get a cheaper one, and so do the subagents
  # of those roles, which inherit it.
  TEAM_MODELS=("master opus" "designer fable" "writer sonnet" "researcher opus")
  for i in "${!REPOS[@]}"; do TEAM_MODELS+=("$(repo_role "${REPOS[$i]}") sonnet"); done

  # The brief is loaded into these sessions when they start and after a compaction. The
  # researcher is left out: it must not learn what the team intends.
  TEAM_RELOAD=("brief.md master designer writer")
  for i in "${!REPOS[@]}"; do TEAM_RELOAD[0]+=" $(repo_role "${REPOS[$i]}")"; done
}

# Run every session in ultracode mode. teams/ultracode.md, which says how to work that
# way, is then added to every prompt.
TEAM_ULTRACODE=yes

# The first prompt each session starts with. make-more9s runs only when a person or a
# launch command gives it, never from a teammate's message, so it goes here. It needs the
# more9s plugin. The researcher gets none: make-more9s pushes a session to look things up,
# and the researcher must stay blind to the product.
team_role_start() {
  local how
  case "$1" in
    master) how="use your teammates to test, design, write and build, and subagents to research, plan and check" ;;
    designer) how="use subagents to research and to draft options" ;;
    writer) how="use subagents to research and to draft" ;;
    researcher) return 0 ;;
    *) how="use subagents to build and check the prototype" ;;
  esac
  printf '/more9s:make-more9s %s, do no work yourself. ' "$how"
  if [ "$1" = master ]; then
    printf 'This is how to work, not a task: the user gives you that next.\n'
  else
    printf 'This is how to work, not a task: wait for master to send one.\n'
  fi
}

# master, designer and writer start in the first repo. The researcher starts in the
# workspace, outside every repo. Each prototyper works in its own repo.
team_role_dir() {
  local i
  case "$1" in
    master | designer | writer)
      printf '%s\n' "${REPOS[0]}"
      return 0
      ;;
    researcher)
      printf '%s\n' "$WORKSPACE/research"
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

# The researcher's briefs stay in its own directory, since it reads nothing else in the
# workspace.
team_role_files() {
  case "$1" in
    researcher) printf '%s\n' "$WORKSPACE/research" ;;
    *) printf '%s\n' "$WORKSPACE" ;;
  esac
}

# Everyone but the researcher reaches the workspace. master, designer and writer also
# reach every repo. The researcher gets neither.
team_role_add_dirs() {
  case "$1" in
    researcher) ;;
    master | designer | writer)
      if [ "${#REPOS[@]}" -gt 1 ]; then printf '%s\n' "${REPOS[@]:1}"; fi
      printf '%s\n' "$WORKSPACE"
      ;;
    *) printf '%s\n' "$WORKSPACE" ;;
  esac
}

team_role_prompt() {
  case "$1" in
    master | designer | writer | researcher) printf '%s.md\n' "$1" ;;
    *) printf 'prototyper.md\n' ;;
  esac
}
