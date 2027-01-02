# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# places.ps1 - the same places as places.py, for the tray and the watchdog. Dot-source it: . "<home>\places.ps1"  -> $KS
# kryosuite.json found (KRYOSUITE_CONFIG or looking upwards) = that file; else the first install: <place>\stack\home -> <place>.
$KS = & {
  $here = $PSScriptRoot; $file = $env:KRYOSUITE_CONFIG; if ($env:KRYOSUITE_FIRST -or ($file -and (Split-Path $file -Leaf) -eq 'setup-window.json')) { $file = $null }; $d = $here
  while (-not $file -and $d) { if (Test-Path -LiteralPath "$d\kryosuite.json") { $file = "$d\kryosuite.json" }; $d = Split-Path $d }
  $read = { param($p) try { [IO.File]::ReadAllText($p) | ConvertFrom-Json } catch { $null } }
  if ($env:KRYOSUITE_FIRST -or (-not $file -and $here -like '*\stack\home')) {
    $o = & $read "$here\owner.json"
    $r = if ($env:KRYOSUITE_FIRST) { $env:KRYOSUITE_FIRST } else { Split-Path (Split-Path $here) }
    return @{ Mine = $true; Root = $r; Home = "$r\stack\home"; Data = "$r\KryoSuite"; Logs = "$r\logs"; Killed = "$r\stack\health\killed.json"; Pip = $o.pip_app; Game = $o.game.name
      Py = "$r\comfyui\ComfyUI_windows_portable\python_embeded\pythonw.exe"; App = $(if ($o.ports.app) { $o.ports.app } else { 8200 }); Engine = $(if ($o.ports.engine) { $o.ports.engine } else { 8080 }); Window = '*KryoSuite\window-profile*'; Server = '*home_server.py*' }
  }
  if (-not $file) { $file = "$(Split-Path (Split-Path $here))\kryosuite.json" }
  # held by another program: wait, then stop; damaged or empty: stop after two seconds. Never go on with the usual folder and port
  $c = $null; $end = (Get-Date).AddSeconds($(if ($env:KRYOSUITE_WAIT) { [double]$env:KRYOSUITE_WAIT } else { 60 })); $soon = (Get-Date).AddSeconds(2); $name = Split-Path $file -Leaf; $talk = $null; $first = $false
  while ((Test-Path -LiteralPath $file) -or @(Get-ChildItem -LiteralPath (Split-Path $file) -Filter "$name.damaged-*" -Force -ErrorAction SilentlyContinue).Count) {
    $text = $null; $said = $null
    try { $text = [IO.File]::ReadAllText($file) } catch [IO.FileNotFoundException] { $text = '' } catch { }
    if ($null -ne $text) {
      try { $c = $text | ConvertFrom-Json } catch { $c = $null }
      if ($c -is [Management.Automation.PSCustomObject] -and @($c.PSObject.Properties).Count) { if ($talk) { $talk.Dispose() }; break }
      $c = $null
      if ((Get-Date) -ge $soon) { $said = "KryoSuite's settings file $name is damaged. Please open KryoSuite from the Start menu: it keeps the damaged file and opens the setup. Your chats stay where they are." }
    } elseif ((Get-Date) -ge $end) { $said = "Another program is using KryoSuite's file $name right now. KryoSuite wasn't started and nothing was changed. Please try again in a moment." }
    if ($env:KRYOSUITE_BOX -and -not $talk) {      # two clicks while the file is held: only the first of the waiting programs says it (places.py and start.py use the same name)
        $h = [Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes([IO.Path]::GetFullPath($file).ToLowerInvariant()))
        $talk = New-Object Threading.Mutex($false, "Local\KryoSuiteHeld-$((-join ($h | ForEach-Object { $_.ToString('x2') })).Substring(0, 16))", [ref]$first)
    }
    if ($said) {
        if ($env:KRYOSUITE_BOX) { Add-Type -AssemblyName System.Windows.Forms; if ($first) { [void][Windows.Forms.MessageBox]::Show($said, 'KryoSuite', 'OK', 'Warning') } } else { [Console]::Error.WriteLine($said) }
        [Environment]::Exit(75)      # "exit" would only end this file, and the caller would go on without any places
    }
    Start-Sleep -Milliseconds 200
  }
  $r = Split-Path $file
  $full = { param($v, $else) if (-not $v) { $else } elseif ([IO.Path]::IsPathRooted($v)) { [Environment]::ExpandEnvironmentVariables($v) } else { $x = [Environment]::ExpandEnvironmentVariables($v); if ([IO.Path]::IsPathRooted($x)) { $x } else { Join-Path $r $x } } }
  $data = & $full $c.data "$r\data"
  $py = "$(Split-Path (Split-Path $here))\runtime\python\pythonw.exe"
  $esc = { param($p) '*' + ($p -replace '([\[\]`])', '`$1') + '*' }
  @{ Mine = $false; Root = $r; Home = $here; Data = $data; Logs = (& $full $c.logs "$data\logs"); Killed = "$data\run\killed.json"; Pip = $null; Game = $null; Py = $py; Models = (& $full $c.models_ini "$data\models.ini"); EngineExe = (& $full $c.engine_exe $null)
    App = $(if ($c.ports.app) { [int]$c.ports.app } else { 8200 }); Engine = $(if ($c.ports.engine) { [int]$c.ports.engine } else { 8080 }); Window = (& $esc "$data\window-profile"); Server = (& $esc "$here\home_server.py") }
}
