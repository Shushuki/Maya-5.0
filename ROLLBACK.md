# Going back from Maya 5.0

5.0 is a folder of its own. Nothing in 3.1, 4.0 or the old Jarvis was changed for it.

- **Use an older Maya:** close Maya 5.0, then start "Maya 3.1" from the desktop, or `Start Maya 4.0.bat` in the folder Maya-4.0. Only one can run at a time.
- **What 5.0 learned stays in 5.0.** Its memory began as a copy of the one of 4.0. The health log is one record that all versions share, so it is complete in each of them.
- **Undo one step inside 5.0:** `git log --oneline` in the folder Maya-5.0 shows every step. Her data is not in git.
- **Files of 4.0 or 3.1 lost:** `Backups\2026-12-30-before-5.0` has both as .tar, with a list of checksums. Not in it: the Python environment (.venv) and the file Maya-4.0.rar.
- **Remove 5.0:** delete the folder Maya-5.0 and the shortcut "Maya 5.0". Shared, 3.1 and 4.0 don't need them.
