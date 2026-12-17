# BIG SHELL MANUAL

Big Shell is the home server. It keeps the Balamb archive on a 6 TB drive,
shares it on the network, runs Fulton, and backs it up to B2.

Open this page anytime with `manual`. To jump to a section, add a word:
`manual esthar`, `manual reboot`, `manual drive`.
Inside this page: arrow keys or space to scroll, `/word` to search, `q` to quit.


## AFTER EVERY REBOOT: UNLOCK ESTHAR

Esthar is the encrypted realm. Every time the server starts it is LOCKED:
its folder exists but is empty, and nothing can read it.

    esthar            is it locked or open?
    esthar unlock     type the passphrase and open it
    esthar lock       close it again (when nothing is using it)

The login banner shows "esthar locked" while it is locked.

The passphrase is NOT stored on the server. Keep it in the password manager.
Without it, nothing can open Esthar, not even a
reinstall. The B2 backup copies are encrypted separately with the Restic key.


## WHERE THINGS ARE

    /srv/balamb             the archive (ZFS pool "balamb" on the 6 TB drive)
    /srv/balamb/highwind    Highwind realm
    /srv/balamb/ganymede    Ganymede realm
    /srv/balamb/esthar      Esthar realm (encrypted, see above)
    /srv/balamb/intake      the intake share: files waiting for Fulton
    /srv/balamb/registry    Fulton's registry, plans and reports
    /srv/tanker             Tanker: casual holding space, NOT the archive
    ~/bigshell-config       this theme, its commands and this manual

The system itself (Ubuntu) lives on the small NVMe drive. The archive
drive holds only Balamb, so a reinstall of Ubuntu never touches it.
After a reinstall: `sudo apt install zfsutils-linux`, then
`sudo zpool import balamb`, then `esthar unlock`.


## EVERYDAY COMMANDS

    status            one-screen status board
    desk              terminal desktop with the strut map
    esthar            lock or unlock the encrypted realm
    manual            this page
    bigshell          every Big Shell command in one list
    bigshell update   get the newest commands and manual from GitHub

Connect from the PC: `ssh raiden@bigshell` (works anywhere over Tailscale).
Copy files from the PC with scp, e.g. `scp file.pdf raiden@bigshell:/srv/balamb/highwind/`.


## FULTON: FILING THINGS INTO THE ARCHIVE

Big Shell is the original copy of Balamb. Files come in through the
intake share, Fulton files them, and Big Shell backs them up to B2.

  1. Drop a folder into \\bigshell\intake from Explorer (copy, don't
     move: the PC keeps its copy until the final wipe). Sign in as raiden
     with the Samba password.
  2. Open http://bigshell in a browser (any device with Tailscale on).
     Point at the folder in intake, plan, fix anything flagged, apply.
  3. Fulton backs up to B2 and verifies the batch on its own, in the
     background: you can bring in the next folder straight away. The
     upload is its own service (balamb-upload), so restarting or updating
     Fulton never stops it. Anything filed while it runs gets a follow-up
     upload. The Check screen shows each plan as "verified" once all three
     checks pass.

Sensitive files: `esthar unlock` first, then use \\bigshell\esthar-intake
instead. It only opens while Esthar is unlocked, so nothing ever lands
unencrypted.

    fulton plans              every plan, and whether it is verified
    fulton verify --pending   verify by hand (the nightly backup does it)
    fulton-update restart     if the page stops answering
    journalctl -u fulton -n 30       what Fulton said lately
    systemctl status balamb-upload   is a background upload running?
    tail -f ~/.cache/bigshell/upload.log   follow it from the terminal

Install or update Fulton itself (it is a private repository, so the
server needs a GitHub sign-in once: `gh auth login`):

    pipx install git+https://github.com/ludensg/fulton    first time
    ./install.sh --fulton                                start it as a service
    fulton-update                                        later: everything at once

`fulton-update` pulls this config, installs the latest Fulton, and
restarts it (reinstalling the service first if the config changed). If
Fulton is in the middle of filing, planning or verifying, it stops and
tells you to wait; `fulton-update --force` goes ahead anyway. A
background upload or the nightly backup is its own service and keeps
running through the restart. `fulton-update check` only says what's new.
(Plain `fulton update` installs the new version but leaves the old one
running until Fulton restarts.)


## REORGANISING BALAMB BY HAND

You can tidy Balamb directly, without going through Fulton. The archive
is read-only until you flip the switch, so changes are always deliberate:

    balamb               read-only or writable?
    balamb unlock        writable for 4 hours (balamb unlock 8, or 0 = until locked)
    balamb lock          read-only again, and Fulton catches up right away

While it's unlocked, open \\bigshell\balamb-edit in Explorer and work as
usual: make subfolders, move, rename, add files. Moves inside the share
happen on the server, so even big folders move instantly. Esthar and the
registry never appear there (a locked Esthar is an empty folder, and
anything put in it would land unencrypted); reorganise Esthar on the
server itself, after `esthar unlock`. A reboot always starts read-only.
You can also work in a terminal or the `gui` desktop as raiden.

When you lock it again (and every night before the backup), Fulton
reconciles:

  - Moves and renames are found by hash, and the registry follows them.
    A new subfolder name (say "Funny" inside a trip folder) becomes a
    tag suggestion; accept it on the Check screen or with
    `fulton reconcile --accept-tags`.
  - A file you add inside a filed folder joins that batch. A folder you
    add on its own shows up as "not catalogued yet"; catalogue it where
    it is with `fulton adopt PATH` (or the button on the Check screen).
  - A file that is gone with no recorded deletion is brought back, from
    the newest ZFS snapshot or else from B2, into a `_recovered` folder
    next to where it lived. Look at it there: move it back where it
    belongs, or delete it from `_recovered` to confirm you meant to delete
    it. Nothing is ever deleted by Fulton.
  - If more than a tenth of the archive (or 25 files) vanishes at once,
    Fulton brings nothing back and raises an alarm instead: that looks
    like a missing disk, not a tidy-up. Check `zpool status`.
  - Files edited in place and exact duplicates are listed, not touched.

Esthar is only checked while it is unlocked; a locked night leaves it
alone. Run it yourself any time:

    fulton reconcile --dry-run   what it would do, changing nothing
    fulton reconcile             do it now
    fulton adopt PATH            catalogue a hand-added folder in place
    balamb-backup last           how last night's reconcile went

The `status` board shows "missing files" in yellow if a night found
missing files it couldn't bring back.


## BACKUPS

Every night at 1:30 AM Big Shell reconciles hand changes (see above),
backs up /srv/balamb to B2 (Restic), then verifies every filed batch that isn't verified yet. "Verified" means
all three of these passed:

  - the snapshot finished,
  - `restic check` found no problems (it also reads back a slice of data),
  - every file of the batch came back from B2 with the same SHA-256 hash.

Esthar is backed up as its own snapshot, and only while it is unlocked.
A locked night just skips it; unlock it and run `balamb-backup`.

    balamb-backup             reconcile, back up now, and verify
    balamb-backup reconcile   reconcile only
    balamb-backup last        when it last ran and how it went
    balamb-backup verify      verify only
    balamb-backup sample      spot check: 50 random files from B2

On the first Sunday of each month a spot check restores 50 random files
from B2 and compares their hashes. The `status` board shows the last
backup, and "verify failed" in red if a check ever fails. If it does:
keep every original copy, and get help with `balamb-backup last`.

Nothing here ever forgets or prunes snapshots. The backup settings and
password are in ~/.config/balamb/ (private) and in the password manager.
Never put them in this repo.

The old nightly pull (`balamb-pull`, which copied the PCs' backups down)
is retired once Big Shell has its own verified backup:
`balamb-pull retire`. The PCs' old snapshots stay in B2.


## TANKER: CASUAL HOLDING SPACE

Tanker is for things that don't belong in the archive: a moving
inventory, files parked for a while, anything you just want on the
server. Drop them in \\bigshell\tanker (or /srv/tanker over SSH).

  - Fulton never touches it, and nothing in it is catalogued.
  - It is NOT backed up to B2. Its only undo is the automatic snapshots
    below, which live on the same drive. If the drive dies, Tanker is
    gone. Anything you can't lose belongs in the archive instead: move
    it to intake and file it with Fulton.

    zfs list balamb/tanker      how much space Tanker uses


## UNDO: AUTOMATIC SNAPSHOTS

ZFS takes a snapshot of the archive every hour (kept 2 days) and every
day (kept a month). Deleted or overwrote something by mistake? Copy it
back from the snapshot folder, no download needed:

    ls /srv/balamb/highwind/.zfs/snapshot/            pick a time (Tanker: /srv/tanker/.zfs/snapshot/)
    cp -a /srv/balamb/highwind/.zfs/snapshot/NAME/path/to/file  /srv/balamb/highwind/path/to/

    zfs list -t snapshot       every snapshot and the space it holds

A deleted file keeps using space until the last snapshot holding it
expires. Snapshots live on the same drive, so they are an undo button,
not a backup: B2 is the backup.


## REBOOT AND SHUTDOWN

    sudo reboot       restart (then: esthar unlock)
    sudo poweroff     shut down; press the power button to start again

It is fine to leave Big Shell on all the time. It is built for that.
Unplug it only after `sudo poweroff` and once the power light is off.
After a power cut it should start again by itself (BIOS: Advanced >
Power-On Options > After Power Loss = Power On). Esthar will be locked.


## DRIVE HEALTH

    zpool status            pool health. Want: state ONLINE, all errors 0
    zfs list                space used per realm
    sudo smartctl -H /dev/disk/by-id/ata-ST6000*    drive's own health check

ZFS checks every file against a checksum when it is read, and Ubuntu runs
a full check of the drive (a "scrub") automatically once a month, on the
second Sunday. `zpool status` shows when the last scrub ran and whether it
found anything.

There is only one archive drive for now, so ZFS can find damage but not
repair it by itself. The repair copy is the Restic backup in B2. A second
drive can be added later as a mirror (zpool attach) to repair in place.


## IF SOMETHING LOOKS WRONG

  Pool not ONLINE, or errors above 0 in zpool status
      Don't write anything new. Run `zpool status -v` and
      `sudo smartctl -a /dev/disk/by-id/ata-ST6000*` and get help with
      the output.

  Esthar won't unlock
      The passphrase is case-sensitive and the keyboard layout matters.
      Check the password manager copy. If `esthar` says "no dataset",
      the pool is not imported: `sudo zpool import balamb`.

  /srv/balamb is empty after a reboot
      `sudo zpool import balamb`, then `zfs mount -a`.

  Can't connect over SSH
      At home: same Wi-Fi as the server? A phone hotspot or a VPN
      blocks it. Away: is Tailscale on? Plug a monitor and keyboard into
      the server as a last resort; the same login works there.


## SHARES

    \\bigshell\balamb          the whole archive, READ-ONLY
    \\bigshell\balamb-edit     the archive, writable, only after `balamb unlock`
    \\bigshell\intake          drop files here (writable)
    \\bigshell\esthar-intake   sensitive files, only while Esthar is open
    \\bigshell\tanker          casual holding space (writable)
    \\bigshell\bigshell        ALL of the above in one drive (map this one)

\\bigshell\bigshell is the one to map as a drive letter on the PC. Its
folders are DFS links to the shares above, so each folder keeps its own
rules: balamb is still read-only, esthar-intake still refuses while Esthar
is locked, balamb-edit only opens after `balamb unlock`. You can't drop
files loose at the top; open a folder first. Moving a file from one folder
to another (say intake to tanker) is a copy then delete, not instant,
because they are different shares underneath.

On the PC (PowerShell; asks for the Samba password):

    net use Z: \\100.122.19.89\bigshell /user:raiden /persistent:yes

All of them need the Samba password (`sudo smbpasswd -a raiden` sets it)
and answer only the home network and Tailscale.


## STILL TO SET UP

The sender (hashes a folder on the PC and copies it into intake), then
per-machine checkers and a status page. Maybe Syncthing.
