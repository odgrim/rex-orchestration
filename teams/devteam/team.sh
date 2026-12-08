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

# Roles that load this repo's plugin/ (its skills, such as rex-team:arena).
TEAM_PLUGIN_ROLES=(implementor)
