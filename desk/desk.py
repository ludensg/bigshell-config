#!/usr/bin/env python3
"""desk: the Big Shell terminal desktop.

Runs on the monitor or over SSH, only while open. Colours come from the
terminal's own 16-colour palette (the Big Shell scheme), so it looks the same
in WezTerm and on the server console.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from rich.text import Text
from textual import events, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Static

HOME = Path.home()
CFG = HOME / ".config" / "bigshell"
CACHE = HOME / ".cache" / "bigshell"
PLAIN = os.environ.get("TERM") == "linux"  # the server console can't draw every symbol

G = {  # glyphs, with plain fallbacks for the console
    "rail": "|" if PLAIN else "│", "mark": "#" if PLAIN else "■", "h": "-" if PLAIN else "─",
    "full": "=" if PLAIN else "━", "empty": "-" if PLAIN else "─", "dot": "." if PLAIN else "·",
    "hex": "O" if PLAIN else "●", "fs": "/" if PLAIN else "╱", "bs": "\\" if PLAIN else "╲",
    "bar": "=" if PLAIN else "▮", "arrow": ">" if PLAIN else "▸",
}
# state -> ANSI colour name (rendered by the terminal's palette)
SC = {"ok": "green", "look": "bright_magenta", "alert": "bright_red", "off": "bright_black"}


# ---------------------------------------------------------------- data
def sh(cmd: list[str], timeout: float = 2.0) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


def read(p: str | Path, default: str = "") -> str:
    try:
        return Path(p).read_text()
    except Exception:
        return default


@dataclass
class Snap:
    cpu: int = 0
    load: tuple = (0.0, 0.0, 0.0)
    mem_used: int = 0
    mem_total: int = 1
    swap_used: int = 0
    swap_total: int = 0
    temp: int | None = None
    uptime: str = ""
    kernel: str = ""
    procs: list = field(default_factory=list)
    failed: list = field(default_factory=list)
    services: dict = field(default_factory=dict)
    ifaces: list = field(default_factory=list)
    tailnet: str = ""
    ssh_sessions: int = 0
    rx: int = 0
    tx: int = 0
    root_used: int = 0
    root_total: int = 1
    pool: dict | None = None
    disks: list = field(default_factory=list)
    syncthing: str = ""
    backup_age_h: int | None = None
    shares: list = field(default_factory=list)
    updates: int = 0
    reboot: bool = False
    balamb: Path | None = None
    realms: dict = field(default_factory=dict)
    journal: list = field(default_factory=list)


class Probe:
    """Collects a Snap. Cheap enough to run every couple of seconds."""

    WATCH = ["ssh", "tailscaled", "smbd", f"syncthing@{os.environ.get('USER', 'raiden')}",
             "zfs-zed", "bigshell-console"]

    def __init__(self) -> None:
        self._cpu = self._cpu_times()
        self._net = self._net_bytes()
        self._t = time.monotonic()

    @staticmethod
    def _cpu_times() -> tuple[int, int]:
        f = read("/proc/stat").split("\n", 1)[0].split()[1:]
        v = [int(x) for x in f] if f else [0] * 8
        idle = v[3] + (v[4] if len(v) > 4 else 0)
        return sum(v) - idle, sum(v)

    @staticmethod
    def _net_bytes() -> tuple[int, int]:
        rx = tx = 0
        for line in read("/proc/net/dev").splitlines()[2:]:
            name, data = line.split(":", 1)
            if name.strip() in ("lo",) or name.strip().startswith(("tailscale", "docker", "veth")):
                continue
            d = data.split()
            rx += int(d[0]); tx += int(d[8])
        return rx, tx

    def snap(self) -> Snap:
        s = Snap()
        busy, tot = self._cpu_times()
        db, dt = busy - self._cpu[0], tot - self._cpu[1]
        s.cpu = int(db * 100 / dt) if dt > 0 else 0
        self._cpu = (busy, tot)
        try:
            s.load = os.getloadavg()
        except OSError:
            pass
        mi = {l.split(":")[0]: int(l.split()[1]) * 1024 for l in read("/proc/meminfo").splitlines() if l.split()}
        s.mem_total = mi.get("MemTotal", 1)
        s.mem_used = s.mem_total - mi.get("MemAvailable", 0)
        s.swap_total = mi.get("SwapTotal", 0)
        s.swap_used = s.swap_total - mi.get("SwapFree", 0)
        for d in Path("/sys/class/hwmon").glob("hwmon*"):
            if read(d / "name").strip() == "coretemp":
                try:
                    s.temp = int(read(d / "temp1_input")) // 1000
                except ValueError:
                    pass
                break
        if s.temp is None and Path("/sys/class/thermal/thermal_zone0/temp").exists():
            try:
                s.temp = int(read("/sys/class/thermal/thermal_zone0/temp")) // 1000
            except ValueError:
                pass
        up = float(read("/proc/uptime", "0").split()[0] or 0)
        d_, h_, m_ = int(up // 86400), int(up % 86400 // 3600), int(up % 3600 // 60)
        s.uptime = (f"{d_}d " if d_ else "") + f"{h_}h {m_}m"
        s.kernel = os.uname().release
        out = sh(["ps", "-eo", "pid,comm,%cpu,%mem", "--sort=-%cpu", "--no-headers"])
        me = str(os.getpid())  # leave desk itself out of the list
        s.procs = [l.split()[1:] for l in out.splitlines() if len(l.split()) == 4 and l.split()[0] != me][:5]

        s.failed = [l.split()[0] for l in sh(["systemctl", "list-units", "--state=failed", "--no-legend", "--plain"]).splitlines() if l.strip()]
        states = sh(["systemctl", "is-active", *self.WATCH]).split()
        s.services = dict(zip(self.WATCH, states + ["unknown"] * (len(self.WATCH) - len(states))))
        user_sync = sh(["systemctl", "--user", "is-active", "syncthing"]).strip()
        s.syncthing = "active" if "active" in (s.services.get(self.WATCH[3]), user_sync) else (user_sync or "inactive")

        try:
            for i in json.loads(sh(["ip", "-j", "-4", "addr", "show", "scope", "global"]) or "[]"):
                for a in i.get("addr_info", []):
                    s.ifaces.append((i["ifname"], a["local"]))
        except Exception:
            pass
        if shutil.which("tailscale"):
            s.tailnet = sh(["tailscale", "ip", "-4"], 1).strip().split("\n")[0]
        s.ssh_sessions = sum(1 for l in sh(["who"]).splitlines() if "pts/" in l)
        rx, tx = self._net_bytes()
        now = time.monotonic(); el = max(now - self._t, 0.1)
        s.rx, s.tx = int((rx - self._net[0]) / el), int((tx - self._net[1]) / el)
        self._net, self._t = (rx, tx), now

        st = os.statvfs("/")
        s.root_total = st.f_blocks * st.f_frsize
        s.root_used = (st.f_blocks - st.f_bfree) * st.f_frsize
        if shutil.which("zpool"):
            line = sh(["zpool", "list", "-H", "-o", "name,health,alloc,size,cap"]).splitlines()
            if line:
                n, h, a, z, c = line[0].split("\t")
                s.pool = {"name": n, "health": h, "alloc": a, "size": z, "cap": int(c.rstrip("%") or 0)}
        for l in sh(["lsblk", "-dn", "-o", "NAME,SIZE,MODEL"]).splitlines():
            p = l.split(None, 2)
            if p and not p[0].startswith(("loop", "zram", "sr")):
                s.disks.append(p + [""] * (3 - len(p)))

        bk = read(CACHE / "backup-last").strip()
        if bk:
            try:
                ts = int(sh(["date", "-d", bk, "+%s"]).strip())
                s.backup_age_h = int((time.time() - ts) // 3600)
            except ValueError:
                pass
        s.shares = [m for m in re.findall(r"^\s*\[([^\]]+)\]", read("/etc/samba/smb.conf"), re.M)
                    if m not in ("global", "printers", "print$")]
        m = re.search(r"^(\d+) updates? can be applied", read("/var/lib/update-notifier/updates-available"), re.M)
        s.updates = int(m.group(1)) if m else 0
        s.reboot = Path("/var/run/reboot-required").exists()

        root = read(CFG / "balamb").strip()
        if root and Path(root).is_dir():
            s.balamb = Path(root)
            for name in ("registry", "Highwind", "Ganymede", "Esthar", "intake", "quarantine", "hold"):
                p = s.balamb / name
                if not p.is_dir():
                    p = s.balamb / name.lower()
                s.realms[name] = len(list(p.iterdir())) if p.is_dir() else None
            pool = sh(["zpool", "list", "-H", "-o", "name"]).splitlines()
            if pool and sh(["zfs", "get", "-H", "-o", "value", "keystatus", f"{pool[0]}/esthar"]).strip() == "unavailable":
                s.realms["Esthar"] = None  # locked: run `esthar unlock`
        noise = ("callbacks suppressed",)  # rate-limit chatter, not news
        s.journal = [l for l in sh(["journalctl", "-p", "warning", "-n", "12", "-o", "short", "--no-pager", "-q"]).splitlines()
                     if l.strip() and not any(n in l for n in noise)][-3:]
        return s


def states(s: Snap) -> dict[str, str]:
    st = {}
    st["SYSTEM"] = "look" if s.mem_used * 100 // s.mem_total >= 90 or (s.temp or 0) >= 80 else "ok"
    st["SERVICES"] = "alert" if s.failed else "ok"
    has_lan = any(not n.startswith("tailscale") for n, _ in s.ifaces)
    st["NETWORK"] = "alert" if not has_lan else ("look" if not s.tailnet else "ok")
    rp = s.root_used * 100 // s.root_total
    if s.pool:
        st["STORAGE"] = "alert" if s.pool["health"] != "ONLINE" else ("look" if s.pool["cap"] >= 85 or rp >= 85 else "ok")
    else:
        st["STORAGE"] = "look" if rp >= 85 else "ok"
    st["SYNC"] = "ok" if s.syncthing == "active" else "off"
    if s.backup_age_h is not None:
        st["SYNC"] = "look" if s.backup_age_h >= 48 else "ok"
    st["SHARES"] = "ok" if s.services.get("smbd") == "active" else "off"
    st["UPDATES"] = "look" if (s.updates or s.reboot) else "ok"
    st["BALAMB"] = "ok" if s.balamb else "off"
    return st


def phase(st: dict[str, str], s: Snap) -> str:
    vals = [v for k, v in st.items() if k not in ("UPDATES", "BALAMB")]
    if "alert" in vals:
        return "ALERT"
    if "look" in vals or s.reboot:
        return "CAUTION"
    return ""


def human(n: float) -> str:
    for u in ("B", "K", "M", "G", "T"):
        if abs(n) < 1024:
            return f"{n:.1f}{u}" if u in ("G", "T") else f"{n:.0f}{u}"
        n /= 1024
    return f"{n:.1f}P"


def meter(pct: int, width: int = 18) -> Text:
    pct = max(0, min(100, pct))
    f = pct * width // 100
    col = "white" if pct < 85 else ("bright_yellow" if pct < 95 else "bright_red")
    t = Text(G["full"] * f, style=col)
    t.append(G["empty"] * (width - f), style="bright_black")
    return t


# ---------------------------------------------------------------- map
# Two hexagonal rings: Shell 1 (this machine) above, Shell 2 (Balamb) below.
# Each slot is (row, col, section). The core square sits in the middle.
SHELL1 = [(0, 8, "NETWORK"), (0, 14, "POWER"), (2, 17, "USERS"), (4, 14, "STORAGE"),
          (4, 8, "SYNC"), (2, 5, "SHARES"), (2, 11, "SYSTEM")]
SHELL2 = [(7, 8, "Highwind"), (7, 14, "Ganymede"), (9, 17, "Esthar"), (11, 14, "intake"),
          (11, 8, "quarantine"), (9, 5, "hold"), (9, 11, "registry")]
MAP_ROWS = [
    "        o─────o   ",
    "       ╱       ╲  ",
    "     o     c     o",
    "       ╲       ╱  ",
    "        o─────o   ",
    "           │      ",
    "           │      ",
    "        o─────o   ",
    "       ╱       ╲  ",
    "     o     c     o",
    "       ╲       ╱  ",
    "        o─────o   ",
]
# section -> menu item that it highlights
MAP_TO_MENU = {"NETWORK": "NETWORK", "POWER": "SYSTEM", "USERS": "SYSTEM", "STORAGE": "STORAGE",
               "SYNC": "SYNC", "SHARES": "SHARES", "SYSTEM": "SYSTEM"}


def draw_map(st: dict[str, str], s: Snap, here: str, lit: int = 99) -> Text:
    """Render the strut map. `lit` limits how many struts are coloured (for the intro)."""
    slot_state = {
        "NETWORK": st.get("NETWORK", "off"), "POWER": ("off" if s.temp is None else ("look" if s.temp >= 80 else "ok")),
        "USERS": "ok", "STORAGE": st.get("STORAGE", "off"), "SYNC": st.get("SYNC", "off"),
        "SHARES": st.get("SHARES", "off"), "SYSTEM": st.get("SYSTEM", "ok"),
    }
    for name in ("registry", "Highwind", "Ganymede", "Esthar", "intake", "quarantine", "hold"):
        v = s.realms.get(name)
        slot_state[name] = "off" if v is None else ("look" if name == "quarantine" and v else "ok")
    order = [n for _, _, n in SHELL1 + SHELL2]
    grid = [list(r) for r in MAP_ROWS]
    styles: dict[tuple[int, int], str] = {}
    for idx, (r, c, name) in enumerate(SHELL1 + SHELL2):
        core = grid[r][c] == "c"
        grid[r][c] = G["mark"] if core else G["hex"]
        stt = slot_state.get(name, "off") if order.index(name) < lit else "off"
        sty = SC[stt]
        if MAP_TO_MENU.get(name) == here or (here == "BALAMB" and (r, c, name) in SHELL2):
            sty = "bold bright_cyan"
        styles[(r, c)] = sty
    t = Text()
    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            if (r, c) in styles:
                t.append(ch, style=styles[(r, c)])
            else:
                if PLAIN:
                    ch = {"─": "-", "│": "|", "╱": "/", "╲": "\\"}.get(ch, ch)
                t.append(ch, style="bright_black")
        t.append("\n")
    return t


# ---------------------------------------------------------------- intro
BIG = {  # an original 5-row squared letter set
    "B": ["████▄", "█   █", "████ ", "█   █", "████▀"],
    "I": ["███", " █ ", " █ ", " █ ", "███"],
    "G": ["▄███▄", "█    ", "█  ██", "█   █", "▀███▀"],
    "S": ["▄████", "█    ", "▀███▄", "    █", "████▀"],
    "H": ["█   █", "█   █", "█████", "█   █", "█   █"],
    "E": ["█████", "█    ", "████ ", "█    ", "█████"],
    "L": ["█    ", "█    ", "█    ", "█    ", "█████"],
    " ": ["  ", "  ", "  ", "  ", "  "],
}


def big_text(word: str) -> list[str]:
    rows = ["", "", "", "", ""]
    for ch in word:
        for i in range(5):
            rows[i] += BIG[ch][i] + " "
    if PLAIN:
        rows = [r.replace("▄", "#").replace("▀", "#").replace("█", "#") for r in rows]
    return rows


class Intro(Screen):
    """A two-second welcome: node access, map loads, struts light, BIG SHELL."""

    BINDINGS = [Binding("escape,space,enter,q", "skip", show=False)]

    def __init__(self, snap: Snap) -> None:
        super().__init__()
        self.snap = snap
        self.st = states(snap)
        self.f = 0

    def compose(self) -> ComposeResult:
        yield Static(id="intro")

    def on_mount(self) -> None:
        self.set_interval(1 / 30, self.tick)

    def on_key(self, event: events.Key) -> None:
        self.action_skip()

    def on_click(self) -> None:
        self.action_skip()

    def action_skip(self) -> None:
        if self.app.screen is self:
            self.app.pop_screen()

    def tick(self) -> None:
        self.f += 1
        f = self.f
        host = socket.gethostname().split(".")[0].upper()
        user = os.environ.get("USER", "raiden").upper()
        out = Text()
        head = f"NODE ACCESS/{host}"
        out.append("  " + G["mark"] + " ", style="bright_green")
        out.append(head[: max(0, f - 2)], style="underline bright_white")
        out.append("\n\n")
        # map draws in row by row, then struts light one by one
        rows = min(len(MAP_ROWS), max(0, (f - 8) // 1))
        lit = max(0, (f - 22) // 2)
        m = draw_map(self.st, self.snap, here="", lit=lit)
        mlines = m.split("\n")[:rows]
        bar_w = 24
        pct = min(100, max(0, (f - 8) * 100 // 40))
        side = [
            Text(f"OPERATOR  {user}", style="bright_white") if f > 6 else Text(""),
            Text(""),
            Text.assemble(("AREA DATA ", "bright_black"), (G["bar"] * (pct * bar_w // 100), "white"),
                          (" " * (bar_w - pct * bar_w // 100)), (f" {pct:3d}%", "bright_black")) if f > 8 else Text(""),
        ]
        for i in range(max(len(mlines), len(side))):
            out.append("  ")
            ln = mlines[i] if i < len(mlines) else Text(" " * len(MAP_ROWS[0]))
            out.append_text(ln)
            out.append("    ")
            if i < len(side):
                out.append_text(side[i])
            out.append("\n")
        out.append("\n")
        if f > 48:
            for r in big_text("BIG SHELL")[: min(5, (f - 48) // 2 + 1)]:
                out.append("  " + r + "\n", style="bright_white")
            if f > 58:
                out.append("\n  ")
                out.append("offshore archive facility", style="bright_black")
                ph = phase(self.st, self.snap)
                if ph:
                    out.append("   ")
                    out.append(f" {ph} ", style={"ALERT": "bright_white on red", "CAUTION": "black on bright_yellow"}.get(ph, ""))
        self.query_one("#intro", Static).update(out)
        if f > 80:
            self.action_skip()


# ---------------------------------------------------------------- main
class Menu(Static):
    def on_click(self, event: events.Click) -> None:
        self.app.pick(event.y - 1)  # first row is a blank rail


MENU = ["SYSTEM", "SERVICES", "NETWORK", "STORAGE", "SYNC", "SHARES", "UPDATES", "", "BALAMB"]


class Desk(App):
    CSS = """
    Screen { background: ansi_default; color: ansi_white; }
    #top { height: 1; }
    #body { height: 1fr; }
    #left { width: 34; height: 1fr; padding: 1 0 0 0; }
    #menu { height: auto; }
    #map { height: auto; margin-top: 1; }
    #detail { width: 1fr; height: 1fr; padding: 1 2 0 2; border-left: solid ansi_bright_black; }
    #log { height: 4; border-top: solid ansi_bright_black; padding: 0 1; }
    #keys { height: 1; padding: 0 1; }
    #intro { padding: 1 2; }
    """
    BINDINGS = [
        Binding("up,k", "move(-1)", show=False),
        Binding("down,j", "move(1)", show=False),
        Binding("t", "terminal", show=False),
        Binding("r", "refresh", show=False),
        Binding("q,escape", "quit", show=False),
    ]
    ENABLE_COMMAND_PALETTE = False

    def __init__(self, intro: bool = True) -> None:
        super().__init__(ansi_color=True)
        self.probe = Probe()
        self.snap = Snap()
        self.sel = 0
        self.show_intro = intro

    def compose(self) -> ComposeResult:
        yield Static(id="top")
        with Horizontal(id="body"):
            with Vertical(id="left"):
                yield Menu(id="menu")
                yield Static(id="map")
            yield Static(id="detail")
        yield Static(id="log")
        yield Static(id="keys")

    def on_mount(self) -> None:
        time.sleep(0.15)  # give the CPU sample a moment
        self.snap = self.probe.snap()
        self.render_all()
        if self.show_intro:
            self.push_screen(Intro(self.snap))
        self.set_interval(1, self.render_top)
        self.set_interval(3, self.action_refresh)

    # -- actions
    def action_move(self, d: int) -> None:
        n = self.sel
        while True:
            n = (n + d) % len(MENU)
            if MENU[n]:
                break
        self.sel = n
        self.render_all()

    def pick(self, row: int) -> None:
        if 0 <= row < len(MENU) and MENU[row]:
            self.sel = row
            self.render_all()

    @work(thread=True, exclusive=True)
    def action_refresh(self) -> None:
        snap = self.probe.snap()
        self.call_from_thread(self._apply, snap)

    def _apply(self, snap: Snap) -> None:
        self.snap = snap
        self.render_all()

    def action_terminal(self) -> None:
        with self.suspend():
            os.system("clear")
            print("Big Shell terminal. Type `exit` to return to the desk.\n")
            os.system(os.environ.get("SHELL", "/bin/bash"))

    # -- drawing
    def render_all(self) -> None:
        self.render_top()
        self.render_menu()
        self.render_detail()
        self.render_log()
        self.query_one("#keys", Static).update(Text.assemble(
            (f"  ▲▼ = SELECT    T = TERMINAL    R = REFRESH    Q = EXIT" if not PLAIN else
             "  UP/DOWN = SELECT    T = TERMINAL    R = REFRESH    Q = EXIT", "bright_black")))

    def render_top(self) -> None:
        w = self.size.width or 80
        host = socket.gethostname().split(".")[0].upper()
        user = os.environ.get("USER", "raiden").upper()
        title = f"{host}/{user}"
        link = "SSH" if os.environ.get("SSH_CONNECTION") else "LOCAL"
        now = time.strftime("%H:%M:%S")
        ph = phase(states(self.snap), self.snap) if self.snap.uptime else ""
        right = Text()
        if ph:
            right.append(f" {ph} ", style={"ALERT": "bright_white on red", "CAUTION": "black on bright_yellow", "EVASION": "black on bright_magenta"}[ph])
            right.append(f" {G['h']*2} ", style="bright_black")
        right.append(link, style="green")
        right.append(f" {G['dot']} ", style="bright_black")
        right.append(now, style="white")
        left = Text.assemble((G["rail"] + " ", "bright_black"), (title, "underline bright_white"), (" ", ""))
        fill = max(3, w - left.cell_len - right.cell_len - 2)
        t = left + Text(G["h"] * fill + " ", style="bright_black") + right
        self.query_one("#top", Static).update(t)

    def render_menu(self) -> None:
        st = states(self.snap)
        t = Text()
        t.append(f"  {G['rail']}\n", style="bright_black")
        for i, item in enumerate(MENU):
            if not item:
                t.append(f"  {G['rail']}\n", style="bright_black")
                continue
            on = i == self.sel
            s = st.get(item, "off")
            t.append("  ")
            t.append(G["mark"] if on else G["rail"], style="bright_white" if on else "bright_black")
            t.append(" ")
            name_style = "bold bright_white" if on else ("bright_black" if s == "off" else "white")
            t.append(f"{item:<12}", style=name_style)
            t.append(G["mark"], style=SC[s])
            t.append("\n")
        self.query_one("#menu", Static).update(t)
        here = MENU[self.sel]
        m = Text("\n").join(Text("  ") + ln for ln in draw_map(st, self.snap, here=here).split("\n"))
        self.query_one("#map", Static).update(m)

    def render_log(self) -> None:
        t = Text()
        if not self.snap.journal:
            t.append("no warnings in the system log", style="bright_black")
        for line in self.snap.journal:
            parts = line.split(None, 4)
            when = " ".join(parts[:3]) if len(parts) >= 3 else ""
            msg = parts[4] if len(parts) == 5 else line
            t.append(when[7:15] + "  ", style="bright_black")
            t.append(msg[: max(10, (self.size.width or 80) - 14)] + "\n", style="bright_yellow")
        self.query_one("#log", Static).update(t)

    def kv(self, t: Text, k: str, v: Text | str, style: str = "white") -> None:
        t.append(f"{k:<11}", style="bright_black")
        t.append_text(v if isinstance(v, Text) else Text(str(v), style=style))
        t.append("\n")

    def render_detail(self) -> None:
        s, item = self.snap, MENU[self.sel]
        st = states(s)
        t = Text()
        t.append(item, style="underline bright_white")
        t.append("   ")
        t.append(G["mark"], style=SC[st.get(item, "off")])
        t.append("\n\n")
        sep = Text(f"  {G['dot']}  ", style="bright_black")
        if item == "SYSTEM":
            mp = s.mem_used * 100 // s.mem_total
            self.kv(t, "cpu", meter(s.cpu) + Text(f" {s.cpu}%", style="bright_white"))
            self.kv(t, "load", "  ".join(f"{x:.2f}" for x in s.load) + f"   ({os.cpu_count()} threads)")
            self.kv(t, "memory", meter(mp) + Text(f" {human(s.mem_used)}/{human(s.mem_total)}", style="bright_white"))
            if s.swap_total:
                self.kv(t, "swap", meter(s.swap_used * 100 // s.swap_total) + Text(f" {human(s.swap_used)}", style="white"))
            if s.temp is not None:
                self.kv(t, "cpu temp", f"{s.temp}°C", style="bright_magenta" if s.temp >= 80 else "white")
            self.kv(t, "uptime", s.uptime)
            self.kv(t, "kernel", s.kernel)
            t.append("\n")
            t.append("TOP PROCESSES\n", style="bright_black")
            for comm, c, m in s.procs:
                t.append(f"  {comm[:18]:<18} ", style="white")
                t.append(f"cpu {c:>5}%   mem {m:>5}%\n", style="bright_black")
        elif item == "SERVICES":
            if s.failed:
                self.kv(t, "failed", ", ".join(s.failed), style="bright_red")
            else:
                self.kv(t, "systemd", "all running", style="green")
            t.append("\n")
            for name, state in s.services.items():
                col = "green" if state == "active" else ("bright_red" if state == "failed" else "bright_black")
                t.append("  ")
                t.append(G["mark"], style=col)
                t.append(f" {name:<22}", style="white" if state == "active" else "bright_black")
                t.append(f"{state}\n", style=col)
        elif item == "NETWORK":
            for n, ip in s.ifaces:
                self.kv(t, n, ip, style="bright_white")
            if not s.ifaces:
                self.kv(t, "lan", "no address", style="bright_red")
            self.kv(t, "tailnet", s.tailnet or "down", style="bright_white" if s.tailnet else "bright_magenta")
            self.kv(t, "traffic", f"in {human(s.rx)}/s   out {human(s.tx)}/s")
            self.kv(t, "ssh", f"{s.ssh_sessions} session{'s' if s.ssh_sessions != 1 else ''}")
        elif item == "STORAGE":
            rp = s.root_used * 100 // s.root_total
            if s.pool:
                p = s.pool
                self.kv(t, f"pool", Text(f"{p['name']}  ", style="bright_white") + Text(p["health"].lower(), style="green" if p["health"] == "ONLINE" else "bright_red"))
                self.kv(t, "used", meter(p["cap"]) + Text(f" {p['alloc']}/{p['size']}", style="bright_white"))
            else:
                self.kv(t, "pool", "not created yet (6 TB Exos)", style="bright_black")
            self.kv(t, "system", meter(rp) + Text(f" {human(s.root_used)}/{human(s.root_total)}", style="bright_white"))
            t.append("\nDRIVES\n", style="bright_black")
            for name, size, model in s.disks:
                t.append(f"  {name:<9}{size:>7}  ", style="white")
                t.append(f"{model}\n", style="bright_black")
        elif item == "SYNC":
            self.kv(t, "syncthing", "running" if s.syncthing == "active" else "not set up",
                    style="green" if s.syncthing == "active" else "bright_black")
            if s.backup_age_h is None:
                self.kv(t, "backup", "no record yet", style="bright_black")
            else:
                self.kv(t, "backup", f"last snapshot {s.backup_age_h}h ago",
                        style="bright_magenta" if s.backup_age_h >= 48 else "white")
            t.append("\nThe backup line reads ~/.cache/bigshell/backup-last,\nwhich the backup job will write after each run.\n", style="bright_black")
        elif item == "SHARES":
            on = s.services.get("smbd") == "active"
            self.kv(t, "samba", "running" if on else "not set up", style="green" if on else "bright_black")
            for sh_ in s.shares:
                t.append("  ")
                t.append(G["mark"], style="green" if on else "bright_black")
                t.append(f" {sh_}\n", style="white")
        elif item == "UPDATES":
            self.kv(t, "apt", f"{s.updates} pending" if s.updates else "up to date",
                    style="bright_yellow" if s.updates else "green")
            if s.reboot:
                self.kv(t, "reboot", "required", style="bright_yellow")
            t.append("\nTo update: press T, then run\n", style="bright_black")
            t.append("  sudo apt update && sudo apt upgrade\n", style="white")
        elif item == "BALAMB":
            if not s.balamb:
                t.append("Balamb isn't on this server yet.\n\n", style="white")
                t.append("Once the archive lives here, put its path in\n", style="bright_black")
                t.append("  ~/.config/bigshell/balamb\n", style="white")
                t.append("and each realm lights up on the map.\n", style="bright_black")
            else:
                self.kv(t, "location", str(s.balamb), style="bright_white")
                t.append("\n")
                for name, n in s.realms.items():
                    t.append("  ")
                    t.append(G["mark"], style="bright_black" if n is None else ("bright_magenta" if name == "quarantine" and n else "green"))
                    t.append(f" {name:<12}", style="white" if n is not None else "bright_black")
                    t.append(("missing" if n is None else f"{n} items") + "\n", style="bright_black")
        self.query_one("#detail", Static).update(t)


def main() -> None:
    intro = "--no-intro" not in sys.argv
    Desk(intro=intro).run()


if __name__ == "__main__":
    main()
