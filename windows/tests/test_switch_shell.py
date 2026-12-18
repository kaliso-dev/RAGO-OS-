#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Rago OS (M6) : shell du Fast OS Switch dans le micro-Windows, sans Windows.

Validation STATIQUE seulement (le shell n'a jamais été exécuté : Windows,
conteneur Linux). Syntaxe, BOM, Set-StrictMode et règles de Windows PowerShell
5.1 : test_payload.py (pour tous les scripts). Ici :
  - contrat avec Linux (host/lib/rago_switch.py) : chemins de RAGO-COMM\\switch,
    types et champs des fichiers, expressions des identifiants ;
  - ordre de sûreté : état de sécurité de CE démarrage attendu avant toute
    bascule ; résultat écrit et bascule soldée avant chaque retour à Linux ;
    nombre de démarrages de Windows borné ;
  - Windows n'écrit jamais dans les variables de démarrage (pas de bcdedit) et
    ne touche à aucune protection : seulement le client officiel du jeu ;
  - image de continuité : jamais bloquante (Échap, clic, durée bornée) ;
  - branchement : compile_micro_engine.ps1 copie le shell, Winlogon le lance,
    le shell de maintenance de M5 reste le repli.
"""
import importlib.util
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
WIN = os.path.dirname(HERE)
REPO = os.path.dirname(WIN)
SHELL_DIR = os.path.join(WIN, "rago-shell")

spec = importlib.util.spec_from_file_location("rago_switch", os.path.join(REPO, "host", "lib", "rago_switch.py"))
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)


def read(p):
    with open(p, encoding="utf-8-sig") as f:
        return f.read()


def code_only(text):
    text = re.sub(r"<#.*?#>", "", text, flags=re.S)
    return "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))


SHELL = read(os.path.join(SHELL_DIR, "rago-shell.ps1"))
MOD = read(os.path.join(SHELL_DIR, "RagoSwitch.psm1"))
SPLASH = read(os.path.join(SHELL_DIR, "rago-splash.ps1"))
COMP = read(os.path.join(WIN, "compile_micro_engine.ps1"))
SHELL_C, MOD_C, SPLASH_C = code_only(SHELL), code_only(MOD), code_only(SPLASH)


def ps_string(text, var):
    m = re.search(r"\$script:%s = '([^']*)'" % var, text)
    assert m, var
    return m.group(1)


class Files(unittest.TestCase):
    def test_present_with_bom(self):
        for n in ("rago-shell.ps1", "RagoSwitch.psm1", "rago-splash.ps1", "README.md"):
            p = os.path.join(SHELL_DIR, n)
            self.assertTrue(os.path.exists(p), n)
            if n != "README.md":
                with open(p, "rb") as f:
                    self.assertTrue(f.read(3) == b"\xef\xbb\xbf", n)

    def test_exports_defined_and_used_exist(self):
        exported = re.findall(r"[A-Z][a-z]+-Rago[A-Za-z]+", MOD[MOD.index("Export-ModuleMember"):])
        defined = set(re.findall(r"^function ([A-Za-z-]+) \{", MOD, re.M))
        for f in exported:
            self.assertIn(f, defined, f)
        comm = read(os.path.join(WIN, "rago", "bin", "RagoComm.psm1"))
        comm_exp = set(re.findall(r"[A-Z][a-z]+-Rago[A-Za-z]+", comm[comm.index("Export-ModuleMember"):]))
        local = set(re.findall(r"^function ([A-Za-z-]+) \{", SHELL, re.M))
        for f in set(re.findall(r"\b((?:Get|Set|Test|Write|Read|Start|Stop|Invoke|Register|Complete)-Rago[A-Za-z]+)", SHELL_C + MOD_C)):
            self.assertTrue(f in exported or f in comm_exp or f in local or f in defined, "%s : défini nulle part" % f)


class Contract(unittest.TestCase):
    def test_paths(self):
        self.assertIn("'switch\\request.json'", MOD_C)
        self.assertIn("'switch\\result.json'", MOD_C)
        self.assertIn("'library\\results\\{0}.json'", MOD_C)
        # Linux écrit « switch/frame.png » ; le shell remplace / par \.
        self.assertIn(".Replace('/', '\\')", SHELL_C)

    def test_request_rules_match_linux(self):
        self.assertIn("'rago-switch-request'", MOD_C)
        self.assertEqual(ps_string(MOD, "NonceRx"), "^[0-9a-f]{32}$")
        self.assertEqual(len(rs.secrets.token_hex(16)), 32)
        self.assertEqual(ps_string(MOD, "ExeRx"), rs.EXE_RE.pattern)
        self.assertEqual(ps_string(MOD, "LaunchRx"), "^launch-(steam|epic|riot)-[a-z0-9-]{1,80}$")
        self.assertTrue(rs.rl.REQ_ID_RE.pattern.startswith("^(install|launch)-(steam|epic|riot)-[a-z0-9-]{1,80}"))
        self.assertIn("@('rapide', 'preserve')", MOD_C)
        self.assertEqual(set(rs.MODES) - {"auto"}, {"rapide", "preserve"})
        self.assertIn("@('steam', 'epic', 'riot')", MOD_C)
        self.assertEqual(tuple(rs.LAUNCHERS), ("steam", "epic", "riot"))

    def test_request_fields_used_exist_in_linux_request(self):
        req = rs.build_comm_request(dict(rs.DEFAULTS), "a" * 32, "rapide", "valorant", "VALORANT", "riot", "valorant",
                                    ["VALORANT-Win64-Shipping.exe"], "launch-riot-valorant", True)
        for f in re.findall(r"\$req\.([a-z_]+)", SHELL_C) + re.findall(r"\$Request\.([a-z_]+)", MOD_C):
            self.assertIn(f, req, f)
        for f in re.findall(r"\$req\.game\.([a-z_]+)", SHELL_C) + re.findall(r"\$Request\.game\.([a-z_]+)", MOD_C):
            self.assertIn(f, req["game"], f)
        for f in re.findall(r"\$req\.policy\.([a-z_]+)", SHELL_C):
            self.assertIn(f, req["policy"], f)

    def test_result_fields_read_by_linux(self):
        self.assertIn("kind = 'rago-switch-result'", SHELL_C)
        self.assertIn("nonce = [string]$req.nonce", SHELL_C)
        states = set(re.findall(r"\$result\.state = '([a-z_]+)'", SHELL_C))
        self.assertEqual(states, {"abandoned", "error", "launched_unwatched", "no_game", "running", "game_exited"})
        for f in ("t_shell", "t_game_seen", "t_game_exit", "t_return", "windows_boots", "errors"):
            self.assertIn(f + " = ", SHELL_C)

    def test_launch_states_are_m7_states(self):
        for s in re.findall(r"'(pending|waiting_user|running|done|failed|cancelled)'", SHELL_C):
            self.assertIn(s, rs.rl.RESULT_STATES)


class Safety(unittest.TestCase):
    def test_security_status_before_request(self):
        self.assertLess(SHELL_C.index("$statusPath"), SHELL_C.index("Get-RagoSwitchRequest"))
        self.assertIn("$status.reboot -eq 'started'", SHELL_C)
        self.assertLess(SHELL_C.index("$status.reboot -eq 'started'"), SHELL_C.index("Get-RagoSwitchRequest $comm"))

    def test_result_written_before_each_return(self):
        parts = SHELL_C.split("Invoke-RagoReturnToLinux")
        self.assertGreaterEqual(len(parts), 4)
        for before in parts[:-1]:
            tail = before[-900:]
            self.assertIn("Write-RagoSwitchResult", tail)
            self.assertIn("Complete-RagoSwitchState", tail)

    def test_boot_count_bounded(self):
        self.assertIn("Register-RagoSwitchBoot", SHELL_C)
        self.assertIn("$result.windows_boots -gt $max", SHELL_C)
        self.assertLess(SHELL_C.index("Register-RagoSwitchBoot"), SHELL_C.index("Start-RagoSplash"))

    def test_done_switch_not_replayed(self):
        self.assertIn("Test-RagoSwitchDone $req.nonce", SHELL_C)

    def test_return_is_a_plain_reboot(self):
        self.assertIn("shutdown.exe\" /r /t 0", MOD_C)
        for t in (SHELL_C, MOD_C, SPLASH_C):
            for bad in ("bcdedit", "bootsequence", "fwbootmgr", "efibootmgr", "Set-Firmware"):
                self.assertNotIn(bad, t.lower() if bad.islower() else t)

    def test_nothing_forbidden(self):
        for t in (SHELL_C, MOD_C, SPLASH_C):
            low = t.lower()
            for bad in ("set-mppreference", "disable-", "vgk", "vanguard", "easyanticheat", "battleye", "hypervisorlaunchtype",
                        "deviceguard", "format-volume", "remove-item -recurse", "stop-service", "sc.exe", "reg delete"):
                self.assertNotIn(bad, low, bad)

    def test_maintenance_fallback(self):
        self.assertIn("Join-Path $bin 'rago-shell.ps1'", SHELL_C)
        self.assertTrue(os.path.exists(os.path.join(WIN, "rago", "bin", "rago-shell.ps1")))
        self.assertIn("aucune demande de bascule", SHELL_C)


class Splash(unittest.TestCase):
    def test_never_blocks(self):
        self.assertIn("$form.TopMost = $true", SPLASH_C)
        self.assertIn("[System.Windows.Forms.Keys]::Escape", SPLASH_C)
        self.assertIn("$form.Add_Click({ $form.Close() })", SPLASH_C)
        self.assertIn("ValidateRange(5, 600)", SPLASH_C)
        self.assertIn("$timer.Interval = $MaxSeconds * 1000", SPLASH_C)

    def test_closed_when_client_needs_player(self):
        self.assertIn("if ($ls -eq 'waiting_user') { Stop-RagoSplash $splash }", SHELL_C)


class Wiring(unittest.TestCase):
    def test_image_builder(self):
        self.assertIn("[string]$ShellPath = (Join-Path $PSScriptRoot 'rago-shell')", COMP)
        self.assertIn("$shellDst = Join-Path $rago 'shell'", COMP)
        m = re.search(r"\[string\]\$ShellCommand = '([^']+)'", COMP)
        self.assertIn(r'-File "C:\Rago\shell\rago-shell.ps1"', m.group(1))
        for n in ("rago-shell.ps1", "RagoSwitch.psm1", "rago-splash.ps1"):
            self.assertIn("(Join-Path $ShellPath '%s')" % n, COMP)

    def test_shell_finds_bin_relative(self):
        self.assertIn("$bin = Join-Path (Split-Path -Parent $PSScriptRoot) 'bin'", SHELL_C)
        self.assertIn("Join-Path $bin 'RagoComm.psm1'", SHELL_C)

    def test_report_still_sees_the_shell(self):
        # rago-report.ps1 (M5) attend un powershell.exe dont la ligne de commande contient rago-shell.ps1.
        rep = read(os.path.join(WIN, "rago", "bin", "rago-report.ps1"))
        self.assertIn("*rago-shell.ps1*", rep)


if __name__ == "__main__":
    unittest.main()
