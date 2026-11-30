#!/bin/bash
# shoot.sh <site dir> <out dir> [options]: runs shoot_sections.js with a scratch Playwright (nothing is installed into a project environment).
# SHOTENV (default ${TMPDIR:-/tmp}/shotenv) holds node_modules, browsers and libs; build it once with
#   mkdir -p "$SHOTENV" && cd "$SHOTENV" && npm i playwright && npx playwright install chromium
# The project's profile (.claude/skill-profiles/audit-like-a-human.md, json key "shoot_args") adds default options AFTER the ones given here,
# so an option on the command line wins over the profile (the shooter reads the first occurrence).
SHOTENV="${SHOTENV:-${TMPDIR:-/tmp}/shotenv}"
export ORIG_PWD="$PWD"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[ -d "$SHOTENV/node_modules" ] || { echo "no scratch Playwright at $SHOTENV (see SKILL.md)"; exit 3; }
mapfile -t PROFILE_ARGS < <(python3 "$HERE/like_a_human_check.py" --profile-shoot-args "$PWD" 2>/dev/null)
cd "$SHOTENV" || exit 3
[ -f /opt/nvm/nvm.sh ] && . /opt/nvm/nvm.sh >/dev/null 2>&1
export PLAYWRIGHT_BROWSERS_PATH="$SHOTENV/browsers" NODE_PATH="$SHOTENV/node_modules"
[ -d "$SHOTENV/libs" ] && export LD_LIBRARY_PATH="$(find "$SHOTENV/libs" -name '*.so*' -printf '%h\n' | sort -u | tr '\n' ':')"
exec node "$HERE/shoot_sections.js" "$@" "${PROFILE_ARGS[@]}"
