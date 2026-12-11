#!/usr/bin/env bash
# Clean-code gate: production Python is edited only by a writer that has the
# writing-clean-code skill in its context.
#
#   record   PreToolUse on Skill        remember that this writer loaded the skill
#   check    PreToolUse on Write|Edit   block edits under src/ until it has
#
# A writer is the main conversation or one subagent; each loads the skill for
# itself, because a subagent starts with an empty context.
set -euo pipefail

readonly SKILL="writing-clean-code"
readonly AGENT_WITH_SKILL_PRELOADED="implementer"
readonly MARKER_DIR="${TMPDIR:-/tmp}/orgsight-clean-code-gate"

hook_input=$(cat)

field() {
  jq -r "$1 // empty" <<<"$hook_input"
}

skill_loaded_marker() {
  local writer
  writer=$(field '.agent_id')
  echo "$MARKER_DIR/$(field '.session_id')-${writer:-main}"
}

record_skill_load() {
  [[ $(field '.tool_input.skill') == "$SKILL" ]] || return 0
  mkdir -p "$MARKER_DIR"
  touch "$(skill_loaded_marker)"
}

is_production_python() {
  [[ $1 == */src/*.py ]]
}

writer_has_skill() {
  [[ $(field '.agent_type') == "$AGENT_WITH_SKILL_PRELOADED" ]] ||
    [[ -e $(skill_loaded_marker) ]]
}

check_edit() {
  is_production_python "$(field '.tool_input.file_path')" || return 0
  writer_has_skill && return 0
  echo "Blocked: load the $SKILL skill with the Skill tool, then retry this edit. Code under src/ is written to its rules." >&2
  exit 2
}

case "${1:-}" in
  record) record_skill_load ;;
  check) check_edit ;;
  *)
    echo "usage: $0 record|check" >&2
    exit 1
    ;;
esac
