# SPDX-License-Identifier: GPL-2.0
<#
.SYNOPSIS
    Shell du micro-Windows Rago avec le Fast OS Switch (module M6), à la place d'explorer.exe.

.DESCRIPTION
    Lancé par Winlogon (valeur Shell, posée par compile_micro_engine.ps1 et
    reposée par rago-boot.ps1) à l'ouverture de session automatique du joueur.
    Pas de bureau, pas de barre des tâches, pas d'explorer.exe.

    Avec une demande de bascule de Linux (RAGO-COMM\switch\request.json) :
      1. attend l'état de sécurité de CE démarrage (rago-security.ps1, M5) ;
         si Windows redémarre sur lui-même pour appliquer le profil demandé,
         ne fait rien (le démarrage suivant reprend la bascule) ;
      2. compte ce démarrage pour la bascule (C:\ProgramData\Rago\switch-state.json) :
         au-delà de policy.max_windows_boots, rend la main à Linux ;
      3. affiche l'image de continuité (dernière image de Rago) et réduit sa
         propre console ;
      4. ouvre la fenêtre de l'agent de la bibliothèque (M7) : elle prend la
         requête « launch » de Linux et lance le jeu par son client officiel ;
      5. attend que le jeu tourne (policy.game_start_timeout_s), ferme l'image
         dès qu'il tourne, ou dès que le client attend le joueur (connexion,
         mise à jour à accepter) ;
      6. attend la fermeture du jeu (policy.game_exit_grace_s de marge : un jeu
         qui se relance garde la main), écrit switch\result.json, puis
         redémarre : le firmware reprend son ordre normal, retour à Linux.
    Chaque étape est écrite dans switch\result.json (Linux la lit au retour).

    Sans demande (ou bascule déjà soldée) : le shell de maintenance de M5
    (C:\Rago\bin\rago-shell.ps1 : console, bibliothèque, retour à Linux).

    Gestionnaire des tâches : Ctrl+Maj+Échap. Échap ou clic ferment l'image.
#>
[CmdletBinding()]
param([int]$WaitSeconds = 120)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Continue'
$bin = Join-Path (Split-Path -Parent $PSScriptRoot) 'bin'
Import-Module (Join-Path $bin 'RagoComm.psm1') -Force
Import-Module (Join-Path $PSScriptRoot 'RagoSwitch.psm1') -Force
Set-RagoLogName 'switch'

$Host.UI.RawUI.WindowTitle = 'Rago - micro-Windows (M6)'
$ps = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$maintenance = Join-Path $bin 'rago-shell.ps1'
$agent = Join-Path (Get-RagoRootDir) 'agent\rago-agent.ps1'
$statusPath = Join-Path (Get-RagoDataDir) 'security-status.json'

function Start-RagoMaintenanceShell {
    param([string]$Why)
    Write-RagoLog ('shell de maintenance (M5) : ' + $Why)
    Set-RagoConsoleWindow restore
    & $ps -NoLogo -NoProfile -ExecutionPolicy Bypass -File $maintenance -WaitSeconds $WaitSeconds
    exit 0
}

# --- 1. état de sécurité de ce démarrage ---------------------------------------------------------
$bootId = Get-RagoBootId
$status = $null
$deadline = (Get-Date).AddSeconds($WaitSeconds)
while ($null -eq $status -and (Get-Date) -lt $deadline) {
    try { $s = Read-RagoJson $statusPath } catch { $s = $null }
    if ($null -ne $s -and $s.PSObject.Properties.Name -contains 'boot_id' -and $s.boot_id -eq $bootId) { $status = $s } else { Start-Sleep -Seconds 1 }
}
if ($null -ne $status -and $status.reboot -eq 'started') {
    Write-Host ('Redémarrage de Windows pour appliquer le profil {0} (une seule fois)...' -f $status.requested) -ForegroundColor Yellow
    Write-RagoLog 'redémarrage de sécurité en cours : la bascule reprend au démarrage suivant'
    while ($true) { Start-Sleep -Seconds 60 }
}

# --- demande de bascule -----------------------------------------------------------------------------
$comm = Get-RagoCommRoot
if ($null -eq $comm) { Start-RagoMaintenanceShell 'RAGO-COMM introuvable' }
$req = Get-RagoSwitchRequest $comm
if ($null -eq $req) { Start-RagoMaintenanceShell 'aucune demande de bascule' }
if (Test-RagoSwitchDone $req.nonce) { Start-RagoMaintenanceShell ('bascule {0} déjà soldée' -f $req.nonce) }

$t0 = Get-RagoUnixNow
$result = [ordered]@{
    schema = 1; kind = 'rago-switch-result'; nonce = [string]$req.nonce; state = 'started'; written_at = $null
    windows_boot_id = $bootId; windows_boots = 0; security = $(if ($null -ne $status) { $status.effective } else { $null })
    t_shell = $t0; t_game_seen = $null; t_game_exit = $null; t_return = $null; launch_state = $null; errors = @()
}

# --- 2. démarrages comptés ------------------------------------------------------------------------
$st = Register-RagoSwitchBoot -Nonce $req.nonce -BootId $bootId
$result.windows_boots = @($st.boots).Count
$max = [int]$req.policy.max_windows_boots
if ($result.windows_boots -gt $max) {
    $result.state = 'abandoned'
    $result.errors += ('{0} démarrages de Windows pour cette bascule (maximum {1})' -f $result.windows_boots, $max)
    $result.t_return = Get-RagoUnixNow
    Write-RagoSwitchResult $comm $result
    Complete-RagoSwitchState $req.nonce
    Invoke-RagoReturnToLinux 'trop de démarrages'
    exit 0
}
if ($null -eq $status) { $result.errors += 'état de sécurité de ce démarrage pas écrit à temps (journal security.log)' }
Write-RagoLog ('bascule {0} : {1} ({2} {3}), mode {4}, démarrage {5}/{6}' -f $req.nonce, $req.game.name, $req.game.launcher, $req.game.launcher_id, $req.mode, $result.windows_boots, $max)
Write-RagoSwitchResult $comm $result

# --- 3. image de continuité -------------------------------------------------------------------------
$frame = $null
if ($req.frame) { $frame = Join-Path $comm ([string]$req.frame).Replace('/', '\') }
$splash = Start-RagoSplash -ImagePath $frame -MaxSeconds 90
Set-RagoConsoleWindow minimize
Write-Host ('Lancement de {0}...' -f $req.game.name) -ForegroundColor Cyan

# --- 4. lancement par l'agent de la bibliothèque (M7) ------------------------------------------------
if (-not $req.game.launch_request_id -or -not (Test-Path -LiteralPath $agent)) {
    Stop-RagoSplash $splash
    $result.state = 'error'
    $result.errors += 'pas de requête de lancement M7, ou agent absent de cette image (C:\Rago\agent)'
    Write-RagoSwitchResult $comm $result
    Complete-RagoSwitchState $req.nonce
    Start-RagoMaintenanceShell 'lancement impossible'
}
Start-Process -FilePath $ps -ArgumentList @('-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Minimized', '-File', $agent, '-Session', '-WaitSeconds', '300') | Out-Null

# --- 5. le jeu s'ouvre ? ------------------------------------------------------------------------------
$names = @(Get-RagoGameProcessNames $req)
$canWatch = Test-RagoCanWatchGame $req $names
$startBy = (Get-Date).AddSeconds([int]$req.policy.game_start_timeout_s)
$seen = $false
while ((Get-Date) -lt $startBy) {
    $ls = Get-RagoLaunchState $comm ([string]$req.game.launch_request_id)
    if ($ls -ne $result.launch_state) { $result.launch_state = $ls; Write-RagoSwitchResult $comm $result }
    if ($ls -eq 'waiting_user') { Stop-RagoSplash $splash }
    if (@('failed', 'cancelled') -contains $ls) { break }
    if ($canWatch -and (Test-RagoGameRunning $req $names)) { $seen = $true; break }
    if (-not $canWatch -and $ls -eq 'done') { break }
    Start-Sleep -Seconds 2
}
Stop-RagoSplash $splash

if (-not $seen) {
    if (-not $canWatch -and $result.launch_state -eq 'done') {
        # Lanceur sans moyen de suivre le jeu (Epic sans exécutable connu) : pas
        # de retour automatique, le joueur revient par le menu.
        $result.state = 'launched_unwatched'
        $result.errors += 'jeu lancé mais impossible à suivre (exécutable inconnu) : retour à Linux par le menu'
        Write-RagoSwitchResult $comm $result
        Complete-RagoSwitchState $req.nonce
        Start-RagoMaintenanceShell 'jeu non suivi'
    }
    $result.state = 'no_game'
    $result.errors += ('le jeu ne s''est pas ouvert (requête M7 : {0})' -f $result.launch_state)
    $result.t_return = Get-RagoUnixNow
    Write-RagoSwitchResult $comm $result
    Complete-RagoSwitchState $req.nonce
    Set-RagoConsoleWindow restore
    Write-Host 'Le jeu ne s''est pas ouvert. Retour à Linux dans 30 s ; [M] pour rester (maintenance).' -ForegroundColor Yellow
    $until = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $until) {
        if ([Console]::KeyAvailable) {
            $k = [Console]::ReadKey($true)
            if ($k.Key -eq [ConsoleKey]::M) { Start-RagoMaintenanceShell 'le joueur reste après un échec' }
        }
        Start-Sleep -Milliseconds 200
    }
    Invoke-RagoReturnToLinux 'le jeu ne s''est pas ouvert'
    exit 0
}

$result.state = 'running'
$result.t_game_seen = Get-RagoUnixNow
Write-RagoSwitchResult $comm $result
Write-RagoLog ('jeu ouvert après {0} s' -f [Math]::Round($result.t_game_seen - $t0, 1))

# --- 6. fermeture du jeu, puis retour ----------------------------------------------------------------
$grace = [int]$req.policy.game_exit_grace_s
while ($true) {
    Start-Sleep -Seconds 2
    if (Test-RagoGameRunning $req $names) { continue }
    $back = $false
    $until = (Get-Date).AddSeconds($grace)
    while ((Get-Date) -lt $until) {
        Start-Sleep -Seconds 1
        if (Test-RagoGameRunning $req $names) { $back = $true; break }
    }
    if (-not $back) { break }
}
$result.state = 'game_exited'
$result.t_game_exit = Get-RagoUnixNow
$result.t_return = $result.t_game_exit
Write-RagoSwitchResult $comm $result
Complete-RagoSwitchState $req.nonce
Write-Host 'Retour à Rago...' -ForegroundColor Cyan
Invoke-RagoReturnToLinux 'jeu fermé'
