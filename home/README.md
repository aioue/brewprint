# home

Dotfiles that `setup-scripts/setup-system-settings.py` installs into `$HOME`.
Paths here mirror the destination.

| File | Installed to | What it does |
|------|--------------|--------------|
| `.config/iterm2/DynamicProfiles/guake-dropdown.json` | `~/Library/Application Support/iTerm2/DynamicProfiles/` | iTerm2 dropdown terminal profile |
| `.iterm2_shell_integration.zsh` | `~/.iterm2_shell_integration.zsh` | iTerm2 shell integration; the script also adds a line to `~/.zshrc` that sources it |

Older copies of `.bashrc`, `.ssh/config`, `.tmux.conf`, `.tmux/` and `.tmuxinator/`
were removed because they no longer matched the files in use and nothing
installed them. They are still in git history.
