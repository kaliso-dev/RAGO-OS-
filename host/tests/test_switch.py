#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Rago OS (M6) : tests du Fast OS Switch côté Linux (host/lib/rago_switch.py).

Sans root, sans firmware, sans redémarrage : faux efibootmgr (variables EFI dans
un fichier JSON), faux systemctl / rago-profiled / rago-library qui notent leurs
appels, faux /proc et /sys (RAGO_SWITCH_SYSROOT), RAGO-COMM dans un dossier
temporaire (montage simulé). On vérifie :
  - lecture d'efibootmgr (versions 17 et 18) et choix de l'entrée Windows,
    avec refus quand il y a plusieurs Windows sans réglage ;
  - préparation de l'hibernation (mode reboot, lockdown, resume, swap, NVIDIA) ;
  - choix du mode (session légère / chargée) ;
  - bascule complète : ordre des étapes, demande dans RAGO-COMM, BootNext,
    réglage HibernateMode=reboot, et annulation propre si quelque chose échoue ;
  - retour : résultat de Windows lu, historique, nettoyage ;
  - service, crochet de veille et script d'installation.
Usage : python3 host/tests/test_switch.py [-v]
"""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
LIB = os.path.join(REPO, "host", "lib", "rago_switch.py")
spec = importlib.util.spec_from_file_location("rago_switch", LIB)
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)

WIN_PU = "11111111-2222-3333-4444-555555555555"
OTHER_PU = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
LINUX_PU = "99999999-8888-7777-6666-555555555555"

EFI_V17 = (
    "BootCurrent: 0005\nTimeout: 0 seconds\nBootOrder: 0005,0001,2001\n"
    "Boot0001* Windows Boot Manager\tHD(1,GPT,%s,0x800,0x82000)/File(\\EFI\\Microsoft\\Boot\\bootmgfw.efi)WINDOWS.........\n"
    "Boot0005* Rago OS\tHD(1,GPT,%s,0x800,0x100000)/File(\\EFI\\systemd\\shimx64.efi)\n"
    "Boot2001* EFI USB Device\tRC\n" % (WIN_PU.upper(), LINUX_PU))
EFI_V18 = (
    "BootCurrent: 0005\nBootNext: 0003\nBootOrder: 0005,0001,0003\n"
    "Boot0001* Windows Boot Manager\tHD(1,GPT,%s,0x800,0x82000)/\\EFI\\Microsoft\\Boot\\bootmgfw.efi\n"
    "Boot0003* Windows Boot Manager\tHD(2,GPT,%s,0x800,0x82000)/\\EFI\\Microsoft\\Boot\\bootmgfw.efi\n"
    "Boot0005* Rago OS\tHD(1,GPT,%s,0x800,0x100000)/\\EFI\\systemd\\shimx64.efi\n" % (OTHER_PU, WIN_PU, LINUX_PU))

FAKE_EFIBOOTMGR = r'''#!/usr/bin/env python3
import json, os, sys
p = os.environ["FAKE_EFI"]
st = json.load(open(p))
a = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write("efibootmgr " + " ".join(a) + "\n")
if os.environ.get("FAKE_EFI_FAIL") and a and a[0] != "-v":
    print("efibootmgr: Could not set BootNext", file=sys.stderr); sys.exit(5)
if a == ["--delete-bootnext"]:
    st["next"] = None
elif len(a) == 2 and a[0] == "--bootnext":
    if not os.environ.get("FAKE_EFI_IGNORE"):
        st["next"] = a[1].upper()
elif a != ["-v"]:
    sys.exit(2)
json.dump(st, open(p, "w"))
print("BootCurrent: 0005")
if st["next"]:
    print("BootNext: " + st["next"])
print("BootOrder: " + ",".join(sorted(st["entries"])))
for n, (label, pu, path) in sorted(st["entries"].items()):
    print("Boot%s* %s\tHD(1,GPT,%s,0x800,0x82000)/File(%s)" % (n, label, pu, path))
'''
FAKE_CMD = r'''#!/bin/sh
echo "$(basename "$0") $*" >> "$FAKE_LOG"
v=$(echo "$(basename "$0")_$1" | tr 'a-z-' 'A-Z_')
eval "code=\${FAKE_CODE_$v:-0}"
[ "$code" = 0 ] || echo "échec simulé de $(basename "$0") $1" >&2
exit "$code"
'''

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def write(path, text, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w" if isinstance(text, str) else "wb") as f:
        f.write(text)
    if mode is not None:
        os.chmod(path, mode)


def fake_disks(root, layout, comm=None):
    """Faux /dev et /sys : layout = {disque: [(partition, partuuid ou None)]} ;
    comm = partition qui porte l'étiquette RAGO-COMM. Rend le chemin de RAGO-COMM."""
    for disk, parts in layout.items():
        os.makedirs(os.path.join(root, "sys/devices/fake", disk), exist_ok=True)
        os.makedirs(os.path.join(root, "sys/class/block"), exist_ok=True)
        _link(os.path.join(root, "sys/class/block", disk), "../../devices/fake/" + disk)
        write(os.path.join(root, "dev", disk), "")
        for part, pu in parts:
            write(os.path.join(root, "sys/devices/fake", disk, part, "partition"), "1\n")
            _link(os.path.join(root, "sys/class/block", part), "../../devices/fake/%s/%s" % (disk, part))
            write(os.path.join(root, "dev", part), "")
            if pu:
                os.makedirs(os.path.join(root, "dev/disk/by-partuuid"), exist_ok=True)
                _link(os.path.join(root, "dev/disk/by-partuuid", pu), "../../" + part)
    if comm:
        os.makedirs(os.path.join(root, "dev/disk/by-label"), exist_ok=True)
        _link(os.path.join(root, "dev/disk/by-label/RAGO-COMM"), "../../" + comm)
        return os.path.join(root, "dev/disk/by-label/RAGO-COMM")
    return None


def _link(path, target):
    if os.path.lexists(path):
        os.unlink(path)
    os.symlink(target, path)


# Disposition par défaut : micro-Windows et RAGO-COMM sur sda, autre Windows sur nvme0n1.
DISKS = {"sda": [("sda1", WIN_PU), ("sda2", None), ("sda3", LINUX_PU)], "nvme0n1": [("nvme0n1p1", OTHER_PU)]}


class Env:
    """Tout le décor d'une bascule dans un dossier temporaire."""

    def __init__(self, entries=None):
        self.d = tempfile.mkdtemp(prefix="rago-m6-")
        self.root = os.path.join(self.d, "sys")
        self.state = os.path.join(self.d, "state")
        self.comm = os.path.join(self.d, "comm")
        self.bin = os.path.join(self.d, "bin")
        self.log = os.path.join(self.d, "calls.log")
        self.efi = os.path.join(self.d, "efi.json")
        os.makedirs(self.comm)
        write(self.log, "")
        if entries is None:
            entries = {"0001": ["Windows Boot Manager", WIN_PU, "\\EFI\\Microsoft\\Boot\\bootmgfw.efi"],
                       "0005": ["Rago OS", LINUX_PU, "\\EFI\\systemd\\shimx64.efi"]}
        with open(self.efi, "w") as f:
            json.dump({"next": None, "entries": entries}, f)
        write(os.path.join(self.bin, "efibootmgr"), FAKE_EFIBOOTMGR, 0o755)
        for n in ("systemctl", "rago-profiled", "rago-library"):
            write(os.path.join(self.bin, n), FAKE_CMD, 0o755)
        self.set_sys()
        self.add_proc(100, 1000, "steam")
        self.add_proc(101, 1000, "gamescope")
        self.add_proc(102, 0, "Xorg-root")
        self.comm_dev = fake_disks(self.root, DISKS, comm="sda2")
        self.comm_conf = os.path.join(self.d, "rago-comm.conf")
        write(self.comm_conf, "RAGO_COMM_DIR=%s\nRAGO_COMM_MOUNT=none\nRAGO_COMM_REQUIRE_VFAT=1\n"
              "RAGO_COMM_DEVICE=%s\n" % (self.comm, self.comm_dev), 0o644)
        self.conf_path = os.path.join(self.d, "rago-switch.conf")
        self.conf_lines = {
            "RAGO_SWITCH_STATE_DIR": self.state,
            "RAGO_SWITCH_SLEEP_DROPIN": os.path.join(self.d, "run", "sleep.conf.d", "90-rago-switch.conf"),
            "RAGO_SWITCH_SYSROOT": self.root,
            "RAGO_SWITCH_PROFILE_DIRS": os.path.join(self.d, "profiles"),
            "RAGO_SWITCH_EFIBOOTMGR": os.path.join(self.bin, "efibootmgr"),
            "RAGO_SWITCH_SYSTEMCTL": os.path.join(self.bin, "systemctl"),
            "RAGO_SWITCH_PROFILED": os.path.join(self.bin, "rago-profiled"),
            "RAGO_SWITCH_LIBRARY": os.path.join(self.bin, "rago-library"),
        }
        self.save_conf()
        self.env = {"FAKE_EFI": self.efi, "FAKE_LOG": self.log}

    def save_conf(self, **extra):
        self.conf_lines.update(extra)
        write(self.conf_path, "".join("%s=%s\n" % kv for kv in self.conf_lines.items()), 0o644)

    def set_sys(self, state="freeze mem disk", disk="[platform] shutdown reboot suspend test_resume",
                lockdown="[none] integrity confidentiality", resume="254:1", cmdline="root=/dev/mapper/rago-root resume=/dev/mapper/rago-swap",
                mem_total_kb=16 * 2**20, mem_avail_kb=12 * 2**20, swaps=None, boot_id="b00t-1"):
        r = self.root
        write(os.path.join(r, "sys/power/state"), state + "\n")
        write(os.path.join(r, "sys/power/disk"), disk + "\n")
        write(os.path.join(r, "sys/power/resume"), resume + "\n")
        write(os.path.join(r, "sys/kernel/security/lockdown"), lockdown + "\n")
        write(os.path.join(r, "proc/cmdline"), cmdline + "\n")
        write(os.path.join(r, "proc/meminfo"), "MemTotal:       %d kB\nMemAvailable:   %d kB\n" % (mem_total_kb, mem_avail_kb))
        if swaps is None:
            swaps = [("/dev/zram0", 8 * 2**20, 0), ("/dev/dm-1", 16 * 2**20, 0)]
        write(os.path.join(r, "proc/swaps"), "Filename Type Size Used Priority\n" +
              "".join("%s partition %d %d 10\n" % s for s in swaps))
        write(os.path.join(r, "proc/sys/kernel/random/boot_id"), boot_id + "\n")

    def add_proc(self, pid, uid, comm):
        write(os.path.join(self.root, "proc", str(pid), "status"), "Name:\t%s\nUid:\t%d\t%d\t%d\t%d\n" % (comm, uid, uid, uid, uid))
        write(os.path.join(self.root, "proc", str(pid), "comm"), comm + "\n")

    def efi_state(self):
        with open(self.efi) as f:
            return json.load(f)

    def calls(self):
        with open(self.log) as f:
            return [l.strip() for l in f if l.strip()]

    def main(self, *args, **env):
        e = dict(self.env)
        e.update({k: str(v) for k, v in env.items()})
        old = dict(os.environ)
        os.environ.update(e)
        os.environ["RAGO_COMM_CONF"] = self.comm_conf
        orig = rs.rl.mount_info
        comm = os.path.realpath(self.comm)
        rs.rl.mount_info = lambda p: ("vfat", "/dev/fake-comm") if os.path.realpath(p) == comm else orig(p)
        out = io.StringIO()
        try:
            # Sorties gardées pour le test (pas d'affichage parasite dans le rapport).
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                return rs.main(["rago-switch"] + list(args), {"RAGO_SWITCH_CONF": self.conf_path})
        finally:
            self.output = out.getvalue()
            rs.rl.mount_info = orig
            os.environ.clear()
            os.environ.update(old)

    def conf(self):
        return rs.load_conf(self.conf_path)

    def close(self):
        shutil.rmtree(self.d)


GO = ["go", "--profile", "valorant", "--launcher", "riot", "--id", "valorant", "--name", "VALORANT"]


class EfiParsing(unittest.TestCase):
    def test_v17(self):
        st = rs.parse_efibootmgr(EFI_V17)
        self.assertEqual(st["current"], "0005")
        self.assertIsNone(st["next"])
        self.assertEqual(st["order"], ["0005", "0001", "2001"])
        self.assertEqual(st["entries"]["0001"]["partuuid"], WIN_PU)
        self.assertEqual(st["entries"]["0001"]["path"].lower(), rs.BOOTMGFW)
        self.assertIsNone(st["entries"]["2001"]["path"])
        self.assertEqual(list(rs.windows_entries(st)), ["0001"])

    def test_v18_and_bootnext(self):
        st = rs.parse_efibootmgr(EFI_V18)
        self.assertEqual(st["next"], "0003")
        self.assertEqual(sorted(rs.windows_entries(st)), ["0001", "0003"])
        self.assertEqual(st["entries"]["0003"]["partuuid"], WIN_PU)


class WindowsEntry(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="rago-m6-disks-")
        self.root = os.path.join(self.d, "root")
        self.comm_conf = os.path.join(self.d, "rago-comm.conf")
        self.use_disks(DISKS, "sda2")
        self.old_env = os.environ.get("RAGO_COMM_CONF")
        os.environ["RAGO_COMM_CONF"] = self.comm_conf

    def tearDown(self):
        if self.old_env is None:
            os.environ.pop("RAGO_COMM_CONF", None)
        else:
            os.environ["RAGO_COMM_CONF"] = self.old_env
        shutil.rmtree(self.d)

    def use_disks(self, layout, comm):
        shutil.rmtree(self.root, ignore_errors=True)
        dev = fake_disks(self.root, layout, comm) or os.path.join(self.root, "dev/disk/by-label/RAGO-COMM")
        write(self.comm_conf, "RAGO_COMM_DEVICE=%s\n" % dev, 0o644)

    def conf(self, **kv):
        c = dict(rs.DEFAULTS)
        c["RAGO_SWITCH_SYSROOT"] = self.root
        c.update(kv)
        return c

    def test_player_windows_alone_never_taken(self):
        # Cas trouvé sur la Victus : le seul Windows de la machine est celui du joueur
        # (autre disque), le micro-Windows n'est pas installé.
        st = rs.parse_efibootmgr("\n".join(l for l in EFI_V18.splitlines() if not l.startswith("Boot0003")))
        with self.assertRaises(rs.Blocked) as cm:
            rs.resolve_windows_entry(self.conf(), st)
        self.assertIn("autre disque", str(cm.exception))
        self.assertIn("Boot0001", str(cm.exception))

    def test_two_windows_auto_takes_the_one_on_comm_disk(self):
        self.assertEqual(rs.resolve_windows_entry(self.conf(), rs.parse_efibootmgr(EFI_V18)), "0003")

    def test_no_comm_partition_blocks(self):
        self.use_disks(DISKS, None)
        with self.assertRaises(rs.Blocked) as cm:
            rs.resolve_windows_entry(self.conf(), rs.parse_efibootmgr(EFI_V17))
        self.assertIn("RAGO-COMM", str(cm.exception))

    def test_both_windows_on_comm_disk_refused(self):
        self.use_disks({"sda": [("sda1", WIN_PU), ("sda2", None), ("sda4", OTHER_PU)]}, "sda2")
        with self.assertRaises(rs.Blocked) as cm:
            rs.resolve_windows_entry(self.conf(), rs.parse_efibootmgr(EFI_V18))
        self.assertIn("plusieurs Windows", str(cm.exception))

    def test_comm_on_whole_disk_node(self):
        # disk_of sur un disque entier (pas une partition) rend le disque lui-même.
        self.assertEqual(rs.disk_of(self.conf(), "/dev/sda"), "sda")
        self.assertEqual(rs.disk_of(self.conf(), "/dev/disk/by-partuuid/" + OTHER_PU), "nvme0n1")
        self.assertIsNone(rs.disk_of(self.conf(), "/dev/disk/by-partuuid/00000000-0000-0000-0000-000000000000"))

    def test_single_auto(self):
        self.assertEqual(rs.resolve_windows_entry(self.conf(), rs.parse_efibootmgr(EFI_V17)), "0001")

    def test_two_windows_by_partuuid(self):
        c = self.conf(RAGO_SWITCH_WINDOWS_ESP_PARTUUID=WIN_PU)
        self.assertEqual(rs.resolve_windows_entry(c, rs.parse_efibootmgr(EFI_V18)), "0003")

    def test_explicit_entry(self):
        st = rs.parse_efibootmgr(EFI_V18)
        self.assertEqual(rs.resolve_windows_entry(self.conf(RAGO_SWITCH_WINDOWS_ENTRY="0001"), st), "0001")
        for e, word in (("0005", "pas un Windows"), ("0009", "absente")):
            with self.assertRaises(rs.Blocked) as cm:
                rs.resolve_windows_entry(self.conf(RAGO_SWITCH_WINDOWS_ENTRY=e), st)
            self.assertIn(word, str(cm.exception))
        with self.assertRaises(rs.Blocked):
            rs.resolve_windows_entry(self.conf(RAGO_SWITCH_WINDOWS_ENTRY="0001", RAGO_SWITCH_WINDOWS_ESP_PARTUUID=WIN_PU), st)

    def test_no_windows(self):
        st = rs.parse_efibootmgr("BootCurrent: 0005\nBoot0005* Rago OS\tHD(1,GPT,%s,0x1,0x2)/File(\\EFI\\systemd\\shimx64.efi)\n" % LINUX_PU)
        with self.assertRaises(rs.Blocked) as cm:
            rs.resolve_windows_entry(self.conf(), st)
        self.assertIn("micro-Windows pas installé", str(cm.exception))


class Hibernation(unittest.TestCase):
    def setUp(self):
        self.e = Env()

    def tearDown(self):
        self.e.close()

    def status(self):
        return rs.hibernation_status(self.e.conf())

    def test_ready(self):
        ok, bad, notes = self.status()
        self.assertTrue(ok, bad)
        self.assertTrue(any("swap disque libre 16384 Mio" in n for n in notes))

    def test_problems(self):
        cases = [
            (dict(disk="[platform] shutdown suspend"), "reboot"),
            (dict(state="freeze mem"), "disk"),
            (dict(lockdown="none [integrity] confidentiality"), "lockdown=integrity"),
            (dict(resume="0:0", cmdline="root=/dev/mapper/rago-root"), "resume="),
            (dict(swaps=[("/dev/zram0", 32 * 2**20, 0)]), "aucun swap disque"),
            (dict(swaps=[("/dev/dm-1", 2 * 2**20, 0)]), "swap disque libre 2048 Mio < mémoire utilisée 4096 Mio"),
        ]
        for kw, word in cases:
            with self.subTest(kw=kw):
                self.e.set_sys(**kw)
                ok, bad, _ = self.status()
                self.assertFalse(ok)
                self.assertTrue(any(word in b for b in bad), bad)

    def test_resume_from_cmdline_only(self):
        self.e.set_sys(resume="0:0")
        self.assertTrue(self.status()[0])

    def test_nvidia(self):
        os.makedirs(os.path.join(self.e.root, "sys/module/nvidia"))
        write(os.path.join(self.e.root, "proc/driver/nvidia/params"), "PreserveVideoMemoryAllocations: 0\n")
        ok, bad, _ = self.status()
        self.assertFalse(ok)
        self.assertTrue(any("NVreg_PreserveVideoMemoryAllocations" in b and "nvidia-hibernate" in b for b in bad))
        write(os.path.join(self.e.root, "proc/driver/nvidia/params"), "EnableMSI: 1\nPreserveVideoMemoryAllocations: 1\n")
        w = os.path.join(self.e.root, "etc/systemd/system/systemd-hibernate.service.wants")
        os.makedirs(w)
        os.symlink("/usr/lib/systemd/system/nvidia-hibernate.service", os.path.join(w, "nvidia-hibernate.service"))
        ok, bad, notes = self.status()
        self.assertTrue(ok, bad)
        self.assertTrue(any("NVIDIA" in n for n in notes))


class Mode(unittest.TestCase):
    def setUp(self):
        self.e = Env()

    def tearDown(self):
        self.e.close()

    def test_light_session_is_rapide(self):
        self.assertEqual(rs.heavy_processes(self.e.conf()), [])
        self.assertEqual(rs.decide_mode(self.e.conf(), "auto", False)[0], "rapide")

    def test_heavy_session_is_preserve(self):
        self.e.add_proc(200, 1000, "firefox")
        self.e.add_proc(201, 1001, "libreoffice")
        self.e.add_proc(202, 65534, "nobody-thing")
        self.assertEqual(rs.heavy_processes(self.e.conf()), ["firefox", "libreoffice"])
        mode, why = rs.decide_mode(self.e.conf(), "auto", False)
        self.assertEqual(mode, "preserve")
        self.assertIn("firefox", why[0])

    def test_heavy_and_no_hibernation_refused(self):
        self.e.add_proc(200, 1000, "firefox")
        self.e.set_sys(lockdown="none [integrity] confidentiality")
        with self.assertRaises(rs.Blocked) as cm:
            rs.decide_mode(self.e.conf(), "auto", False)
        self.assertIn("--mode rapide --yes", str(cm.exception))

    def test_forced_modes(self):
        self.e.add_proc(200, 1000, "firefox")
        with self.assertRaises(rs.Blocked):
            rs.decide_mode(self.e.conf(), "rapide", False)
        self.assertEqual(rs.decide_mode(self.e.conf(), "rapide", True)[0], "rapide")
        self.assertEqual(rs.decide_mode(self.e.conf(), "preserve", False)[0], "preserve")
        self.e.set_sys(disk="[platform] shutdown")
        with self.assertRaises(rs.Blocked):
            rs.decide_mode(self.e.conf(), "preserve", False)

    def test_allow_list_from_conf(self):
        self.e.add_proc(200, 1000, "firefox")
        self.e.save_conf(RAGO_SWITCH_LIGHT_ALLOW="steam,gamescope,firefox")
        self.assertEqual(rs.decide_mode(self.e.conf(), "auto", False)[0], "rapide")


class Profiles(unittest.TestCase):
    def test_exes_from_json_and_toml(self):
        e = Env()
        try:
            pd = os.path.join(e.d, "profiles")
            shutil.copy(os.path.join(REPO, "profiles", "community", "fortnite.json"), pd + "/fortnite.json") if os.makedirs(pd) is None else None
            shutil.copy(os.path.join(REPO, "profiles", "community", "valorant.toml"), pd + "/valorant.toml")
            write(pd + "/bad.json", json.dumps({"match": {"exe": ["../evil.exe", "ok.exe", 3]}}))
            c = e.conf()
            self.assertEqual(rs.profile_exes(c, "fortnite"), ["FortniteClient-Win64-Shipping.exe"])
            self.assertEqual(rs.profile_exes(c, "valorant"), ["VALORANT-Win64-Shipping.exe"])
            self.assertEqual(rs.profile_exes(c, "bad"), ["ok.exe"])
            self.assertEqual(rs.profile_exes(c, "absent"), [])
        finally:
            e.close()


class Conf(unittest.TestCase):
    def test_repo_conf_is_valid(self):
        c = rs.load_conf(os.path.join(REPO, "host", "rago-switch.conf"))
        self.assertEqual(c["RAGO_SWITCH_WINDOWS_ENTRY"], "auto")
        self.assertEqual(c["RAGO_SWITCH_DEFAULT_MODE"], "auto")
        for k in ("RAGO_SWITCH_GAME_START_TIMEOUT", "RAGO_SWITCH_GAME_EXIT_GRACE", "RAGO_SWITCH_MAX_WINDOWS_BOOTS"):
            self.assertEqual(c[k], rs.DEFAULTS[k])

    def test_bad(self):
        d = tempfile.mkdtemp()
        try:
            p = os.path.join(d, "c")
            for text, word in (("FOO=1\n", "inconnu"), ("RAGO_SWITCH_WINDOWS_ENTRY=12\n", "Boot####"),
                               ("RAGO_SWITCH_DEFAULT_MODE=vite\n", "auto, rapide"), ("RAGO_SWITCH_GAME_EXIT_GRACE=0\n", "entier"),
                               ("RAGO_SWITCH_WINDOWS_ESP_PARTUUID=xyz\n", "PARTUUID"), ("RAGO_SWITCH_STATE_DIR=rel\n", "absolu")):
                write(p, text, 0o644)
                with self.assertRaises(rs.Failed) as cm:
                    rs.load_conf(p)
                self.assertIn(word, str(cm.exception))
            write(p, "RAGO_SWITCH_DEFAULT_MODE=auto\n", 0o666)
            with self.assertRaises(rs.Failed):
                rs.load_conf(p)
        finally:
            shutil.rmtree(d)


class Go(unittest.TestCase):
    def setUp(self):
        self.e = Env()
        os.makedirs(os.path.join(self.e.d, "profiles"))
        shutil.copy(os.path.join(REPO, "profiles", "community", "valorant.toml"), os.path.join(self.e.d, "profiles"))

    def tearDown(self):
        self.e.close()

    def req(self):
        with open(os.path.join(self.e.comm, "switch", "request.json")) as f:
            return json.load(f)

    def pending(self):
        return rs.read_state(self.e.conf(), "pending.json")

    def test_dry_run_writes_nothing(self):
        self.assertEqual(self.e.main(*GO, "--dry-run"), 0)
        self.assertEqual([c for c in self.e.calls() if not c.startswith("efibootmgr -v")], [])
        self.assertFalse(os.path.exists(os.path.join(self.e.comm, "switch")))
        self.assertIsNone(self.e.efi_state()["next"])
        # Seul le verrou peut y être (dans /run/rago sur une vraie machine).
        self.assertEqual(os.listdir(self.e.state) if os.path.isdir(self.e.state) else [], ["switch.lock"] if os.path.isdir(self.e.state) else [])

    def test_rapide(self):
        self.assertEqual(self.e.main(*GO), 0)
        calls = [c for c in self.e.calls() if not c.startswith("efibootmgr -v")]
        self.assertEqual(calls, ["rago-profiled prepare-switch --id valorant", "rago-library umount",
                                 "rago-library launch riot valorant --name VALORANT", "efibootmgr --bootnext 0001",
                                 "systemctl reboot"])
        self.assertEqual(self.e.efi_state()["next"], "0001")
        r = self.req()
        self.assertEqual(r["kind"], "rago-switch-request")
        self.assertRegex(r["nonce"], r"^[0-9a-f]{32}$")
        self.assertEqual(r["mode"], "rapide")
        self.assertEqual(r["game"]["exe"], ["VALORANT-Win64-Shipping.exe"])
        self.assertEqual(r["game"]["launch_request_id"], "launch-riot-valorant")
        self.assertIsNone(r["frame"])
        self.assertEqual(r["policy"], {"game_start_timeout_s": 900, "game_exit_grace_s": 20, "max_windows_boots": 3, "return": "reboot"})
        self.assertEqual(r["linux_boot_id"], "b00t-1")
        p = self.pending()
        self.assertEqual((p["nonce"], p["mode"], p["entry"], p["phase"]), (r["nonce"], "rapide", "0001", "armed"))
        self.assertFalse(os.path.exists(self.e.conf_lines["RAGO_SWITCH_SLEEP_DROPIN"]))
        self.assertTrue(os.path.exists(os.path.join(self.e.comm, "rago-comm.json")))

    def test_preserve_with_frame(self):
        self.e.add_proc(200, 1000, "firefox")
        fr = os.path.join(self.e.d, "frame.png")
        write(fr, PNG)
        self.assertEqual(self.e.main(*GO, "--frame", fr, "--exe", "Other.exe"), 0)
        self.assertIn("systemctl hibernate", self.e.calls())
        with open(self.e.conf_lines["RAGO_SWITCH_SLEEP_DROPIN"]) as f:
            self.assertIn("[Sleep]\nHibernateMode=reboot\n", f.read())
        r = self.req()
        self.assertEqual(r["mode"], "preserve")
        self.assertEqual(r["frame"], "switch/frame.png")
        self.assertEqual(r["game"]["exe"], ["Other.exe"])
        with open(os.path.join(self.e.comm, "switch", "frame.png"), "rb") as f:
            self.assertEqual(f.read(), PNG)

    def test_systemctl_failure_undoes_everything(self):
        self.e.add_proc(200, 1000, "firefox")
        self.assertEqual(self.e.main(*GO, FAKE_CODE_SYSTEMCTL_HIBERNATE=1), 1)
        self.assertIsNone(self.e.efi_state()["next"])
        self.assertIsNone(self.pending())
        self.assertFalse(os.path.exists(os.path.join(self.e.comm, "switch", "request.json")))
        self.assertFalse(os.path.exists(self.e.conf_lines["RAGO_SWITCH_SLEEP_DROPIN"]))
        with open(os.path.join(self.e.state, "history.jsonl")) as f:
            self.assertEqual(json.loads(f.readlines()[-1])["phase"], "cancelled")

    def test_bootnext_not_kept(self):
        self.assertEqual(self.e.main(*GO, FAKE_EFI_IGNORE=1), 1)
        self.assertIsNone(self.pending())
        self.assertNotIn("systemctl reboot", self.e.calls())

    def test_preconditions_block_before_any_change(self):
        cases = [dict(FAKE_CODE_RAGO_PROFILED_PREPARE_SWITCH=3), dict(FAKE_CODE_RAGO_PROFILED_PREPARE_SWITCH=1),
                 dict(FAKE_CODE_RAGO_LIBRARY_UMOUNT=1), dict(FAKE_CODE_RAGO_LIBRARY_LAUNCH=2)]
        for env in cases:
            with self.subTest(env=env):
                self.assertEqual(self.e.main(*GO, **env), 3)
                self.assertIsNone(self.e.efi_state()["next"])
                self.assertIsNone(self.pending())
                self.assertFalse(any(c.startswith("systemctl") for c in self.e.calls()))
        self.assertNotIn("rago-library launch riot valorant --name VALORANT",
                         [c for c in self.e.calls()][:3])

    def test_bootnext_already_set_elsewhere(self):
        st = self.e.efi_state()
        st["next"] = "0005"
        with open(self.e.efi, "w") as f:
            json.dump(st, f)
        self.assertEqual(self.e.main(*GO), 3)
        self.assertEqual(self.e.efi_state()["next"], "0005")

    def test_player_windows_on_other_disk_ignored(self):
        # Le Windows du joueur (autre disque) ne gêne pas : le micro-Windows est pris.
        st = self.e.efi_state()
        st["entries"]["0003"] = ["Windows Boot Manager", OTHER_PU, "\\EFI\\Microsoft\\Boot\\bootmgfw.efi"]
        with open(self.e.efi, "w") as f:
            json.dump(st, f)
        self.assertEqual(self.e.main(*GO), 0)
        self.assertEqual(self.e.efi_state()["next"], "0001")

    def test_only_player_windows_blocked(self):
        # Cas de la Victus : micro-Windows absent, seul le Windows du joueur existe.
        st = self.e.efi_state()
        st["entries"] = {"0003": ["Windows Boot Manager", OTHER_PU, "\\EFI\\Microsoft\\Boot\\bootmgfw.efi"],
                         "0005": ["Rago OS", LINUX_PU, "\\EFI\\systemd\\shimx64.efi"]}
        with open(self.e.efi, "w") as f:
            json.dump(st, f)
        self.assertEqual(self.e.main(*GO), 3)
        self.assertIn("autre disque", self.e.output)
        self.assertEqual([c for c in self.e.calls() if not c.startswith("efibootmgr -v")], [])
        self.assertIsNone(self.e.efi_state()["next"])

    def test_pending_blocks_second_switch(self):
        self.assertEqual(self.e.main(*GO), 0)
        self.assertEqual(self.e.main(*GO), 3)

    def test_refused_args(self):
        fr = os.path.join(self.e.d, "x.png")
        write(fr, b"GIF89a")
        for args in (["go", "--profile", "Bad", "--launcher", "riot", "--id", "valorant"],
                     ["go", "--profile", "v", "--launcher", "gog", "--id", "1"],
                     ["go", "--profile", "v", "--launcher", "steam", "--id", "abc"],
                     GO + ["--exe", "C:\\x.exe"], GO + ["--exe", "x.bat"], GO + ["--mode", "vite"],
                     GO + ["--frame", fr], ["go", "--profile", "v"], GO + ["--bizarre"]):
            with self.subTest(args=args):
                self.assertEqual(self.e.main(*args), 2)
        self.assertIsNone(self.e.efi_state()["next"])


class Return(unittest.TestCase):
    def setUp(self):
        self.e = Env()
        self.assertEqual(self.e.main(*GO), 0)
        self.nonce = rs.read_state(self.e.conf(), "pending.json")["nonce"]

    def tearDown(self):
        self.e.close()

    def history(self):
        with open(os.path.join(self.e.state, "history.jsonl")) as f:
            return [json.loads(l) for l in f]

    def windows_was_there(self, state="game_exited"):
        # Le firmware consomme BootNext ; Windows écrit son résultat.
        st = self.e.efi_state()
        st["next"] = None
        with open(self.e.efi, "w") as f:
            json.dump(st, f)
        write(os.path.join(self.e.comm, "switch", "result.json"),
              json.dumps({"schema": 1, "kind": "rago-switch-result", "nonce": self.nonce, "state": state}))

    def test_boot_return(self):
        self.windows_was_there()
        self.e.set_sys(boot_id="b00t-2")
        self.assertEqual(self.e.main("__return", "auto"), 0)
        h = self.history()[-1]
        self.assertEqual((h["phase"], h["returned_by"], h["windows_never_started"]), ("returned", "boot", False))
        self.assertEqual(h["windows_result"]["state"], "game_exited")
        self.assertIn("door_to_door_s", h)
        self.assertIsNone(rs.read_state(self.e.conf(), "pending.json"))
        self.assertFalse(os.path.exists(os.path.join(self.e.comm, "switch", "request.json")))
        self.assertNotIn("efibootmgr --delete-bootnext", self.e.calls())

    def test_resume_detected_by_boot_id(self):
        self.windows_was_there()
        self.assertEqual(self.e.main("__return", "auto"), 0)
        self.assertEqual(self.history()[-1]["returned_by"], "resume")

    def test_windows_never_started(self):
        self.assertEqual(self.e.main("__return", "boot"), 0)
        h = self.history()[-1]
        self.assertTrue(h["windows_never_started"])
        self.assertIsNone(h["windows_result"])
        self.assertIsNone(self.e.efi_state()["next"])
        self.assertIn("efibootmgr --delete-bootnext", self.e.calls())

    def test_result_of_another_switch_ignored(self):
        write(os.path.join(self.e.comm, "switch", "result.json"), json.dumps({"nonce": "0" * 32, "state": "game_exited"}))
        self.assertEqual(self.e.main("__return", "boot"), 0)
        self.assertIsNone(self.history()[-1]["windows_result"])

    def test_no_pending_only_removes_dropin(self):
        self.assertEqual(self.e.main("__return", "boot"), 0)
        n = len(self.history())
        write(self.e.conf_lines["RAGO_SWITCH_SLEEP_DROPIN"], "[Sleep]\nHibernateMode=reboot\n")
        self.assertEqual(self.e.main("__return", "resume"), 0)
        self.assertFalse(os.path.exists(self.e.conf_lines["RAGO_SWITCH_SLEEP_DROPIN"]))
        self.assertEqual(len(self.history()), n)

    def test_cancel_and_status(self):
        self.assertEqual(self.e.main("status", "--json"), 0)
        self.assertEqual(self.e.main("cancel"), 0)
        self.assertIsNone(self.e.efi_state()["next"])
        self.assertEqual(self.history()[-1]["phase"], "cancelled")
        self.assertEqual(self.e.main("cancel"), 0)
        self.assertEqual(self.e.main("status"), 0)


class Check(unittest.TestCase):
    def test_check_reports(self):
        e = Env()
        try:
            self.assertEqual(e.main("check"), 0)
            self.assertIn("OK      micro-Windows : Boot0001", e.output)
            self.assertEqual(e.main("check", "--json"), 0)
            self.assertEqual(json.loads(e.output)["auto_mode"], "rapide")
            e.save_conf(RAGO_SWITCH_WINDOWS_ENTRY="0009")
            self.assertEqual(e.main("check"), 1)
            self.assertIn("ÉCHEC   entrée Boot0009 absente", e.output)
            self.assertEqual([c for c in e.calls() if not c.startswith("efibootmgr -v")], [])
        finally:
            e.close()


class Files(unittest.TestCase):
    def read(self, *p):
        with open(os.path.join(REPO, *p), encoding="utf-8") as f:
            return f.read()

    def test_unit(self):
        u = self.read("host", "systemd", "rago-switch-return.service")
        self.assertIn("ExecStart=/usr/lib/rago/rago-switch-to-windows.sh __return auto", u)
        self.assertIn("ConditionPathExists=/var/lib/rago/switch/pending.json", u)
        self.assertIn("WantedBy=multi-user.target", u)
        self.assertEqual(rs.DEFAULTS["RAGO_SWITCH_STATE_DIR"], "/var/lib/rago/switch")

    def test_sleep_hook(self):
        h = os.path.join(REPO, "host", "systemd", "system-sleep", "rago-switch")
        self.assertTrue(os.stat(h).st_mode & stat.S_IXUSR)
        t = self.read("host", "systemd", "system-sleep", "rago-switch")
        self.assertIn("rm -f " + rs.DEFAULTS["RAGO_SWITCH_SLEEP_DROPIN"], t)
        self.assertIn("--no-block start rago-switch-return.service", t)
        d = tempfile.mkdtemp()
        try:
            # pre : ne fait rien (ni rm, ni systemctl).
            log = os.path.join(d, "log")
            for n in ("rm", "systemctl"):
                write(os.path.join(d, n), '#!/bin/sh\necho "%s $*" >> %s\n' % (n, log), 0o755)
            r = subprocess.run(["/bin/sh", h, "pre", "hibernate"], capture_output=True, text=True, env={"PATH": d})
            self.assertEqual(r.returncode, 0)
            self.assertFalse(os.path.exists(log))
            # post : le réglage temporaire est toujours retiré ; le service n'est
            # lancé que s'il y a une bascule en attente (absente ici).
            r = subprocess.run(["/bin/sh", h, "post", "hibernate"], capture_output=True, text=True, env={"PATH": d})
            self.assertEqual(r.returncode, 0)
            with open(log) as f:
                self.assertEqual(f.read(), "rm -f %s\n" % rs.DEFAULTS["RAGO_SWITCH_SLEEP_DROPIN"])
        finally:
            shutil.rmtree(d)

    def test_shell_scripts_parse(self):
        for p in (("host", "bin", "rago-switch-to-windows.sh"), ("host", "setup_fast_switch.sh"),
                  ("host", "systemd", "system-sleep", "rago-switch")):
            r = subprocess.run(["bash", "-n", os.path.join(REPO, *p)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_wrapper_needs_root(self):
        w = os.path.join(REPO, "host", "bin", "rago-switch-to-windows.sh")
        r = subprocess.run(["bash", w, "--help"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertIn("rago-switch go", r.stdout)
        if os.geteuid() != 0:
            env = {k: v for k, v in os.environ.items() if k != "RAGO_SWITCH_CONF"}
            r = subprocess.run(["bash", w, "check"], capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 2)
            self.assertIn("root", r.stderr)


def gnu_install():
    r = subprocess.run(["install", "--version"], capture_output=True, text=True)
    return r.returncode == 0 and "GNU" in r.stdout


@unittest.skipUnless(gnu_install(), "install de GNU coreutils absent (macOS) : installation sous fausse racine non testée ici")
class Setup(unittest.TestCase):
    def test_install_uninstall_fake_root(self):
        d = tempfile.mkdtemp()
        try:
            root = os.path.join(d, "root")
            write(os.path.join(root, "usr/lib/rago/rago_library.py"), "# M7\n")
            write(os.path.join(root, "boot/loader/loader.conf"), "default rago.conf\ntimeout 3\neditor no\n")
            s = os.path.join(REPO, "host", "setup_fast_switch.sh")
            r = subprocess.run(["bash", s, "install", "--root", root], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            for f in ("usr/lib/rago/rago-switch-to-windows.sh", "usr/lib/rago/rago_switch.py",
                      "usr/lib/systemd/system/rago-switch-return.service", "usr/lib/systemd/system-sleep/rago-switch",
                      "etc/rago/rago-switch.conf", "etc/systemd/system/multi-user.target.wants/rago-switch-return.service"):
                self.assertTrue(os.path.lexists(os.path.join(root, f)), f)
            self.assertEqual(os.readlink(os.path.join(root, "usr/bin/rago-switch")), "/usr/lib/rago/rago-switch-to-windows.sh")
            with open(os.path.join(root, "boot/loader/loader.conf")) as f:
                self.assertEqual(f.read(), "default rago.conf\ntimeout 0\neditor no\n")
            with open(os.path.join(root, "boot/loader/loader.conf.rago-m6.orig")) as f:
                self.assertIn("timeout 3", f.read())
            self.assertEqual(oct(os.stat(os.path.join(root, "var/lib/rago/switch")).st_mode & 0o777), "0o700")
            r = subprocess.run(["bash", s, "check", "--root", root], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = subprocess.run(["bash", s, "install", "--root", root], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
            self.assertIn("timeout 0 déjà en place", r.stdout)
            r = subprocess.run(["bash", s, "uninstall", "--root", root], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertFalse(os.path.exists(os.path.join(root, "usr/lib/rago/rago_switch.py")))
            self.assertTrue(os.path.exists(os.path.join(root, "etc/rago/rago-switch.conf")))
        finally:
            shutil.rmtree(d)

    def test_install_needs_m7(self):
        d = tempfile.mkdtemp()
        try:
            r = subprocess.run(["bash", os.path.join(REPO, "host", "setup_fast_switch.sh"), "install", "--root", d],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("M7", r.stderr)
        finally:
            shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
