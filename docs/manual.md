# BIG SHELL MANUAL

Big Shell is the home server. It keeps the Balamb archive on a 6 TB drive,
and later it will also share it on the network, sync it, and back it up.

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


## BACKUPS AND THE NIGHTLY PULL

The PCs back up their Balamb folders to B2 every night at 3 AM (Restic).
At 5:30 AM Big Shell pulls the newest backup of every drive into
/srv/balamb, so all drives end up in the same realm folders.

    balamb-pull             pull now
    balamb-pull last        when it last ran and how it went
    balamb-pull --dry-run   show what would change

The pull never deletes. A file removed on a PC stays here until the
Clean-up function handles it. Esthar is pulled only while it is
unlocked; after a reboot, `esthar unlock` and it catches up next run
(or run `balamb-pull` by hand). The `status` board shows the last pull.

The backup settings and password are in ~/.config/balamb/ (private).
They are also in the password manager. Never put them in this repo.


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


## STILL TO SET UP

Samba (shares for the PC), then maybe Syncthing.
