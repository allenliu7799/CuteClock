' CuteClock launcher - starts the clock without a console window
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
base = fso.GetParentFolderName(WScript.ScriptFullName)

pyw = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%\Programs\Python\Python313\pythonw.exe")
If Not fso.FileExists(pyw) Then
  pyw = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe")
End If
If Not fso.FileExists(pyw) Then
  pyw = "pythonw.exe"
End If

sh.Run """" & pyw & """ """ & base & "\cute_clock.pyw""", 0, False
