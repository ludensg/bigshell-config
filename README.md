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
| `bin/balamb-backup` + `server/` | Big Shell reconciles hand changes with Fulton, then backs `/srv/balamb` up to B2 nightly (Esthar as its own snapshot, only while unlocked), then verifies filed batches with Fulton; monthly 50-file spot check. Install with `./install.sh --backup` |
| `bin/balamb` | The archive's read/write switch: `balamb unlock [hours]` opens `\\bigshell\balamb-edit` (Esthar and the registry hidden), `balamb lock` closes it and runs `fulton reconcile`. The switch lives in /run, so a reboot is read-only. Share from `./install.sh --intake` |
| `server/fulton.service.in` | Fulton as a service, reached at `http://bigshell` through Tailscale Serve (it listens on 127.0.0.1 only). Install with `./install.sh --fulton`; later, `fulton-update` pulls this repo, updates Fulton and restarts it (it waits if Fulton is busy) |
| `server/samba-intake.conf.in` | Writable `intake`, `esthar-intake` (only opens while Esthar is unlocked) and `tanker` Samba shares. Tanker is the `balamb/tanker` dataset at `/srv/tanker`: casual holding space outside the archive, snapshotted but not backed up to B2. Install with `./install.sh --intake` |
| `server/sanoid.conf` | Automatic ZFS snapshots: hourly kept 2 days, daily kept a month. Install with `./install.sh --snapshots` |
| `bin/lookout` | Checks every hour whether the backup, the snapshots, the services and the drives are well, and leaves `big-shell-report.json` on Tanker. The laptop reads it and shows a notice. Install with `./install.sh --lookout` |
| `bin/balamb-pull` | The old nightly pull of the PCs' B2 backups into `/srv/balamb`. Skips Big Shell's own snapshots; `balamb-pull retire` switches it off |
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
./install.sh --backup --intake --snapshots --lookout --fulton            # Big Shell as the original (sudo)
```

Files are symlinked from the repo, so after a `git pull` the new version is live.

## Phase file

Anything can raise a phase by writing `CAUTION`, `EVASION` or `ALERT` to `~/.cache/bigshell/phase`. Delete the file to clear it.

## Style guide

https://claude.ai/artifact/CnYjvRGdxgDXhSKstDBVtE
