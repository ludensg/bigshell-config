# bigshell-config

The node theme for **Big Shell**, the home server: an original look inspired by the MGS2 Big Shell terminals. Charcoal ground, sage lines, red accents, threat phases for server health.

| Part | What it is |
|---|---|
| `shell/prompt.sh` | Two-line prompt with a phase box (CAUTION / EVASION / ALERT) when something is wrong |
| `shell/banner.sh` | Login banner on every SSH or console login |
| `bin/status` | One-screen status board |
| `bin/desk` + `desk/desk.py` | Terminal desktop with a welcome animation (Python + Textual) |
| `bin/monitor` | Control the server's own screen from SSH: `monitor`, `monitor desk`, `monitor off`, `monitor stop` |
| `bin/splash` + `splash/` | Boot and shutdown animation (Plymouth). `splash/build.py` regenerates the images |
| `bin/phase` | Show or set the phase box (CAUTION / EVASION / ALERT) |
| `bin/esthar` | Lock and unlock the encrypted Esthar realm (`esthar`, `esthar unlock`, `esthar lock`) |
| `bin/manual` + `docs/manual.md` | The server manual: `manual`, or `manual WORD` to jump to a topic |
| `bin/balamb-pull` + `server/` | Nightly pull of every drive's newest B2 backup into `/srv/balamb` (never deletes). Install with `./install.sh --pull` |
| `bin/bigshell` | Dictionary of all the commands; `bigshell update` pulls and reinstalls |
| `bin/gui` + `gui/` | Graphical desktop for the monitor (Openbox, tint2 bar, Alacritty). Install with `./install.sh --gui`, start with `gui` |
| `console/` | Monitor colours, Terminus font, quiet kernel messages |
| `wezterm/bigshell.lua` | WezTerm colour scheme and `Ctrl+Shift+Alt+B` shortcut |

## Install / update on Big Shell

```bash
git clone https://github.com/ludensg/bigshell-config.git ~/bigshell-config   # first time
cd ~/bigshell-config && git pull && ./install.sh                         # every update
./install.sh --console                                                   # monitor parts (sudo)
./install.sh --gui                                                       # graphical desktop packages (sudo)
./install.sh --pull                                                      # nightly pull of the B2 backups (sudo)
```

Files are symlinked from the repo, so after a `git pull` the new version is live.

## Phase file

Anything can raise a phase by writing `CAUTION`, `EVASION` or `ALERT` to `~/.cache/bigshell/phase`. Delete the file to clear it.

## Style guide

https://claude.ai/artifact/CnYjvRGdxgDXhSKstDBVtE
