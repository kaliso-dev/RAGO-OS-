# SPDX-License-Identifier: GPL-2.0
<#
.SYNOPSIS
    Tâche de démarrage du micro-Windows Rago (module M5), compte SYSTEM.

.DESCRIPTION
    Lancée à chaque démarrage par la tâche planifiée \Rago\Boot
    (C:\Rago\tasks\rago-boot.xml, posée par C:\Rago\setup\firstboot.ps1),
    en parallèle de l'ouverture de session automatique :

      1. garde l'ouverture de session automatique du joueur (AutoAdminLogon,
         sans compteur) : aucun écran de connexion, jamais ;
      2. garde le shell Rago à la place d'explorer.exe (Winlogon\Shell) ;
      2 bis. pas de mise à jour en ligne (décision du 14/11) : wuauserv coupé et
         stratégie NoAutoUpdate ; le réparateur de Windows Update, gardé, peut
         rallumer wuauserv : il est recoupé par le gestionnaire de services
         (effet immédiat) et c'est noté
         (C:\ProgramData\Rago\windows-update-guard.json, rapport M5) ;
         étapes 1, 2 et 2 bis aussi en -SettingsOnly (installation) ;
      2 ter. bibliothèque partagée (M7) : pose le script d'arrêt de l'agent
         (C:\Rago\agent\rago-agent.ps1 -RegisterShutdown), aussi en
         -SettingsOnly pour qu'il soit actif dès la première session ;
      3. applique le profil de sécurité demandé par Linux
         (rago-security.ps1 -Apply ; peut redémarrer une fois sur Windows) ;
      3 bis. si Windows ne redémarre pas : bibliothèque partagée (M7,
         rago-agent.ps1 -Boot) : « running » dans RAGO-COMM, RAGO-LIB en ligne
         sur L:, finalisation des jeux ;
      4. si Windows ne redémarre pas : rapport de mesure M5 (rago-report.ps1),
         une minute après l'ouverture de la session du joueur ;
      5. définitions de Defender : Windows Update est coupé dans le
         micro-Windows, elles sont donc prises directement chez Microsoft
         (MpCmdRun -SignatureUpdate -MMPC, 5 min au plus).
    Au premier démarrage, si la fin d'installation n'a pas tourné
    (SetupComplete.cmd), elle est lancée avant l'étape 3.

    Le shell (rago-shell.ps1 de M5, puis celui de M6) attend
    C:\ProgramData\Rago\security-status.json de ce démarrage avant de lancer quoi que ce soit.
#>
[CmdletBinding()]
param(
    # Étapes 1, 2 et 2 bis seulement (firstboot.ps1, pendant l'installation).
    [switch]$SettingsOnly
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'RagoComm.psm1') -Force
Set-RagoLogName 'boot'

# Shell Rago et ouverture de session : posés seulement après une 1re session du joueur
# ouverte sur explorer.exe (preuve que l'installation de Windows, OOBE comprise, est finie).
# 6e et 7e démarrages réels (21/12) : posés plus tôt (SetupComplete.cmd, où aucun indicateur
# de HKLM\SYSTEM\Setup n'est fiable), le moniteur de l'OOBE redémarrait Windows au bout de
# 2 min et l'installation restait bloquée.
$script:DesktopMark = Join-Path (Get-RagoDataDir) 'desktop-seen.json'
function Test-RagoDesktopSeen {
    if (Test-Path -LiteralPath $script:DesktopMark) { return $true }
    $player = 'RagoPlayer'
    try { $i = Read-RagoJson (Join-Path (Get-RagoRootDir) 'micro-engine.json'); if ($null -ne $i -and $i.player) { $player = [string]$i.player } } catch { }
    foreach ($p in @(Get-CimInstance -ClassName Win32_Process -Filter "Name = 'explorer.exe'" -ErrorAction SilentlyContinue)) {
        $o = $null
        try { $o = Invoke-CimMethod -InputObject $p -MethodName GetOwner -ErrorAction Stop } catch { $o = $null }
        if ($null -ne $o -and [string]$o.User -eq $player) {
            Write-RagoJson -Path $script:DesktopMark -InputObject ([ordered]@{ seen_at = (Get-RagoUtcNow); boot_id = (Get-RagoBootId); user = $player })
            Write-RagoLog ('1re session de {0} ouverte sur explorer.exe : installation de Windows finie' -f $player)
            return $true
        }
    }
    return $false
}

function Set-RagoAutoLogon {
    if (-not (Test-RagoDesktopSeen)) { return }
    $info = $null
    try { $info = Read-RagoJson (Join-Path (Get-RagoRootDir) 'micro-engine.json') } catch { $info = $null }
    $user = 'RagoPlayer'
    if ($null -ne $info -and $info.PSObject.Properties.Name -contains 'player') { $user = [string]$info.player }
    $wl = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon'
    $want = [ordered]@{ AutoAdminLogon = '1'; DefaultUserName = $user; DefaultDomainName = $env:COMPUTERNAME; DefaultPassword = '' }
    foreach ($k in $want.Keys) {
        $cur = Get-ItemProperty -LiteralPath $wl -Name $k -ErrorAction SilentlyContinue
        if ($null -eq $cur -or [string]$cur.$k -ne $want[$k]) {
            New-ItemProperty -LiteralPath $wl -Name $k -PropertyType String -Value $want[$k] -Force | Out-Null
            Write-RagoLog ('Winlogon\{0} reposé' -f $k)
        }
    }
    # AutoLogonCount : à 0 Windows coupe l'ouverture automatique. Sans lui, elle est permanente.
    if ($null -ne (Get-ItemProperty -LiteralPath $wl -Name AutoLogonCount -ErrorAction SilentlyContinue)) {
        Remove-ItemProperty -LiteralPath $wl -Name AutoLogonCount -Force
        Write-RagoLog 'Winlogon\AutoLogonCount retiré (ouverture automatique permanente)'
    }
}

function Set-RagoShell {
    if (-not (Test-RagoDesktopSeen)) { Write-RagoLog 'installation de Windows pas finie (pas encore de bureau du joueur) : shell Rago posé plus tard'; return $false }
    $info = $null
    try { $info = Read-RagoJson (Join-Path (Get-RagoRootDir) 'micro-engine.json') } catch { $info = $null }
    if ($null -eq $info -or -not ($info.PSObject.Properties.Name -contains 'shell') -or -not $info.shell) { return $false }
    $wl = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon'
    $cur = Get-ItemProperty -LiteralPath $wl -Name Shell -ErrorAction SilentlyContinue
    if ($null -eq $cur -or [string]$cur.Shell -ne [string]$info.shell) {
        New-ItemProperty -LiteralPath $wl -Name Shell -PropertyType String -Value ([string]$info.shell) -Force | Out-Null
        Write-RagoLog 'Winlogon\Shell reposé (shell Rago, pas explorer.exe)'
        return $true
    }
    return $false
}

# Pas de mise à jour en ligne au runtime (décision du 14/11) : wuauserv coupé +
# stratégie NoAutoUpdate ; l'orchestrateur et le réparateur de Windows Update
# sont gardés (guide Microsoft des services d'IoT Enterprise) et jamais touchés
# ici. Si le réparateur a rallumé wuauserv, on le recoupe PAR LE GESTIONNAIRE DE
# SERVICES (Set-Service : effet immédiat ; une écriture directe dans le registre
# ne compterait qu'au démarrage suivant), on l'arrête sans attendre plus de 30 s,
# et on le note. Les correctifs passent par -UpdatePath (construction).
function Set-RagoNoOnlineUpdate {
    $guard = [ordered]@{
        boot_id = (Get-RagoBootId); checked_at = (Get-RagoUtcNow)
        wuauserv_start_mode_found = $null; wuauserv_recut = $false; wuauserv_start_mode_after = $null
        wuauserv_stopped = $null; no_auto_update_reset = $false; errors = @()
    }
    try {
        $svc = Get-CimInstance -ClassName Win32_Service -Filter "Name = 'wuauserv'" -ErrorAction SilentlyContinue
        if ($null -ne $svc) {
            $guard.wuauserv_start_mode_found = [string]$svc.StartMode
            if ([string]$svc.StartMode -ne 'Disabled') {
                try {
                    Set-Service -Name wuauserv -StartupType Disabled
                    $guard.wuauserv_recut = $true
                    Write-RagoLog ('wuauserv retrouvé en {0} (réparateur de Windows Update ?) : recoupé' -f $svc.StartMode) 'WARN'
                } catch { $guard.errors += ('Set-Service wuauserv : ' + $_.Exception.Message) }
            }
            $s = Get-Service -Name wuauserv -ErrorAction SilentlyContinue
            if ($null -ne $s -and $s.Status -ne 'Stopped') {
                try {
                    if ($s.Status -ne 'StopPending') { $s.Stop() }
                    $s.WaitForStatus('Stopped', [TimeSpan]::FromSeconds(30))
                    $guard.wuauserv_stopped = $true
                } catch {
                    $guard.wuauserv_stopped = $false
                    $guard.errors += ('arrêt de wuauserv : ' + $_.Exception.Message)
                }
            }
            $after = Get-CimInstance -ClassName Win32_Service -Filter "Name = 'wuauserv'" -ErrorAction SilentlyContinue
            if ($null -ne $after) { $guard.wuauserv_start_mode_after = [string]$after.StartMode }
        }
        $au = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU'
        if (-not (Test-Path -LiteralPath $au)) { New-Item -Path $au -Force | Out-Null }
        $v = Get-ItemProperty -LiteralPath $au -Name NoAutoUpdate -ErrorAction SilentlyContinue
        if ($null -eq $v -or [int]$v.NoAutoUpdate -ne 1) {
            New-ItemProperty -LiteralPath $au -Name NoAutoUpdate -PropertyType DWord -Value 1 -Force | Out-Null
            $guard.no_auto_update_reset = $true
            Write-RagoLog 'stratégie NoAutoUpdate reposée' 'WARN'
        }
    } catch {
        $guard.errors += $_.Exception.Message
    } finally {
        foreach ($e in $guard.errors) { Write-RagoLog ('Windows Update : ' + $e) 'ERROR' }
        Write-RagoJson -Path (Join-Path (Get-RagoDataDir) 'windows-update-guard.json') -InputObject $guard
    }
}

$inSetup = -not (Test-RagoDesktopSeen)
# Tâche lancée au démarrage ET à l'ouverture de session : une seule fois par démarrage,
# sauf la 1re ouverture de session après l'OOBE (shell à poser).
$runMark = Join-Path (Get-RagoDataDir) 'boot-run.json'
$prev = $null
try { $prev = Read-RagoJson $runMark } catch { $prev = $null }
$doneThisBoot = ($null -ne $prev) -and ($prev.PSObject.Properties.Name -contains 'boot_id') -and ($prev.boot_id -eq (Get-RagoBootId))

try { Set-RagoAutoLogon } catch { Write-RagoLog ('ouverture automatique : ' + $_.Exception.Message) 'ERROR' }
$shellChanged = $false
try { $shellChanged = [bool](Set-RagoShell) } catch { Write-RagoLog ('shell : ' + $_.Exception.Message) 'ERROR' }
try { Set-RagoNoOnlineUpdate } catch { Write-RagoLog ('Windows Update : ' + $_.Exception.Message) 'ERROR' }
if (-not $SettingsOnly) {
    if ($inSetup) {
        Write-RagoLog 'installation de Windows en cours (OOBE) : session, shell, sécurité et rapport reportés après la 1re ouverture de session'
        exit 0
    }
    # 1re ouverture de session après l'OOBE : faite avec explorer.exe (shell pas encore posé).
    # Shell Rago maintenant posé : redémarrage pour ouvrir la session dessus, sans bureau.
    if ($shellChanged -and @(Get-Process -Name explorer -ErrorAction SilentlyContinue).Count -gt 0) {
        # Laisser Windows finir l'installation (indicateurs de HKLM\SYSTEM\Setup remis à zéro),
        # 5 min au plus, pour ne pas couper la fin de l'OOBE.
        $t0 = Get-Date
        while ((Test-RagoWindowsSetupInProgress) -and ((Get-Date) - $t0).TotalSeconds -lt 300) { Start-Sleep -Seconds 10 }
        Start-Sleep -Seconds 20
        Write-RagoLog ('1re ouverture de session faite avec explorer.exe : redémarrage sur le shell Rago (installation finie : {0})' -f (-not (Test-RagoWindowsSetupInProgress)))
        & "$env:SystemRoot\System32\shutdown.exe" /r /t 0 /d p:4:1
        exit 0
    }
    if ($doneThisBoot) { exit 0 }
    Write-RagoJson -Path $runMark -InputObject ([ordered]@{ boot_id = (Get-RagoBootId); at = (Get-RagoUtcNow) })
}

# Bibliothèque partagée (M7) : C:\Rago\agent\ (absent d'une image construite sans lui).
$agent = Join-Path (Get-RagoRootDir) 'agent\rago-agent.ps1'
$hasAgent = Test-Path -LiteralPath $agent
if ($hasAgent) {
    try { & $agent -RegisterShutdown | Out-Null } catch { Write-RagoLog ('script d''arrêt de la bibliothèque : ' + $_.Exception.Message) 'ERROR' }
    Set-RagoLogName 'boot'
}
if ($SettingsOnly) { return }

# Fin d'installation pas faite (SetupComplete.cmd non lancé par Windows, ou compte
# du joueur pas encore créé à ce moment-là) : on la fait maintenant, sans redémarrer.
$fb = $null
try { $fb = Read-RagoJson (Join-Path (Get-RagoDataDir) 'firstboot-setupcomplete.json') } catch { $fb = $null }
$fbSteps = $null
if ($null -ne $fb -and $fb.PSObject.Properties.Name -contains 'steps') { $fbSteps = $fb.steps }
if ($null -eq $fbSteps -or -not ($fbSteps.PSObject.Properties.Name -contains 'session') -or $fbSteps.session -eq 'erreur') {
    Write-RagoLog 'fin d''installation (firstboot.ps1 -Phase setupcomplete) lancée par la tâche de démarrage'
    try { & (Join-Path (Get-RagoRootDir) 'setup\firstboot.ps1') -Phase setupcomplete | Out-Null }
    catch { Write-RagoLog ('firstboot.ps1 : ' + $_.Exception.Message) 'ERROR' }
}

$sec = Join-Path $PSScriptRoot 'rago-security.ps1'
try { & $sec -Apply } catch { Write-RagoLog ('rago-security.ps1 : ' + $_.Exception.Message) 'ERROR' }

# Rapport M5 seulement si ce démarrage n'est pas déjà en train de redémarrer.
$st = $null
try { $st = Read-RagoJson (Join-Path (Get-RagoDataDir) 'security-status.json') } catch { $st = $null }
if ($null -ne $st -and $st.boot_id -eq (Get-RagoBootId) -and $st.reboot -eq 'started') { exit 0 }
if ($hasAgent) {
    try { & $agent -Boot | Out-Null } catch { Write-RagoLog ('rago-agent.ps1 -Boot : ' + $_.Exception.Message) 'ERROR' }
    Set-RagoLogName 'boot'
}
try { & (Join-Path $PSScriptRoot 'rago-report.ps1') -SettleSeconds 60 -WaitForShell | Out-Null }
catch { Write-RagoLog ('rago-report.ps1 : ' + $_.Exception.Message) 'ERROR' }

# Définitions de Defender, après la mesure (pour ne pas la fausser). Windows
# Update est coupé : source MMPC (centre Microsoft de protection contre les
# programmes malveillants), documentée pour MpCmdRun. À vérifier sur la machine.
$mp = Join-Path $env:ProgramFiles 'Windows Defender\MpCmdRun.exe'
if (Test-Path -LiteralPath $mp) {
    try {
        $p = Start-Process -FilePath $mp -ArgumentList @('-SignatureUpdate', '-MMPC') -WindowStyle Hidden -PassThru
        if ($p.WaitForExit(300000)) { Write-RagoLog ('définitions Defender (MMPC) : code {0}' -f $p.ExitCode) }
        else { Write-RagoLog 'définitions Defender (MMPC) : plus de 5 min, laissé en fond' 'WARN' }
    } catch { Write-RagoLog ('définitions Defender : ' + $_.Exception.Message) 'WARN' }
} else {
    Write-RagoLog ('définitions Defender : {0} absent' -f $mp) 'WARN'
}
exit 0
