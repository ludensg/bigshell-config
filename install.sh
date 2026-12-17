#!/usr/bin/env bash
# Install or update the Big Shell node theme for the current user.
#   ./install.sh            user parts (prompt, banner, status, desk). No sudo.
#   ./install.sh --console  also the monitor's colours, font and quiet kernel messages (sudo).
#   ./install.sh --pull     also the nightly pull of the B2 backups into /srv/balamb (sudo).
#   ./install.sh --backup   Big Shell backs itself up to B2 nightly and verifies; monthly spot check (sudo).
#   ./install.sh --intake   the writable intake, esthar-intake, tanker and balamb-edit Samba shares (sudo),
#                           plus \\bigshell\bigshell, one drive that holds all of them;
#                           creates the Tanker dataset (/srv/tanker, snapshots, no B2) if missing.
#   ./install.sh --snapshots  automatic ZFS snapshots: hourly kept 2 days, daily kept a month (sudo).
#   ./install.sh --fulton   run Fulton as a service, opened at http://bigshell over Tailscale (sudo).
# Options can be combined. Safe to run again after every `git pull`.
set -euo pipefail
REPO="$(cd "$(dirname "$0")" && pwd)"
say() { printf '\e[92m■\e[0m %s\n' "$*"; }
warn() { printf '\e[93m■\e[0m %s\n' "$*"; }
has() { local o; for o in "${OPTS[@]}"; do [ "$o" = "$1" ] && return 0; done; return 1; }
OPTS=("$@")
ROOT=${BALAMB_ROOT:-/srv/balamb}
TANKER=${BS_TANKER:-/srv/tanker}
DRIVE=${BS_DRIVE:-/var/lib/bigshell/drive}   # the one-drive share's folder of DFS links

link() {  # link SOURCE TARGET, backing up a real file once
  mkdir -p "$(dirname "$2")"
  if [ -e "$2" ] && [ ! -L "$2" ]; then mv "$2" "$2.bak"; fi
  ln -sfn "$1" "$2"
}

link "$REPO/shell/prompt.sh" "$HOME/.config/bigshell/prompt.sh"
link "$REPO/shell/banner.sh" "$HOME/.config/bigshell/banner.sh"
link "$REPO/bin/status"      "$HOME/.local/bin/status"
link "$REPO/bin/desk"        "$HOME/.local/bin/desk"
link "$REPO/bin/monitor"     "$HOME/.local/bin/monitor"
for c in splash phase bigshell gui esthar balamb manual balamb-pull balamb-backup fulton-update; do link "$REPO/bin/$c" "$HOME/.local/bin/$c"; done
say "prompt, banner and commands (status, desk, monitor, splash, phase, bigshell, gui, esthar, balamb, manual, balamb-pull, balamb-backup, fulton-update) linked from $REPO"

# point status and desk at the archive once the ZFS pool exists
[ ! -s "$HOME/.config/bigshell/balamb" ] && [ -d /srv/balamb ] && { mkdir -p "$HOME/.config/bigshell"; echo /srv/balamb > "$HOME/.config/bigshell/balamb"; say "archive found at /srv/balamb"; }

grep -q 'bigshell/prompt.sh' "$HOME/.bashrc" || echo '[ -f ~/.config/bigshell/prompt.sh ] && . ~/.config/bigshell/prompt.sh' >> "$HOME/.bashrc"
grep -q 'bigshell/banner.sh' "$HOME/.bashrc" || echo 'shopt -q login_shell && [ -z "$TMUX" ] && [ -f ~/.config/bigshell/banner.sh ] && ( . ~/.config/bigshell/banner.sh )' >> "$HOME/.bashrc"
touch "$HOME/.hushlogin"
say ".bashrc hooks in place"

VENV="$HOME/.local/share/bigshell/venv"
# A venv made without python3-venv has python but no pip: start it over.
[ -x "$VENV/bin/pip" ] || rm -rf "$VENV"
if [ ! -x "$VENV/bin/python" ]; then
  if ! python3 -m venv "$VENV" 2>/dev/null; then
    rm -rf "$VENV"; say "installing python3-venv (needs sudo)"
    sudo apt install -y python3-venv && python3 -m venv "$VENV"
  fi
fi
"$VENV/bin/pip" install -q --upgrade textual
say "desk environment ready"

# graphical desktop config (cheap, so always linked; packages come with --gui)
mkdir -p "$HOME/.config/bigshell" "$HOME/.local/share/themes" "$HOME/.local/share/fonts"
sed "s|@GUI@|$REPO/gui|g" "$REPO/gui/openbox/rc.xml.in" > "$HOME/.config/bigshell/openbox-rc.xml"
link "$REPO/gui/alacritty.toml"     "$HOME/.config/alacritty/alacritty.toml"
link "$REPO/gui/openbox/BigShell"   "$HOME/.local/share/themes/BigShell"
link "$REPO/gui/fonts"              "$HOME/.local/share/fonts/bigshell"
command -v fc-cache >/dev/null && fc-cache -f "$HOME/.local/share/fonts" >/dev/null 2>&1 || true

if has --gui; then
  sudo apt install -y --no-install-recommends xserver-xorg-core xserver-xorg-input-libinput xinit \
    x11-xserver-utils openbox tint2 alacritty libxkbcommon-x11-0 feh htop fontconfig x11vnc
  fc-cache -f "$HOME/.local/share/fonts" >/dev/null
  sed "s|@USER@|$USER|; s|@GUI@|$REPO/gui|" "$REPO/gui/bigshell-gui.service.in" | sudo tee /etc/systemd/system/bigshell-gui.service >/dev/null
  sudo systemctl daemon-reload
  say "graphical desktop installed (not started; run: gui)"
fi

if has --console; then
  command -v setvtrgb >/dev/null || sudo apt install -y kbd
  sudo install -Dm644 "$REPO/console/vtrgb" /etc/bigshell/vtrgb
  sudo install -m644 "$REPO/console/bigshell-console.service" /etc/systemd/system/bigshell-console.service
  sudo install -m644 "$REPO/console/20-bigshell-quiet-console.conf" /etc/sysctl.d/20-bigshell-quiet-console.conf
  sudo sysctl -q -p /etc/sysctl.d/20-bigshell-quiet-console.conf
  sudo sed -i 's/^FONTFACE=.*/FONTFACE="TerminusBold"/; s/^FONTSIZE=.*/FONTSIZE="16x32"/' /etc/default/console-setup
  sudo systemctl daemon-reload && sudo systemctl enable -q bigshell-console.service && sudo systemctl restart bigshell-console.service
  say "monitor colours, font and quiet console set"
fi
if has --pull; then
  command -v restic >/dev/null || sudo apt install -y restic
  [ -r "$HOME/.config/balamb/restic.env" ] || say "note: no $HOME/.config/balamb/restic.env yet, the pull will fail until it exists"
  sed "s|@USER@|$USER|; s|@REPO@|$REPO|" "$REPO/server/balamb-pull.service.in" | sudo tee /etc/systemd/system/balamb-pull.service >/dev/null
  sudo install -m644 "$REPO/server/balamb-pull.timer" /etc/systemd/system/balamb-pull.timer
  sudo systemctl daemon-reload && sudo systemctl enable -q --now balamb-pull.timer
  say "nightly pull on: $(systemctl show -p NextElapseUSecRealtime --value balamb-pull.timer | sed 's/^$/5:30 AM/') (run it now: balamb-pull)"
fi
if has --backup; then
  command -v restic >/dev/null || sudo apt install -y restic
  [ -r "$HOME/.config/balamb/restic.env" ] || warn "no $HOME/.config/balamb/restic.env yet: backups fail until it exists"
  for u in balamb-backup balamb-sample; do
    sed "s|@USER@|$USER|; s|@HOME@|$HOME|; s|@REPO@|$REPO|" "$REPO/server/$u.service.in" | sudo tee /etc/systemd/system/$u.service >/dev/null
    sudo install -m644 "$REPO/server/$u.timer" /etc/systemd/system/$u.timer
  done
  sudo systemctl daemon-reload && sudo systemctl enable -q --now balamb-backup.timer balamb-sample.timer
  say "nightly backup at 1:30 AM and a monthly spot check are on (run one now: balamb-backup)"
fi

if has --intake; then
  command -v smbd >/dev/null || { warn "Samba isn't installed; installing it"; sudo apt install -y samba; }
  sudo install -d -o "$USER" -g "$USER" -m755 "$ROOT/intake"
  # Tanker: its own dataset in the pool, mounted OUTSIDE /srv/balamb, so the B2 backup
  # (which covers /srv/balamb only) never includes it. It inherits the pool's snapshots.
  pool=$(zfs list -H -o name "$ROOT" 2>/dev/null || true)
  if [ -n "$pool" ] && ! zfs list -H -o name "${pool%%/*}/tanker" >/dev/null 2>&1; then
    sudo zfs create -o mountpoint="$TANKER" "${pool%%/*}/tanker" && say "Tanker dataset created at $TANKER"
  fi
  [ -d "$TANKER" ] && sudo chown "$USER:$USER" "$TANKER"
  sudo install -m755 "$REPO/server/bigshell-esthar-open" /usr/local/sbin/bigshell-esthar-open
  sudo install -m755 "$REPO/server/bigshell-balamb-open" /usr/local/sbin/bigshell-balamb-open
  sed "s|@USER@|$USER|g; s|@ROOT@|$ROOT|g; s|@ESTHAR@|${BS_ESTHAR:-balamb/esthar}|g; s|@TANKER@|$TANKER|g; s|@DRIVE@|$DRIVE|g" "$REPO/server/samba-intake.conf.in" \
    | sudo tee /etc/samba/bigshell-intake.conf >/dev/null
  # One drive (\\bigshell\bigshell): a root-owned folder of DFS links, one per share.
  # Windows follows each link to the real share, so the PC must be able to reach
  # the address in the link: the Tailscale IP works at home and away.
  # Set BS_SHARE_HOST to use another name (e.g. BS_SHARE_HOST=bigshell).
  host=${BS_SHARE_HOST:-$(tailscale ip -4 2>/dev/null | head -n1 || true)}
  host=${host:-$(hostname)}
  sudo install -d -o root -g root -m755 "$DRIVE"
  for s in balamb balamb-edit intake esthar-intake tanker; do
    sudo ln -sfn "msdfs:$host\\$s" "$DRIVE/$s"
  done
  grep -q '^[[:space:]]*\[balamb\]' /etc/samba/smb.conf ||
    warn "there's no [balamb] share in /etc/samba/smb.conf, so the balamb folder in \\\\bigshell\\bigshell won't open"
  grep -q '^[[:space:]]*include = /etc/samba/bigshell-intake.conf' /etc/samba/smb.conf ||
    printf '\n# Big Shell intake shares (bigshell-config)\ninclude = /etc/samba/bigshell-intake.conf\n' | sudo tee -a /etc/samba/smb.conf >/dev/null
  if sudo testparm -s >/dev/null 2>&1; then
    sudo systemctl reload smbd
    say "shares on: \\\\bigshell\\intake, \\\\bigshell\\esthar-intake, \\\\bigshell\\tanker, and \\\\bigshell\\balamb-edit after 'balamb unlock' (sign in as $USER)"
    say "one drive for all of them: map \\\\$host\\bigshell (its folders point at \\\\$host\\<share>)"
  else
    warn "testparm found a problem in the Samba settings: run 'sudo testparm -s' and fix it before anything else"
  fi
  sudo pdbedit -L 2>/dev/null | grep -q "^$USER:" || warn "$USER has no Samba password yet: run 'sudo smbpasswd -a $USER'"
fi

if has --snapshots; then
  command -v sanoid >/dev/null || sudo apt install -y sanoid
  [ -f /etc/sanoid/sanoid.conf ] && ! sudo cmp -s "$REPO/server/sanoid.conf" /etc/sanoid/sanoid.conf && sudo cp /etc/sanoid/sanoid.conf /etc/sanoid/sanoid.conf.bak
  sudo install -Dm644 "$REPO/server/sanoid.conf" /etc/sanoid/sanoid.conf
  sudo systemctl enable -q --now sanoid.timer
  say "automatic snapshots on: hourly kept 2 days, daily kept a month (list them: zfs list -t snapshot)"
fi

if has --fulton; then
  FULTON=$(command -v fulton || { [ -x "$HOME/.local/bin/fulton" ] && echo "$HOME/.local/bin/fulton"; }) || {
    warn "Fulton isn't installed yet. Install it first (see: manual fulton), then run ./install.sh --fulton again"; exit 1; }
  hosts="bigshell localhost"
  if command -v tailscale >/dev/null; then
    hosts="$hosts $(tailscale status --json 2>/dev/null | python3 -c '
import json, sys
s = json.load(sys.stdin)["Self"]
print(s["DNSName"].rstrip("."), s["HostName"].lower(), *s.get("TailscaleIPs", []))' 2>/dev/null || true)"
  fi
  sudo install -d /etc/bigshell
  printf 'FULTON_HOSTS=%s\n' "$hosts" | sudo tee /etc/bigshell/fulton.env >/dev/null
  sed "s|@USER@|$USER|; s|@HOME@|$HOME|; s|@FULTON@|$FULTON|" "$REPO/server/fulton.service.in" | sudo tee /etc/systemd/system/fulton.service >/dev/null
  # the background upload: its own service, so restarting Fulton never stops an upload
  sed "s|@USER@|$USER|g; s|@HOME@|$HOME|g; s|@REPO@|$REPO|g" "$REPO/server/balamb-upload.service.in" | sudo tee /etc/systemd/system/balamb-upload.service >/dev/null
  sed "s|@USER@|$USER|g" "$REPO/server/50-bigshell-fulton-upload.rules.in" | sudo tee /etc/polkit-1/rules.d/50-bigshell-fulton-upload.rules >/dev/null
  sudo chmod 644 /etc/polkit-1/rules.d/50-bigshell-fulton-upload.rules
  if systemctl is-active -q balamb-upload.service; then
    warn "an upload is running; it keeps going while Fulton restarts (it is its own service now)"
  fi
  sudo systemctl daemon-reload && sudo systemctl enable -q fulton.service && sudo systemctl restart fulton.service
  if command -v tailscale >/dev/null && sudo tailscale serve --bg --http=80 http://127.0.0.1:47800 >/dev/null; then
    say "Fulton is running: open http://bigshell in a browser on any of your devices with Tailscale on"
  else
    warn "Fulton runs, but Tailscale Serve didn't start: run 'sudo tailscale serve --bg --http=80 http://127.0.0.1:47800'"
  fi
fi

say "done. Open a new login (or run: exec bash -l) to see it."
