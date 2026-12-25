"""Runs bin/lookout against a pretend server: python3 -m unittest discover -s tests"""
import datetime
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest

LOOKOUT = pathlib.Path(__file__).resolve().parent.parent / "bin/lookout"
SYSTEMCTL = """#!/bin/sh
if [ "$1" = is-active ]; then
  if grep -qx "$2" "$FAKE/stopped"; then echo inactive; exit 3; fi
  if grep -qx "$2" "$FAKE/running"; then echo activating; exit 3; fi
  case $2 in balamb-backup.service|balamb-upload.service) echo inactive; exit 3;; esac
  echo active
else cat "$FAKE/failed"; fi
"""
ZPOOL = """#!/bin/sh
if [ "$1" = status ]; then cat "$FAKE/pool"; else cat "$FAKE/cap"; fi
"""


def ago(hours):
    return (datetime.datetime.now().astimezone() - datetime.timedelta(hours=hours)).isoformat(timespec="seconds")


class Lookout(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.addCleanup(self.box.cleanup)
        self.home = pathlib.Path(self.box.name)
        self.cache = self.home / ".cache/bigshell"
        self.cache.mkdir(parents=True)
        for name, text in {"systemctl": SYSTEMCTL, "zpool": ZPOOL, "zfs": '#!/bin/sh\ncat "$FAKE/snapshot"\n'}.items():
            (self.home / name).write_text(text)
            (self.home / name).chmod(0o755)
        for name, text in {"stopped": "", "running": "", "failed": "", "pool": "pool 'balamb' is healthy\n", "cap": "2%\n",
                           "snapshot": "%d\n" % (time.time() - 600)}.items():
            self.fake(name, text)
        self.backup("ok", 9)
        (self.cache / "verify-last").write_text(ago(9) + " ok --pending\n")
        (self.cache / "reconcile-last").write_text(ago(9) + " ok\n")

    def fake(self, name, text):
        (self.home / name).write_text(text)

    def backup(self, result, hours):
        (self.cache / "backup-last").write_text(ago(hours) + "\n")
        (self.cache / "backup-last.json").write_text(json.dumps({"result": result, "note": "/srv/balamb/secret"}))

    def run_it(self, *args):
        return subprocess.run([sys.executable, str(LOOKOUT), *args], capture_output=True, text=True, env={
            **os.environ, "HOME": str(self.home), "FAKE": str(self.home), "BS_TANKER": str(self.home / "tanker"), "PATH": "%s:%s" % (self.home, os.environ["PATH"])})

    def says(self, *lines):
        self.assertEqual(self.run_it().stdout.splitlines(), list(lines))

    def test_a_good_day(self):
        self.says("All is well")

    def test_a_failed_backup_says_nothing_private(self):
        self.backup("failed", 9)
        self.says("The last backup to the cloud failed")

    def test_a_backup_that_never_ran(self):
        self.backup("ok", 31)
        self.says("There was no good backup for more than 30 hours")
        self.fake("running", "balamb-upload.service\n")
        self.says("All is well")

    def test_no_records_at_all(self):
        for one in self.cache.iterdir():
            one.unlink()
        self.says("There is no record of a good backup")

    def test_a_broken_record(self):
        (self.cache / "backup-last").write_text("nonsense\n")
        (self.cache / "backup-last.json").write_text("{")
        self.says("There was no good backup for more than 30 hours")

    def test_checks_of_the_archive(self):
        (self.cache / "verify-last").write_text(ago(1) + " failed --pending\n")
        (self.cache / "reconcile-last").write_text(ago(1) + " attention\n")
        self.says("A check of the backup found a problem. Keep every original copy", "Files are missing from the archive")

    def test_jobs(self):
        self.fake("stopped", "balamb-backup.timer\nfulton.service\n")
        self.fake("failed", "fulton.service loaded failed failed Fulton\nbalamb-sample.service loaded failed failed Check\n"
                            "bigshell-lookout.service loaded failed failed Me\n")
        self.says("The nightly backup is switched off", "Fulton is not running", "This job failed: balamb-sample.service")

    def test_drives(self):
        self.fake("snapshot", "%d\n" % (time.time() - 4 * 3600))
        self.fake("cap", "91%\n")
        self.says("There was no new snapshot for more than 3 hours", "The archive's drive is 91% full")
        self.fake("pool", "  pool: balamb\n state: DEGRADED\n")
        self.says("The archive's drive reports a problem")

    def test_the_report(self):
        report = self.home / "tanker/big-shell-report.json"
        self.assertIn("could not be written", self.run_it("write").stderr)
        report.parent.mkdir()
        self.run_it()
        self.assertFalse(report.exists(), "looking writes nothing")
        self.run_it("write")
        self.assertEqual(json.loads(report.read_text())["problems"], [])
        self.backup("failed", 1)
        self.run_it("write")
        found = json.loads(report.read_text())
        self.assertEqual(found["problems"], ["The last backup to the cloud failed"])
        self.assertLess(time.time() - datetime.datetime.fromisoformat(found["when"]).timestamp(), 60)
        self.run_it("test")
        self.assertEqual(json.loads(report.read_text())["problems"], ["This is only a test"])
        self.assertEqual([one.name for one in report.parent.iterdir()], [report.name])


if __name__ == "__main__":
    unittest.main()
