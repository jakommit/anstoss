#!/bin/bash
# Puts the commits of the current branch on main and thereby live: rebase onto the latest main, test, push.
# Works from any worktree. If another session ships in the meantime, it starts over.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -n "$(git status --porcelain)" ]; then
  echo "Uncommitted changes, commit them first:" >&2
  git status --short >&2
  exit 1
fi

for attempt in 1 2 3; do
  git fetch --quiet origin main
  if [ -z "$(git rev-list origin/main..HEAD)" ]; then
    echo "Nothing to ship, all commits are on main already."
    exit 0
  fi
  if ! git rebase --quiet origin/main; then
    echo "Conflict with main. Resolve it, run 'git rebase --continue' and start this script again." >&2
    exit 1
  fi
  uv run pytest -q
  tested=$(git rev-parse HEAD)
  if git push --quiet origin "$tested:refs/heads/main"; then
    echo "Live: $(git log -1 --format='%h %s')"
    exit 0
  fi
  echo "Push failed (attempt $attempt of 3), probably because main has moved on."
done
echo "Could not push, see the messages above." >&2
exit 1
