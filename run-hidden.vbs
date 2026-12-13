Option Explicit
' Start TNet SnipKeys with NO console window.
Dim shell, fso, here, pythonw
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
here = fso.GetParentFolderName(WScript.ScriptFullName)
pythonw = here & "\.venv\Scripts\pythonw.exe"
If Not fso.FileExists(pythonw) Then
  MsgBox "TNet SnipKeys is not installed yet." & vbCrLf & _
         "Double-click install.bat first.", vbExclamation, "TNet SnipKeys"
  WScript.Quit 1
End If
shell.CurrentDirectory = here
shell.Run """" & pythonw & """ """ & here & "\main.py""", 0, False
