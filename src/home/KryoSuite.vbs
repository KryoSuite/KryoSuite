' KryoSuite. Copyright (C) 2026-2027 KryoWare
' SPDX-License-Identifier: GPL-3.0-or-later
' KryoSuite.vbs - for old shortcuts and pinned buttons: opens KryoSuite.exe (since 0.2.21), and when that file is missing, opener.py
Set f = CreateObject("Scripting.FileSystemObject"): h = f.GetParentFolderName(WScript.ScriptFullName): own = h & "\window\KryoSuite.exe": q = Chr(34)
If f.FileExists(own) Then
  CreateObject("WScript.Shell").Run q & own & q, 1, False
Else
  r = f.GetParentFolderName(f.GetParentFolderName(h)): p = r & "\runtime\python\pythonw.exe"
  If Not f.FileExists(p) Then p = r & "\comfyui\ComfyUI_windows_portable\python_embeded\pythonw.exe"
  CreateObject("WScript.Shell").Run q & p & q & " -I " & q & h & "\opener.py" & q, 1, False
End If
