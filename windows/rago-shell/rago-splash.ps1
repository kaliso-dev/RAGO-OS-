# SPDX-License-Identifier: GPL-2.0
<#
.SYNOPSIS
    Image de continuité du Fast OS Switch (module M6), micro-Windows.

.DESCRIPTION
    Fenêtre plein écran, sans bordure, au premier plan : la dernière image de
    Rago (RAGO-COMM\switch\frame.png, écrite par Linux au moment du clic) ou, à
    défaut, un fond noir avec « Rago ». Lancée par rago-shell.ps1 dans un
    processus à part, fermée par lui dès que le jeu tourne (ou quand le client
    du jeu attend le joueur), et au plus tard après -MaxSeconds.
    Clic ou Échap : fermée tout de suite (le joueur n'est jamais bloqué).
#>
[CmdletBinding()]
param([string]$ImagePath, [ValidateRange(5, 600)][int]$MaxSeconds = 60)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$form = New-Object System.Windows.Forms.Form
$form.FormBorderStyle = [System.Windows.Forms.FormBorderStyle]::None
$form.WindowState = [System.Windows.Forms.FormWindowState]::Maximized
$form.TopMost = $true
$form.ShowInTaskbar = $false
$form.BackColor = [System.Drawing.Color]::Black
$form.KeyPreview = $true
$form.Cursor = [System.Windows.Forms.Cursors]::WaitCursor

$img = $null
if ($ImagePath -and (Test-Path -LiteralPath $ImagePath)) {
    try { $img = [System.Drawing.Image]::FromFile($ImagePath) } catch { $img = $null }
}
if ($null -ne $img) {
    $pic = New-Object System.Windows.Forms.PictureBox
    $pic.Dock = [System.Windows.Forms.DockStyle]::Fill
    $pic.SizeMode = [System.Windows.Forms.PictureBoxSizeMode]::Zoom
    $pic.Image = $img
    $pic.BackColor = [System.Drawing.Color]::Black
    $pic.Add_Click({ $form.Close() })
    $form.Controls.Add($pic)
} else {
    $lbl = New-Object System.Windows.Forms.Label
    $lbl.Dock = [System.Windows.Forms.DockStyle]::Fill
    $lbl.TextAlign = [System.Drawing.ContentAlignment]::MiddleCenter
    $lbl.ForeColor = [System.Drawing.Color]::White
    $lbl.Font = New-Object System.Drawing.Font('Segoe UI', 36)
    $lbl.Text = 'Rago'
    $lbl.Add_Click({ $form.Close() })
    $form.Controls.Add($lbl)
}
$form.Add_KeyDown({ param($s, $e) if ($e.KeyCode -eq [System.Windows.Forms.Keys]::Escape) { $form.Close() } })
$form.Add_Click({ $form.Close() })

$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = $MaxSeconds * 1000
$timer.Add_Tick({ $timer.Stop(); $form.Close() })
$timer.Start()

[void]$form.ShowDialog()
$timer.Dispose()
if ($null -ne $img) { $img.Dispose() }
$form.Dispose()
