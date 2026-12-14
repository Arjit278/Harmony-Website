' Runs the SEO pipeline with no visible console window.
' Used by the Windows scheduled task: a hidden console cannot be closed by
' accident, which is what killed the old 11:00 runs (exit 0xC000013A).
Option Explicit
Dim sh, fso, here, rc
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
here = fso.GetParentFolderName(WScript.ScriptFullName)
rc = sh.Run("cmd /c """ & here & "\RUN_HARMONY_SEO.bat"" auto", 0, True)
WScript.Quit rc
