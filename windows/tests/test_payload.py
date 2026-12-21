#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Rago OS (M5) : scripts Windows du micro-Windows, sans Windows.

  - syntaxe PowerShell : analyseur de pwsh s'il est installé, sinon grammaire
    tree-sitter (paquet Python tree-sitter-language-pack), sinon test sauté ;
  - Windows PowerShell 5.1 : pas de syntaxe propre à PowerShell 7, marque BOM
    (sans elle, 5.1 lit le fichier en ANSI et casse les accents, voire les
    guillemets), identifiants bcdedit entre guillemets, ConvertTo-Json -Depth ;
  - tâche planifiée, SetupComplete.cmd : ASCII, compte SYSTEM, bons chemins ;
  - liens entre fichiers (scripts appelés, paramètres, clés de micro-engine.json) ;
  - contrat avec le hook Linux host/hooks/windows-security (fichiers et champs
    de RAGO-COMM) ;
  - aucun secret ni clé de produit.
Ce qui n'est PAS vérifié ici : l'exécution réelle (DISM, Setup, démarrage),
qui demande Windows et la machine.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
WIN = os.path.dirname(HERE)
REPO = os.path.dirname(WIN)
PAYLOAD = os.path.join(WIN, "rago")
BIN = os.path.join(PAYLOAD, "bin")
AGENT = os.path.join(WIN, "rago-agent")
PS_FILES = sorted(glob.glob(os.path.join(WIN, "**", "*.ps1"), recursive=True) +
                  glob.glob(os.path.join(WIN, "**", "*.psm1"), recursive=True))
HOOK = os.path.join(REPO, "host", "hooks", "windows-security")
TASK = os.path.join(PAYLOAD, "tasks", "rago-boot.xml")
SETUPCOMPLETE = os.path.join(PAYLOAD, "setup", "SetupComplete.cmd")
UNATTEND = os.path.join(WIN, "autounattend.xml")


def read(p):
    with open(p, encoding="utf-8-sig") as f:
        return f.read()


def code_only(text):
    """Le code sans commentaires ni chaînes (approximatif, suffisant pour des motifs)."""
    text = re.sub(r"<#.*?#>", "", text, flags=re.S)
    text = re.sub(r"@'.*?^'@", "''", text, flags=re.S | re.M)
    text = re.sub(r'@".*?^"@', '""', text, flags=re.S | re.M)
    out = []
    for line in text.splitlines():
        line = re.sub(r"'(?:[^']|'')*'", "''", line)
        line = re.sub(r'"(?:[^"`]|`.)*"', '""', line)
        line = re.sub(r"(^|\s)#.*$", r"\1", line)
        out.append(line)
    return "\n".join(out)


class Syntax(unittest.TestCase):
    def test_files_present(self):
        names = {os.path.relpath(p, WIN).replace(os.sep, "/") for p in PS_FILES}
        for n in ("compile_micro_engine.ps1", "rago/bin/RagoComm.psm1", "rago/bin/rago-security.ps1", "rago/bin/rago-boot.ps1",
                  "rago/bin/rago-report.ps1", "rago/bin/rago-shell.ps1", "rago/setup/firstboot.ps1"):
            self.assertIn(n, names)

    def test_parse(self):
        pwsh = shutil.which("pwsh")
        if pwsh:
            script = ("$bad = 0; foreach ($f in $args) { $t = $null; $e = $null; "
                      "[void][System.Management.Automation.Language.Parser]::ParseFile($f, [ref]$t, [ref]$e); "
                      "foreach ($x in $e) { $bad++; Write-Output ('{0}:{1}: {2}' -f $f, $x.Extent.StartLineNumber, $x.Message) } }; exit $bad")
            r = subprocess.run([pwsh, "-NoProfile", "-NonInteractive", "-Command", script] + PS_FILES,
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            return
        try:
            from tree_sitter_language_pack import get_parser
        except ImportError:
            self.skipTest("ni pwsh ni tree-sitter-language-pack : syntaxe PowerShell non vérifiée")
        parser = get_parser("powershell")
        for p in PS_FILES:
            with open(p, "rb") as f:
                b = f.read()
            if b.startswith(b"\xef\xbb\xbf"):
                b = b[3:]
            bad = []

            def walk(n):
                if n.type == "ERROR" or n.is_missing:
                    bad.append(n.start_point[0] + 1)
                for c in n.children:
                    walk(c)
            walk(parser.parse(b).root_node)
            self.assertEqual(bad, [], "%s : erreurs de syntaxe aux lignes %s" % (p, bad))


class WindowsPowerShell51(unittest.TestCase):
    def test_bom_when_not_ascii(self):
        for p in PS_FILES:
            with open(p, "rb") as f:
                b = f.read()
            if any(c > 127 for c in b):
                self.assertTrue(b.startswith(b"\xef\xbb\xbf"), "%s : non ASCII sans BOM (5.1 le lirait en ANSI)" % p)

    def test_no_ps7_syntax(self):
        bad = [(r"\?\?", "opérateur ??"), (r"\?\.", "opérateur ?."), (r"&&|\|\|", "chaîne && / ||"),
               (r"-Parallel\b", "ForEach-Object -Parallel"), (r"\$IsWindows\b", "$IsWindows"), (r"-AsHashtable\b", "-AsHashtable"),
               (r"utf8NoBOM", "encodage utf8NoBOM"), (r"-AsByteStream\b", "-AsByteStream"), (r"-EnumsAsStrings\b", "-EnumsAsStrings"),
               (r"-AdditionalChildPath\b", "Join-Path -AdditionalChildPath"), (r"ConvertFrom-Json\s+[^|\n]*-Depth", "ConvertFrom-Json -Depth"),
               (r"\bclean\s*\{", "bloc clean"), (r"Get-Error\b", "Get-Error"), (r"\$PSStyle\b", "$PSStyle")]
        for p in PS_FILES:
            c = code_only(read(p))
            for rx, what in bad:
                m = re.search(rx, c)
                self.assertIsNone(m, "%s : %s (PowerShell 7 seulement)" % (p, what))

    def test_strict_and_stop(self):
        for p in PS_FILES:
            t = read(p)
            self.assertIn("Set-StrictMode -Version 2.0", t, p)
            if p.endswith(".ps1") and not p.endswith("rago-shell.ps1"):
                self.assertIn("$ErrorActionPreference = 'Stop'", t, p)

    def test_bcdedit_ids_quoted(self):
        for p in PS_FILES:
            for i, line in enumerate(read(p).splitlines(), 1):
                if line.lstrip().startswith("#"):
                    continue
                for m in re.finditer(r"\{(current|fwbootmgr|bootmgr|default)\}", line):
                    before = line[:m.start()]
                    self.assertTrue(before.endswith("'"), "%s:%d : {%s} sans guillemets (bloc de script pour PowerShell)" % (p, i, m.group(1)))

    def test_convertto_json_depth(self):
        for p in PS_FILES:
            for i, line in enumerate(code_only(read(p)).splitlines(), 1):
                if "ConvertTo-Json" in line:
                    self.assertIn("-Depth", line, "%s:%d : ConvertTo-Json sans -Depth (5.1 coupe au 2e niveau)" % (p, i))

    def test_json_written_without_bom(self):
        # JSON lu par Linux : UTF8Encoding($false) partout où on écrit du JSON.
        for p in PS_FILES:
            t = read(p)
            for m in re.finditer(r"WriteAllText\([^\n]*", t):
                around = t[max(0, m.start() - 300):m.end() + 200]
                self.assertIn("UTF8Encoding($false)", around, p)


class TaskAndCmd(unittest.TestCase):
    def test_task_xml(self):
        with open(TASK, "rb") as f:
            raw = f.read()
        self.assertTrue(all(c < 128 for c in raw), "tâche : ASCII seulement")
        self.assertFalse(raw.lstrip().startswith(b"<?xml"), "pas de déclaration XML : passée en chaîne à l'API")
        root = ET.fromstring(raw)
        ns = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
        self.assertEqual(root.tag, "{%s}Task" % ns["t"])
        self.assertEqual(root.find("t:RegistrationInfo/t:URI", ns).text, "\\Rago\\Boot")
        self.assertIsNotNone(root.find("t:Triggers/t:BootTrigger", ns))
        pr = root.find("t:Principals/t:Principal", ns)
        self.assertEqual(pr.find("t:UserId", ns).text, "S-1-5-18")
        self.assertEqual(root.find("t:Actions", ns).get("Context"), pr.get("id"))
        st = root.find("t:Settings", ns)
        self.assertEqual(st.find("t:DisallowStartIfOnBatteries", ns).text, "false")
        self.assertEqual(st.find("t:StopIfGoingOnBatteries", ns).text, "false")
        m = re.fullmatch(r"PT(\d+)M", st.find("t:ExecutionTimeLimit", ns).text)
        self.assertTrue(m and int(m.group(1)) >= 10, "limite >= 5 min d'attente du shell + 1 min de repos + marge")
        ex = root.find("t:Actions/t:Exec", ns)
        self.assertEqual(ex.find("t:Command", ns).text, r"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe")
        args = ex.find("t:Arguments", ns).text
        self.assertIn(r'-File "C:\Rago\bin\rago-boot.ps1"', args)
        self.assertIn("-NonInteractive", args)

    def test_setupcomplete_cmd(self):
        with open(SETUPCOMPLETE, "rb") as f:
            raw = f.read()
        self.assertTrue(all(c < 128 for c in raw), "SetupComplete.cmd : ASCII (page de code OEM de cmd.exe)")
        self.assertIn(b"\r\n", raw)
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""), "fins de ligne CRLF partout")
        t = raw.decode()
        self.assertIn(r'\Rago\setup\firstboot.ps1" -Phase setupcomplete', t)
        self.assertTrue(t.rstrip().endswith("exit /b 0"))

    def test_gitattributes_keeps_crlf(self):
        with open(os.path.join(REPO, ".gitattributes")) as f:
            self.assertRegex(f.read(), r"(?m)^\S*\*\.cmd\s+.*eol=crlf")


class CrossReferences(unittest.TestCase):
    def test_called_scripts_exist(self):
        for p in PS_FILES:
            for m in re.finditer(r"'(rago-[a-z]+\.ps1|RagoComm\.psm1|setup\\firstboot\.ps1|tasks\\rago-boot\.xml)'", read(p)):
                n = m.group(1).replace("\\", os.sep)
                ok = any(os.path.exists(os.path.join(d, n)) for d in (BIN, PAYLOAD, AGENT, os.path.join(WIN, "rago-shell")))
                self.assertTrue(ok, "%s appelle %s, absent" % (p, n))

    def test_parameters_exist(self):
        boot = read(os.path.join(BIN, "rago-boot.ps1"))
        sec = read(os.path.join(BIN, "rago-security.ps1"))
        rep = read(os.path.join(BIN, "rago-report.ps1"))
        fb = read(os.path.join(PAYLOAD, "setup", "firstboot.ps1"))
        self.assertIn("[switch]$SettingsOnly", boot)
        for prm in ("[switch]$Apply", "[switch]$Status", "[switch]$NoReboot", "[string]$Set"):
            self.assertIn(prm, sec)
        self.assertIn("[switch]$WaitForShell", rep)
        self.assertIn("[int]$SettleSeconds", rep)
        self.assertIn("ValidateSet('specialize', 'setupcomplete')", fb)
        self.assertIn("rago-boot.ps1') -SettingsOnly", fb)
        self.assertIn("rago-security.ps1') -Apply -NoReboot", fb)
        self.assertIn("firstboot.ps1') -Phase setupcomplete", boot)
        self.assertIn("rago-report.ps1') -SettleSeconds 60 -WaitForShell", boot)
        with open(UNATTEND, encoding="utf-8") as f:
            self.assertIn(r"firstboot.ps1 -Phase specialize", f.read())

    def test_micro_engine_json_keys(self):
        comp = read(os.path.join(WIN, "compile_micro_engine.ps1"))
        block = comp[comp.index("$info = [ordered]@{"):comp.index("[System.IO.File]::WriteAllText((Join-Path $rago 'micro-engine.json')")]
        written = set(re.findall(r"\b(\w+) = ", block))
        for p in (os.path.join(PAYLOAD, "setup", "firstboot.ps1"), os.path.join(BIN, "rago-boot.ps1"), os.path.join(BIN, "rago-shell.ps1")):
            for k in re.findall(r"\$info\.(\w+)", read(p)):
                if k == "PSObject":
                    continue
                self.assertIn(k, written, "%s lit micro-engine.json : %s, que compile_micro_engine.ps1 n'écrit pas" % (p, k))
        self.assertIn("edition = $chosen.EditionId", block)

    def test_shell_command_points_to_payload(self):
        comp = read(os.path.join(WIN, "compile_micro_engine.ps1"))
        m = re.search(r"\[string\]\$ShellCommand = '([^']+)'", comp)
        # Shell du Fast OS Switch (M6) ; celui de M5 reste comme shell de maintenance.
        self.assertIn(r'-File "C:\Rago\shell\rago-shell.ps1"', m.group(1))
        self.assertTrue(os.path.exists(os.path.join(WIN, "rago-shell", "rago-shell.ps1")))
        self.assertTrue(os.path.exists(os.path.join(BIN, "rago-shell.ps1")))

    def test_payload_has_no_tests_or_cache(self):
        for root, dirs, files in os.walk(PAYLOAD):
            self.assertNotIn("__pycache__", dirs)
            for f in files:
                self.assertRegex(f, r"\.(ps1|psm1|cmd|xml)$", os.path.join(root, f))


class HookContract(unittest.TestCase):
    """Fichiers et champs de RAGO-COMM : mêmes noms des deux côtés."""

    def test_profile_request(self):
        with open(HOOK, encoding="utf-8") as f:
            hook = f.read()
        sec = read(os.path.join(BIN, "rago-security.ps1"))
        self.assertIn('"kind": "rago-windows-security"', hook)
        self.assertIn("$req.kind -eq 'rago-windows-security'", sec)
        self.assertIn('"schema": 1', hook)
        self.assertIn("$req.schema -eq 1", sec)
        for field in ("security", "profile_id"):
            self.assertIn('"%s"' % field, hook)
            self.assertIn("'%s'" % field, sec)
        self.assertIn('comm.path("security", "profile.json")', hook)
        self.assertIn(r"'security\profile.json'", sec)
        self.assertIn('comm.path("security", "status.json")', hook)
        self.assertIn(r"'security\status.json'", sec)
        self.assertIn('comm.path("reports")', hook)
        self.assertIn(r"'reports\m5-engine.json'", read(os.path.join(BIN, "rago-report.ps1")))
        rc = read(os.path.join(BIN, "RagoComm.psm1"))
        self.assertIn("$script:CommLabel   = 'RAGO-COMM'", rc)
        with open(os.path.join(REPO, "host", "rago-comm.conf"), encoding="utf-8") as f:
            self.assertIn("/dev/disk/by-label/RAGO-COMM", f.read())

    def test_values(self):
        rc = read(os.path.join(BIN, "RagoComm.psm1"))
        self.assertIn("$Value -eq 'compat_max' -or $Value -eq 'perf'", rc)
        with open(HOOK, encoding="utf-8") as f:
            hook = f.read()
        self.assertRegex(hook, r"compat_max.*perf|perf.*compat_max")


class Decisions1411(unittest.TestCase):
    """Décisions de Sofiene du 14/11 : hibernation coupée par défaut, pas de Windows Update en ligne."""

    def test_hibernation_off_by_default(self):
        comp = read(os.path.join(WIN, "compile_micro_engine.ps1"))
        self.assertIn("[ValidateSet('off', 'full')][string]$Hibernation = 'off'", comp)
        self.assertIn("hibernation = $Hibernation", comp)
        fb_raw = read(os.path.join(PAYLOAD, "setup", "firstboot.ps1"))
        block = fb_raw[fb_raw.index("Step 'hibernation' {"):]
        block = block[:block.index("\n}\n") + 3]
        # Défaut « off » si micro-engine.json ne dit rien ; « full » seulement sur demande explicite.
        self.assertIn("$hib = 'off'", block)
        self.assertIn("$info.hibernation -eq 'full'", block)
        self.assertIn("@('/hibernate', 'off')", block)
        self.assertLess(block.index("$hib = 'off'"), block.index("$info.hibernation -eq 'full'"))
        self.assertIn("HiberbootEnabled", block)

    def test_windows_update_guard(self):
        boot = read(os.path.join(BIN, "rago-boot.ps1"))
        self.assertIn("function Set-RagoNoOnlineUpdate", boot)
        # Appelé aussi en -SettingsOnly (avant le return).
        self.assertLess(boot.index("try { Set-RagoNoOnlineUpdate }"), boot.index("if ($SettingsOnly) { return }"))
        guard = boot[boot.index("function Set-RagoNoOnlineUpdate"):boot.index("try { Set-RagoAutoLogon }")]
        # Le gestionnaire de services (effet immédiat), pas une écriture du registre
        # (qui ne compterait qu'au démarrage suivant).
        self.assertIn("Set-Service -Name wuauserv -StartupType Disabled", guard)
        self.assertNotIn("\\Services\\", guard)
        # Arrêt borné (Stop-Service attendrait sans limite).
        self.assertNotIn("Stop-Service", guard)
        self.assertIn("WaitForStatus('Stopped', [TimeSpan]::FromSeconds(30))", guard)
        self.assertIn(r"'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU'", guard)
        # Le fichier est écrit même si une étape échoue.
        fin = guard[guard.index("} finally {"):]
        self.assertIn("'windows-update-guard.json'", fin)
        # Seul wuauserv est touché, et il est bien dans services.disable du plan.
        for svc in ("usosvc", "waasmedicsvc", "wersvc", "windefend", "mpssvc"):
            self.assertNotIn(svc, guard.lower(), "le garde ne touche qu'à wuauserv : %s reste" % svc)
        touched = set(re.findall(r"-Name (\w+)", guard)) - {"NoAutoUpdate"}
        self.assertEqual(touched, {"wuauserv"})
        import json
        with open(os.path.join(WIN, "micro_engine_plan.json"), encoding="utf-8") as f:
            plan = json.load(f)
        self.assertIn("wuauserv", [s["name"] for s in plan["services"]["disable"]])
        rep = read(os.path.join(BIN, "rago-report.ps1"))
        self.assertIn("'windows-update-guard.json'", rep)
        self.assertIn("windows_update = $wu", rep)
        self.assertIn("Win32_Service", rep[rep.index("$wu = [ordered]@{"):rep.index("windows_update = $wu")])

    def test_dotnet_update_after_netfx3(self):
        comp = read(os.path.join(WIN, "compile_micro_engine.ps1"))
        netfx = comp.index("-FeatureName NetFx3")
        dotnet = comp.index("foreach ($f in $dotnetUpdates)")
        first = comp.index("Add-WindowsPackage -Path $Mount -PackagePath $target.FullName")
        self.assertLess(first, comp.index("'/StartComponentCleanup'"))
        self.assertLess(netfx, dotnet)
        self.assertIn("$_.Name -like '*ndp*'", comp)
        self.assertIn("$_.Name -notlike '*ndp*'", comp)
        # Jamais le dossier entier à DISM (checkpoint ajoutées une à une, sous-dossiers fouillés).
        self.assertNotIn("-PackagePath $UpdatePath", comp)
        self.assertIn("Get-ChildItem -LiteralPath $UpdatePath -File -Recurse", comp)

    def test_update_path_warned_when_missing(self):
        comp = read(os.path.join(WIN, "compile_micro_engine.ps1"))
        self.assertIn(".PARAMETER UpdatePath", comp)
        self.assertIn("if (-not $UpdatePath -and -not $PlanOnly) {", comp)


class NeverTouchCheck(unittest.TestCase):
    """Contrôle des services protégés (construction du 21/12 : hvcrash a Start = 4 d'origine dans l'image Microsoft 26300)."""

    def setUp(self):
        comp = read(os.path.join(WIN, "compile_micro_engine.ps1"))
        self.step5 = comp[comp.index("Say 'étape 5"):comp.index("Dismount-RagoHives", comp.index("Say 'étape 5"))]

    def test_start_read_before_any_write(self):
        s = self.step5
        # Relevé du Start d'origine avant la coupure des services et les écritures du registre.
        self.assertIn("$protectedBefore[$n] = Get-RagoOfflineValue", s)
        self.assertLess(s.index("$protectedBefore[$n] = Get-RagoOfflineValue"), s.index("Set-RagoOfflineValue $k 'Start' 'DWord' 4"))
        self.assertLess(s.index("$protectedBefore[$n] = Get-RagoOfflineValue"), s.index("foreach ($e in @($plan.registry.set))"))

    def test_refuses_only_a_change_made_by_the_build(self):
        s = self.step5
        self.assertIn('if ("$v" -ne "$was")', s)
        self.assertNotIn("désactivé dans l''image source", s)

    def test_disabled_at_source_reported(self):
        s = self.step5
        self.assertIn("protected_disabled_at_source", s)
        self.assertIn("$st.protected_disabled_at_source += $n", s)

    def test_plan_with_protected_service_still_refused(self):
        comp = read(os.path.join(WIN, "compile_micro_engine.ps1"))
        # Au chargement du plan, et encore juste avant de couper un service.
        self.assertGreaterEqual(comp.count("if (Test-Like $s.name $protected) { throw ('plan refusé : le service {0} est protégé (never_touch)'"), 2)


class NoSecrets(unittest.TestCase):
    def test_no_product_key_or_password(self):
        key = re.compile(r"\b[A-Z0-9]{5}(?:-[A-Z0-9]{5}){4}\b")
        for p in glob.glob(os.path.join(WIN, "**", "*"), recursive=True):
            if os.path.isdir(p) or p.endswith(".pyc"):
                continue
            with open(p, encoding="utf-8-sig", errors="replace") as f:
                t = f.read()
            self.assertIsNone(key.search(t), "%s : ressemble à une clé de produit" % p)
            self.assertNotRegex(t, r"(?i)DefaultPassword\s*=\s*'[^']+'", p)


class PayloadAcl(unittest.TestCase):
    """1er démarrage réel du 21/12 : /grant:r …(OI)(CI)… avec /T laissait aux fichiers de C:\\Rago une liste d'accès vide."""

    def setUp(self):
        self.raw = read(os.path.join(WIN, "compile_micro_engine.ps1"))
        self.comp = self.raw

    def test_no_recursive_grant_with_inheritance_flags(self):
        for line in self.comp.splitlines():
            if "icacls" in line and "(OI)(CI)" in line:
                self.assertNotIn("'/T'", line, line)

    def test_children_reset_and_checked(self):
        self.assertIn("'/reset', '/T'", self.comp)
        self.assertIn("droits de C:\\Rago incorrects", self.comp)
        self.assertIn("S-1-5-18", self.comp)

    def test_firstboot_no_recursive_grant(self):
        fb = read(os.path.join(WIN, "rago", "setup", "firstboot.ps1"))
        for line in fb.splitlines():
            if "(OI)(CI)" in line and "Invoke-Native" in line:
                self.assertNotIn("'/T'", line, line)
        self.assertIn("'/reset', '/T'", fb)

    def test_macos_metadata_removed(self):
        self.assertIn("'._*'", self.comp)


class FirstBootReal2112(unittest.TestCase):
    """Défauts vus au 1er démarrage réel (VM, 21/12)."""

    def test_boot_waits_for_oobe(self):
        b = read(os.path.join(WIN, "rago", "bin", "rago-boot.ps1"))
        self.assertIn("Test-RagoWindowsSetupInProgress", b)
        self.assertIn("installation de Windows en cours (OOBE)", b)
        comm = read(os.path.join(WIN, "rago", "bin", "RagoComm.psm1"))
        self.assertIn("Test-RagoWindowsSetupInProgress", comm)
        # SetupComplete.cmd tourne avec OOBEInProgress = 0 : SetupType et CmdLine comptent aussi.
        self.assertIn("'SetupType'", comm)
        self.assertIn("CmdLine", comm)
        self.assertIn("<LogonTrigger>", read(os.path.join(WIN, "rago", "tasks", "rago-boot.xml")))
        # Shell posé seulement après une session du joueur sur explorer.exe (7e démarrage réel).
        self.assertIn("function Test-RagoDesktopSeen", b)
        self.assertIn("desktop-seen.json", b)
        self.assertIn("if (-not (Test-RagoDesktopSeen)) { return }", b)

    def test_security_status_variable_not_the_switch(self):
        s = read(os.path.join(WIN, "rago", "bin", "rago-security.ps1"))
        self.assertIn("[switch]$Status", s)
        self.assertNotRegex(s, r"(?im)^\$status\s*=")
        self.assertIn("Test-RagoWindowsSetupInProgress", s)

    def test_reserved_storage_off(self):
        e = [x for x in plan_json()["registry"]["set"] if x["name"] == "ShippedWithReserves"]
        self.assertEqual(len(e), 1)
        self.assertEqual(e[0]["value"], 0)
        self.assertEqual(e[0]["hive"], "SOFTWARE")
        self.assertIn("Set-ReservedStorageState", read(os.path.join(WIN, "rago", "setup", "firstboot.ps1")))


def plan_json():
    return json.loads(read(os.path.join(WIN, "micro_engine_plan.json")))


if __name__ == "__main__":
    unittest.main()
