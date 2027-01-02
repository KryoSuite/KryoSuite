# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
param([switch]$Once)
# kryo-watchdog.ps1 - the "Fix it" button (-Once): starts what should run, checks it, prints a plain report and ends. Places come from app\home\places.ps1.
# It never stays running and nothing starts it by itself (the old permanent mode was never used and is gone).
$ErrorActionPreference = 'SilentlyContinue'
. "$(Split-Path $PSScriptRoot)\home\places.ps1"
if ($KS.Mine -or -not $Once) { return }
$Log = "$($KS.Logs)\watchdog.log"; $Ev = "$($KS.Data)\data\watchdog.json"
function Note($t) { Add-Content -LiteralPath $Log "$(Get-Date -f 'yyyy-MM-dd HH:mm:ss') $t" -Encoding utf8 }
function Say($t) {
  Note $t; $list = @(); if (Test-Path -LiteralPath $Ev) { $list = @([IO.File]::ReadAllText($Ev) | ConvertFrom-Json | ForEach-Object { $_ }) }
  $list = @($list + [pscustomobject]@{ time = [DateTimeOffset]::Now.ToUnixTimeSeconds(); text = $t } | Select-Object -Last 50)
  [IO.File]::WriteAllText($Ev, (ConvertTo-Json $list), (New-Object Text.UTF8Encoding $false))
}
function Up($port) { $c = New-Object Net.Sockets.TcpClient; try { $c.ConnectAsync('127.0.0.1', $port).Wait(1500) -and $c.Connected } catch { $false } finally { $c.Close() } }
function Launch($cmd, $dir) { Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd; CurrentDirectory = $dir } | Out-Null }
$cfg = $env:KRYOSUITE_CONFIG      # a program started through Windows does not get this one: started directly then
function StartApp { if ($cfg) { Start-Process $KS.Py -ArgumentList '-I', "`"$($KS.Home)\home_server.py`"" -WindowStyle Hidden } else { Launch "`"$($KS.Py)`" -I `"$($KS.Home)\home_server.py`"" $KS.Home } }
function StartEngine { & "$PSScriptRoot\Start-Engine.ps1" }
$Pieces = [ordered]@{ 'KryoSuite' = @{ port = $KS.App; start = { StartApp } } }
if ($KS.EngineExe) { $Pieces['Chat engine'] = @{ port = $KS.Engine; start = { StartEngine } } }

if ($Once) {
  Remove-Item -LiteralPath "$(Split-Path $KS.Killed)\engine-off.txt" -Force      # Fix it switches the AI on again after Kill everything
  $did = @(); foreach ($n in $Pieces.Keys) { if (-not (Up $Pieces[$n].port)) { & $Pieces[$n].start | Out-Null; $did += $n } }
  if ($did) { Say "Fix it: started $($did -join ', ')." } else { Note 'Fix it: everything was already running' }
  $r = $null; foreach ($i in 1..20) { $r = Invoke-RestMethod "http://127.0.0.1:$($KS.App)/api/selfcheck" -Method Post -ContentType 'application/json' -Body '{}' -TimeoutSec 60; if ($r) { break }; Start-Sleep 1 }
  [pscustomobject]@{ started = $did; passed = $r.passed; total = $r.total; problems = @($r.results | Where-Object { -not $_.ok } | ForEach-Object { "$($_.name): $($_.fix)" }) } | ConvertTo-Json -Compress
}
