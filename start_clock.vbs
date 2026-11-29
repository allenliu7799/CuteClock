' CuteClock 启动器：不弹控制台窗口，直接运行同目录下的 cute_clock.pyw
Option Explicit

Dim sh, fso, base, pyw, cand, i

Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
base = fso.GetParentFolderName(WScript.ScriptFullName)

' 依次尝试常见的 pythonw.exe 位置，都没找到就交给系统 PATH
cand = Array( _
  sh.ExpandEnvironmentStrings("%LOCALAPPDATA%\Programs\Python\Python313\pythonw.exe"), _
  sh.ExpandEnvironmentStrings("%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe"), _
  sh.ExpandEnvironmentStrings("%LOCALAPPDATA%\Programs\Python\Python311\pythonw.exe"), _
  "C:\Python313\pythonw.exe", _
  "C:\Python312\pythonw.exe", _
  "C:\Python311\pythonw.exe")

pyw = ""
For i = 0 To UBound(cand)
  If fso.FileExists(cand(i)) Then
    pyw = cand(i)
    Exit For
  End If
Next

If pyw = "" Then pyw = "pythonw.exe"

sh.Run """" & pyw & """ """ & base & "\cute_clock.pyw""", 0, False
