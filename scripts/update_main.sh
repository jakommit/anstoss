#!/bin/bash
# Brings a folder that has main checked out up to date with GitHub. Runs when a Claude session starts.
# Does nothing in a worktree, with uncommitted changes or offline, and never fails.
cd "$(dirname "$0")/.." || exit 0
[ "$(git branch --show-current)" = main ] || exit 0
[ -z "$(git status --porcelain)" ] || exit 0
GIT_TERMINAL_PROMPT=0 git pull --ff-only --quiet 2>/dev/null
exit 0
