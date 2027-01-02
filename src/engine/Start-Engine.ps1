# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# Start-Engine.ps1 - starts the chat engine (llama-server) in the background, only for this PC (127.0.0.1). Does nothing when it is running already.
# Everything comes from kryosuite.json (see app\home\places.ps1). -Restart stops this engine first. No window, no internet.
# -Stop ends it. Only this install's engine: the one we started, or our port and our list of models; never another llama-server.
param([switch]$Restart, [switch]$Inner, [switch]$Stop)
$ErrorActionPreference = 'Stop'
. "$(Split-Path $PSScriptRoot)\home\places.ps1"
$log = "$($KS.Logs)\engine-start.log"
New-Item -ItemType Directory -Force $KS.Logs | Out-Null
function Note($m) { try { Add-Content -LiteralPath $log "$(Get-Date -Format s) $m" -Encoding utf8 } catch {} }
function Test-Engine { try { (Invoke-RestMethod "http://127.0.0.1:$($KS.Engine)/health" -TimeoutSec 2).status -eq 'ok' } catch { $false } }
if ($KS.Mine) { return }      # the first install has its own start script
$off = "$(Split-Path $KS.Killed)\engine-off.txt"      # there = Kill everything was pressed
$rec = "$(Split-Path $KS.Killed)\engine.json"      # the engine we started: its number and when it began
function Read-Rec($file) { try { [IO.File]::ReadAllText($file) | ConvertFrom-Json } catch { $null } }
function Test-Rec($r, $p) { $r -and $r.pid -eq $p.ProcessId -and [Math]::Abs($r.born - ([DateTimeOffset]$p.CreationDate).ToUnixTimeMilliseconds()) -lt 1500 }
function Get-Long($f) {      # the full name: capitals don't matter, short names like KRYOSU~1 are written out
  try { $f = [IO.Path]::GetFullPath($f); if ($f -notlike '*~*') { return $f }
    $o = [IO.Path]::GetPathRoot($f); foreach ($x in $f.Substring($o.Length).Split('\')) { $n = @(if ($x -like '*~*') { [IO.Directory]::GetFileSystemEntries($o, $x) }); $o = if ($n.Count -eq 1) { $n[0] } else { [IO.Path]::Combine($o, $x) } }; $o } catch { $f }
}
function Get-Ours {      # the one we started, or our port and our list of models. The program alone says nothing: it can be one the person uses themselves
  $all = @(Get-CimInstance Win32_Process); $ini = Get-Long $KS.Models; $r = Read-Rec $rec
  $own = @($all | Where-Object { (Test-Rec $r $_) -or ($_.Name -ne 'powershell.exe' -and $_.CommandLine -match "--port`"?\s+`"?$($KS.Engine)(\D|$)" -and $_.CommandLine -match '--models-preset"?\s+(?:"([^"]+)"|(\S+))' -and (Get-Long ($Matches[1] + $Matches[2])) -eq $ini) })
  for ($i = 0; $i -lt $own.Count; $i++) { $o = $own[$i]; $own += @($all | Where-Object { $_.ParentProcessId -eq $o.ProcessId -and $_.CreationDate -ge $o.CreationDate -and $own.ProcessId -notcontains $_.ProcessId }) }
  $own
}
function Stop-Ours {
  $own = @(Get-Ours); $own | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
  if ($own) { Wait-Process -Id $own.ProcessId -Timeout 10 -ErrorAction SilentlyContinue }
}
if ($Stop) {
  Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -like '*-Inner*' -and $_.CommandLine.IndexOf($PSCommandPath, [StringComparison]::OrdinalIgnoreCase) -ge 0 } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
  Stop-Ours; return
}
if (-not $KS.EngineExe -or -not (Test-Path -LiteralPath $KS.EngineExe)) { Note 'There is no engine on this PC yet: open the setup.'; exit 2 }
if (-not $Inner) {      # a second hidden PowerShell does the work: an engine started from here would hold on to the caller's output, and "Fix it" would never end
  $a = @('-NoProfile', '-ExecutionPolicy', 'RemoteSigned', '-File', "`"$PSCommandPath`"", '-Inner'); if ($Restart) { $a += '-Restart' }
  $p = Start-Process powershell -WindowStyle Hidden -PassThru -ArgumentList $a; $p.WaitForExit(90000) | Out-Null; exit
}
$lock = New-Object System.Threading.Mutex($false, "Local\KryoSuiteEngine$($KS.Engine)")
$got = $false; try { $got = $lock.WaitOne(75000) } catch [System.Threading.AbandonedMutexException] { $got = $true }
if (-not $got) { exit }
try {
  if ($Restart) {      # the list of models or the engine has changed; an engine that started after that knows it already
    Remove-Item -LiteralPath $off -Force -ErrorAction SilentlyContinue
    $r = Read-Rec "$(Split-Path $rec)\app.json"
    if (-not @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like $KS.Server -or (Test-Rec $r $_) })) { Stop-Ours; Note 'KryoSuite is closed: its engine starts with it'; exit }
    $own = @(Get-Ours); $new = @($own | Where-Object { $_.ExecutablePath -eq [IO.Path]::GetFullPath($KS.EngineExe) -and $_.CreationDate -gt (Get-Item -LiteralPath $KS.Models).LastWriteTime })
    if ($new -and (Test-Engine)) { Note 'the engine has the new list already'; exit }
    Stop-Ours
  }
  # asked only when somebody listens there: this takes seconds
  $used = [bool]([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() | Where-Object Port -eq $KS.Engine)
  $port = @(if ($used) { Get-NetTCPConnection -State Listen -LocalPort $KS.Engine -ErrorAction SilentlyContinue | Where-Object { $_.LocalAddress -in '127.0.0.1', '0.0.0.0', '::' } | ForEach-Object OwningProcess })
  if ($port) {
    $own = @(Get-Ours | ForEach-Object ProcessId)
    if (-not @($port | Where-Object { $own -contains $_ })) { Note "PROBLEM: another program ($((Get-Process -Id $port[0] -ErrorAction SilentlyContinue).ProcessName)) is using port $($KS.Engine). The engine was not started."; exit 3 }
  }
  if ($used -and (Test-Engine)) { Note 'engine already running'; exit }
  if (Test-Path -LiteralPath $off) { Note 'switched off with Kill everything: not started'; exit 4 }
  $err = "$($KS.Logs)\llama-server.log"
  if ((Test-Path -LiteralPath $err) -and (Get-Item -LiteralPath $err).Length -gt 0) { Move-Item -LiteralPath $err "$($KS.Logs)\llama-server.before.log" -Force }
  $env:CUDA_DEVICE_ORDER = 'PCI_BUS_ID'      # card numbers as the driver counts them, like in models.ini
  $p = Start-Process -PassThru -FilePath $KS.EngineExe -WindowStyle Hidden -RedirectStandardError $err -RedirectStandardOutput "$($KS.Logs)\llama-server.out.log" `
    -ArgumentList '--models-preset', "`"$($KS.Models)`"", '--models-max', '1', '--host', '127.0.0.1', '--cors-origins', 'localhost', '--port', "$($KS.Engine)", '--no-webui'
  try { New-Item -ItemType Directory -Force (Split-Path $rec) | Out-Null; [IO.File]::WriteAllText($rec, "{`"pid`": $($p.Id), `"born`": $(([DateTimeOffset]$p.StartTime).ToUnixTimeMilliseconds())}") } catch {}
  $t = (Get-Date).AddSeconds(60); while (-not (Test-Engine) -and (Get-Date) -lt $t -and -not $p.HasExited) { Start-Sleep -Milliseconds 500 }
  Note $(if (Test-Engine) { 'engine started (a model loads with the first question)' } else { "PROBLEM: the engine $(if ($p.HasExited) { 'ended by itself' } else { 'did not answer within 60 s' }), see llama-server.log" })
} catch { Note "ERROR $_" }
finally { $lock.ReleaseMutex() }
