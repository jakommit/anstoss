# anstoss

Structure, decisions and the yearly checklist are in README.md, open proposals in ROADMAP.md.

- Code, comments, file names and documentation are in English. The dashboard's source texts are German and go through
  `tr()`; every text needs a translation in `src/anstoss/locales/` (`tests/test_i18n.py` finds missing ones).
- Solo project: commit and ship finished, tested work without asking.

## Every session works in its own worktree

Several sessions often run at the same time. Two of them in one folder overwrite and commit each other's work.

1. **Before the first change** to a file, call `EnterWorktree` with a short name for the task. Reading and answering
   questions needs no worktree. Skip this step if the session is already in a worktree.
2. `uv run …` creates the worktree's own environment on first use. Match data is copied along, see `.worktreeinclude`.
   Never link or share `.venv`: it would load the code of another folder.
3. Commit in the worktree, staging only files you changed. Check `git status` before every commit.
4. **Ship with `scripts/ship.sh`.** It rebases onto the latest main, runs the tests and pushes to main, which deploys
   the app. Resolve conflicts so that both changes survive. Never force-push.
5. Afterwards the worktree can be used for follow-ups. When the user is done with the task, call `ExitWorktree` with
   `keep`, then run in the main folder:
   `scripts/update_main.sh; git worktree remove .claude/worktrees/<name> && git branch -d worktree-<name>`
   Git refuses if anything is not on main yet; then look into it instead of forcing it. (`ExitWorktree` with `remove`
   complains about shipped commits too, because it does not compare with main.)

To look at the app, run `uv run streamlit run app.py` without a fixed port: Streamlit takes the next free one, so several
worktrees can run side by side. Stop only servers you started.
