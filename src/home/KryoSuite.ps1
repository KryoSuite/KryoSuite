# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# KryoSuite.ps1 - for old shortcuts: opens KryoSuite.exe, which has the icon beside the clock, too (since 0.2.21). Everything else is in opener.py.
$own = "$PSScriptRoot\window\KryoSuite.exe"
if (Test-Path -LiteralPath $own) { Start-Process -FilePath $own } else { . "$PSScriptRoot\places.ps1"; Start-Process -FilePath $KS.Py -ArgumentList '-I', "`"$PSScriptRoot\opener.py`"" }
