#!/usr/bin/env bash
# Install or update the Big Shell node theme for the current user.
#   ./install.sh            user parts (prompt, banner, status, desk). No sudo.
#   ./install.sh --console  also the monitor's colours, font and quiet kernel messages (sudo).
#   ./install.sh --pull     also the nightly pull of the B2 backups into /srv/balamb (sudo).
# Safe to run again after every `git pull`.
set -euo pipefail
REPO="$(cd "$(dirname "$0")" && pwd)"
say() { printf '\e[92m■\e[0m %s\n' "$*"; }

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
for c in splash phase bigshell gui esthar manual balamb-pull; do link "$REPO/bin/$c" "$HOME/.local/bin/$c"; done
say "prompt, banner and commands (status, desk, monitor, splash, phase, bigshell, gui, esthar, manual, balamb-pull) linked from $REPO"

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

if [ "${1:-}" = "--gui" ]; then
  sudo apt install -y --no-install-recommends xserver-xorg-core xserver-xorg-input-libinput xinit \
    x11-xserver-utils openbox tint2 alacritty libxkbcommon-x11-0 feh htop fontconfig x11vnc
  fc-cache -f "$HOME/.local/share/fonts" >/dev/null
  sed "s|@USER@|$USER|; s|@GUI@|$REPO/gui|" "$REPO/gui/bigshell-gui.service.in" | sudo tee /etc/systemd/system/bigshell-gui.service >/dev/null
  sudo systemctl daemon-reload
  say "graphical desktop installed (not started; run: gui)"
fi

if [ "${1:-}" = "--console" ]; then
  command -v setvtrgb >/dev/null || sudo apt install -y kbd
  sudo install -Dm644 "$REPO/console/vtrgb" /etc/bigshell/vtrgb
  sudo install -m644 "$REPO/console/bigshell-console.service" /etc/systemd/system/bigshell-console.service
  sudo install -m644 "$REPO/console/20-bigshell-quiet-console.conf" /etc/sysctl.d/20-bigshell-quiet-console.conf
  sudo sysctl -q -p /etc/sysctl.d/20-bigshell-quiet-console.conf
  sudo sed -i 's/^FONTFACE=.*/FONTFACE="TerminusBold"/; s/^FONTSIZE=.*/FONTSIZE="16x32"/' /etc/default/console-setup
  sudo systemctl daemon-reload && sudo systemctl enable -q bigshell-console.service && sudo systemctl restart bigshell-console.service
  say "monitor colours, font and quiet console set"
fi
if [ "${1:-}" = "--pull" ]; then
  command -v restic >/dev/null || sudo apt install -y restic
  [ -r "$HOME/.config/balamb/restic.env" ] || say "note: no $HOME/.config/balamb/restic.env yet, the pull will fail until it exists"
  sed "s|@USER@|$USER|; s|@REPO@|$REPO|" "$REPO/server/balamb-pull.service.in" | sudo tee /etc/systemd/system/balamb-pull.service >/dev/null
  sudo install -m644 "$REPO/server/balamb-pull.timer" /etc/systemd/system/balamb-pull.timer
  sudo systemctl daemon-reload && sudo systemctl enable -q --now balamb-pull.timer
  say "nightly pull on: $(systemctl show -p NextElapseUSecRealtime --value balamb-pull.timer | sed 's/^$/5:30 AM/') (run it now: balamb-pull)"
fi
say "done. Open a new login (or run: exec bash -l) to see it."
