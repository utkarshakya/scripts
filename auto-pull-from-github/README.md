# PullFromGithub

> 📂 Back to the [main README](../README.md)

## Purpose

PullFromGithub is a small pair of utilities to make pulling updates across multiple local Git repositories easier. The repository provides:

- `auto_git_pull.py` — scans a base folder for Git repositories, fetches remotes and pulls only those that are behind.
- `interactive_git_manager.py` — a terminal-based interactive manager to browse folders, inspect repo status, and pull or open repositories individually.
- `config.json` — optional default base path shared by both scripts.

## Quick prerequisites

- Python 3.8 or newer
- Git available on the PATH (run `git --version` to verify)

## Usage

Run the automated updater:

```bash
python auto_git_pull.py
```

With an explicit folder (overrides `config.json` and the default):

```bash
python auto_git_pull.py --path "D:\Some\Other\Folder"
```

Run the interactive manager:

```bash
python interactive_git_manager.py
```

## What each script does

- `auto_git_pull.py`
- Scans the configured base folder recursively for Git repositories (skips hidden folders).
- Runs `git fetch` for each repo, checks if the local branch is behind its upstream, and runs `git pull` only when needed.
- Prints a concise summary of updated, up-to-date, skipped, and failed repositories. Default timeouts: fetch/pull operations use short timeouts (30s).
- Supports `--path <dir>` to override the base folder.

- `interactive_git_manager.py`
- Lets you navigate directories from the configured base folder, shows which folders are Git repos, current branch, and whether there are uncommitted changes.
- For Git repos you can: pull from remote, open in File Explorer, or navigate into the folder.

## Configuration

The base folder is resolved in this order (first match wins):

1. **CLI**: `--path <dir>` (auto_git_pull.py only)
2. **`config.json`** next to the scripts:
   ```json
   {
     "base_path": "D:\\Some\\Other\\Folder"
   }
   ```
3. **Default**: `Path.home() / 'OneDrive' / 'Desktop' / 'Public'`

`interactive_git_manager.py` currently reads `config.json` and the default (no CLI option).

## Notes & troubleshooting

- If you see `Public folder not found`, create the `Public` folder at your Desktop, pass `--path`, or set `base_path` in `config.json`.
- If a fetch or pull times out, the script reports that repository as failed — try running `git -C <repo> fetch` or `git -C <repo> pull` manually to see more details.
- The interactive manager uses `explorer` to open folders; that part is Windows-specific.

## Files of interest

- `auto_git_pull.py` — automated fetch-first bulk updater (accepts `--path`)
- `interactive_git_manager.py` — terminal interactive manager
- `config.json` — optional default base path

## License

Use and modify freely. If you want an explicit open-source license, let me know which one and I will add it.
