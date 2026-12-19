# SPDX-License-Identifier: GPL-2.0
#
# Rago OS - Fast OS Switch (module M6), côté micro-Windows : fonctions du shell.
#
# Installé dans C:\Rago\shell\RagoSwitch.psm1, utilisé par C:\Rago\shell\rago-shell.ps1.
#
# Contrat avec Linux (host/lib/rago_switch.py) dans RAGO-COMM (FAT32) :
#   switch\request.json  Linux -> Windows : nonce, mode, jeu (profil, lanceur,
#                        identifiant, exécutables, requête « launch » de M7),
#                        délais (policy), image de Rago (frame)
#   switch\frame.png     dernière image de Rago (facultative)
#   switch\result.json   Windows -> Linux : état et heures, réécrit à chaque étape
# État local (ce Windows seulement) : C:\ProgramData\Rago\switch-state.json
# (démarrages comptés par nonce, pour ne jamais boucler).
#
# Aucune dissimulation : on lance le jeu par son client officiel et on regarde
# seulement si ses processus tournent.
#
# Windows PowerShell 5.1 : pas de syntaxe propre à PowerShell 7.

Set-StrictMode -Version 2.0

$script:NonceRx = '^[0-9a-f]{32}$'
$script:LaunchRx = '^launch-(steam|epic|riot)-[a-z0-9-]{1,80}$'
$script:ExeRx = '^[A-Za-z0-9 ._()+-]{1,96}\.exe$'

function Test-RagoSwitchProp {
    param($Object, [string]$Name)
    return ($null -ne $Object -and $Object.PSObject.Properties.Name -contains $Name)
}

function Get-RagoSwitchStatePath { return (Join-Path (Get-RagoDataDir) 'switch-state.json') }

# Demande de bascule valide, ou $null (absente, illisible ou refusée : journalisé).
function Get-RagoSwitchRequest {
    param([Parameter(Mandatory = $true)][string]$CommRoot)
    $p = Join-Path $CommRoot 'switch\request.json'
    if (-not (Test-Path -LiteralPath $p)) { return $null }
    try { $r = Read-RagoJson $p } catch { Write-RagoLog ('switch\request.json illisible : ' + $_.Exception.Message) 'ERROR'; return $null }
    $why = $null
    if (-not (Test-RagoSwitchProp $r 'kind') -or $r.kind -ne 'rago-switch-request') { $why = 'type inconnu' }
    elseif (-not (Test-RagoSwitchProp $r 'schema') -or [int]$r.schema -ne 1) { $why = 'schéma inconnu' }
    elseif (-not (Test-RagoSwitchProp $r 'nonce') -or [string]$r.nonce -notmatch $script:NonceRx) { $why = 'nonce invalide' }
    elseif (-not (Test-RagoSwitchProp $r 'mode') -or @('rapide', 'preserve') -notcontains [string]$r.mode) { $why = 'mode invalide' }
    elseif (-not (Test-RagoSwitchProp $r 'game') -or -not (Test-RagoSwitchProp $r 'policy')) { $why = 'jeu ou délais absents' }
    elseif (@('steam', 'epic', 'riot') -notcontains [string]$r.game.launcher) { $why = 'lanceur inconnu' }
    if ($null -eq $why -and $r.game.launch_request_id -and [string]$r.game.launch_request_id -notmatch $script:LaunchRx) { $why = 'requête de lancement invalide' }
    if ($null -eq $why) {
        foreach ($x in @($r.game.exe)) { if ($x -and [string]$x -notmatch $script:ExeRx) { $why = ('exécutable refusé : ' + $x) } }
    }
    if ($null -ne $why) { Write-RagoLog ('switch\request.json refusée : ' + $why) 'ERROR'; return $null }
    return $r
}

# Compte ce démarrage pour la bascule $Nonce ; renvoie l'état (boots, done).
function Register-RagoSwitchBoot {
    param([Parameter(Mandatory = $true)][string]$Nonce, [Parameter(Mandatory = $true)][string]$BootId)
    $path = Get-RagoSwitchStatePath
    $st = $null
    try { $st = Read-RagoJson $path } catch { $st = $null }
    if ($null -eq $st -or -not (Test-RagoSwitchProp $st 'nonce') -or $st.nonce -ne $Nonce) {
        $st = [pscustomobject]@{ nonce = $Nonce; boots = @(); done = $false }
    }
    $boots = @($st.boots | Where-Object { $_ })
    if ($boots -notcontains $BootId) { $boots += $BootId }
    $st = [pscustomobject]@{ nonce = $Nonce; boots = $boots; done = [bool]$st.done }
    Write-RagoJson -Path $path -InputObject $st
    return $st
}

function Complete-RagoSwitchState {
    param([Parameter(Mandatory = $true)][string]$Nonce)
    $path = Get-RagoSwitchStatePath
    $st = $null
    try { $st = Read-RagoJson $path } catch { $st = $null }
    $boots = @()
    if ($null -ne $st -and (Test-RagoSwitchProp $st 'nonce') -and $st.nonce -eq $Nonce) { $boots = @($st.boots) }
    Write-RagoJson -Path $path -InputObject ([pscustomobject]@{ nonce = $Nonce; boots = $boots; done = $true })
}

function Test-RagoSwitchDone {
    param([Parameter(Mandatory = $true)][string]$Nonce)
    try { $st = Read-RagoJson (Get-RagoSwitchStatePath) } catch { return $false }
    return ($null -ne $st -and (Test-RagoSwitchProp $st 'nonce') -and $st.nonce -eq $Nonce -and [bool]$st.done)
}

# Heure Unix (secondes, UTC) : Linux compare avec la sienne (horloge en UTC des
# deux côtés : RealTimeIsUniversal posé par M5).
function Get-RagoUnixNow {
    return [Math]::Round(([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() / 1000.0), 3)
}

function Write-RagoSwitchResult {
    param([Parameter(Mandatory = $true)][string]$CommRoot, [Parameter(Mandatory = $true)]$Result)
    $Result.written_at = Get-RagoUtcNow
    try { Write-RagoJson -Path (Join-Path $CommRoot 'switch\result.json') -InputObject $Result }
    catch { Write-RagoLog ('switch\result.json pas écrit : ' + $_.Exception.Message) 'ERROR' }
}

# État de la requête « launch » de M7 (pending, waiting_user, running, done,
# failed, cancelled) écrit par l'agent, ou $null.
function Get-RagoLaunchState {
    param([Parameter(Mandatory = $true)][string]$CommRoot, [string]$RequestId)
    if (-not $RequestId) { return $null }
    $p = Join-Path $CommRoot ('library\results\{0}.json' -f $RequestId)
    try { $r = Read-RagoJson $p } catch { return $null }
    if ($null -eq $r -or -not (Test-RagoSwitchProp $r 'state')) { return $null }
    return [string]$r.state
}

# Noms de processus du jeu (sans .exe). Ordre : exécutables donnés par Linux
# (profil du jeu), puis fichiers principaux connus du produit Riot (launchers.json de M7).
function Get-RagoGameProcessNames {
    param([Parameter(Mandatory = $true)]$Request)
    $names = @()
    foreach ($x in @($Request.game.exe)) { if ($x) { $names += [System.IO.Path]::GetFileNameWithoutExtension([string]$x) } }
    if ($names.Count -eq 0 -and [string]$Request.game.launcher -eq 'riot') {
        $lj = Join-Path (Get-RagoRootDir) 'agent\launchers.json'
        try {
            $L = Read-RagoJson $lj
            $prod = [string]$Request.game.launcher_id
            if ($null -ne $L -and $L.riot.products.PSObject.Properties.Name -contains $prod) {
                foreach ($f in @($L.riot.products.$prod.main_files)) {
                    $leaf = Split-Path -Leaf ([string]$f)
                    # Le lanceur du jeu (VALORANT.exe) se ferme vite : on garde le binaire Win64 s'il y en a un.
                    if ($leaf -like '*Win64*' -or @($L.riot.products.$prod.main_files).Count -eq 1) { $names += [System.IO.Path]::GetFileNameWithoutExtension($leaf) }
                }
            }
        } catch { Write-RagoLog ('launchers.json illisible : ' + $_.Exception.Message) 'WARN' }
    }
    return @($names | Select-Object -Unique)
}

# Le jeu tourne-t-il ? Processus nommés, sinon pour Steam la valeur
# RunningAppID du client (numéro de l'application en cours, 0 sinon).
function Test-RagoGameRunning {
    param([Parameter(Mandatory = $true)]$Request, [string[]]$Names)
    # @($null) compte 1 élément en PowerShell : on filtre les vides.
    $list = @($Names | Where-Object { $_ })
    foreach ($n in $list) {
        if (@(Get-Process -Name $n -ErrorAction SilentlyContinue).Count -gt 0) { return $true }
    }
    if ($list.Count -eq 0 -and [string]$Request.game.launcher -eq 'steam') {
        $v = Get-ItemProperty -LiteralPath 'HKCU:\Software\Valve\Steam' -Name RunningAppID -ErrorAction SilentlyContinue
        if ($null -ne $v -and [string]$v.RunningAppID -eq [string]$Request.game.launcher_id) { return $true }
    }
    return $false
}

function Test-RagoCanWatchGame {
    param([Parameter(Mandatory = $true)]$Request, [string[]]$Names)
    return (@($Names | Where-Object { $_ }).Count -gt 0 -or [string]$Request.game.launcher -eq 'steam')
}

# Fenêtre de la console du shell : réduite pendant le jeu, rendue au besoin.
function Set-RagoConsoleWindow {
    param([ValidateSet('minimize', 'restore')][string]$State)
    if (-not ('Rago.ConsoleWin' -as [type])) {
        Add-Type -Namespace Rago -Name ConsoleWin -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("kernel32.dll")] public static extern System.IntPtr GetConsoleWindow();
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr hWnd, int nCmdShow);
'@
    }
    $h = [Rago.ConsoleWin]::GetConsoleWindow()
    if ($h -eq [System.IntPtr]::Zero) { return }
    if ($State -eq 'minimize') { [void][Rago.ConsoleWin]::ShowWindow($h, 6) } else { [void][Rago.ConsoleWin]::ShowWindow($h, 9) }
}

# Image de continuité (rago-splash.ps1, processus à part : sa boucle de fenêtre
# ne bloque pas le shell). Renvoie le processus, ou $null.
function Start-RagoSplash {
    param([string]$ImagePath, [int]$MaxSeconds = 60)
    $splash = Join-Path $PSScriptRoot 'rago-splash.ps1'
    if (-not (Test-Path -LiteralPath $splash)) { return $null }
    $ps = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
    $a = @('-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File', $splash, '-MaxSeconds', [string]$MaxSeconds)
    if ($ImagePath -and (Test-Path -LiteralPath $ImagePath)) { $a += @('-ImagePath', $ImagePath) }
    try { return (Start-Process -FilePath $ps -ArgumentList $a -PassThru) } catch { Write-RagoLog ('image de continuité : ' + $_.Exception.Message) 'WARN'; return $null }
}

function Stop-RagoSplash {
    param($Process)
    if ($null -eq $Process) { return }
    try { if (-not $Process.HasExited) { $Process.Kill() } } catch { }
}

# Retour à Linux : redémarrage complet. BootNext a été consommé par le firmware
# à l'aller, donc il reprend son ordre normal (systemd-boot, Linux).
function Invoke-RagoReturnToLinux {
    param([string]$Why)
    Write-RagoLog ('retour à Linux : ' + $Why)
    & "$env:SystemRoot\System32\shutdown.exe" /r /t 0 /d p:0:0
}

Export-ModuleMember -Function Get-RagoSwitchRequest, Register-RagoSwitchBoot, Complete-RagoSwitchState, Test-RagoSwitchDone,
    Get-RagoUnixNow, Write-RagoSwitchResult, Get-RagoLaunchState, Get-RagoGameProcessNames, Test-RagoGameRunning,
    Test-RagoCanWatchGame, Set-RagoConsoleWindow, Start-RagoSplash, Stop-RagoSplash, Invoke-RagoReturnToLinux
