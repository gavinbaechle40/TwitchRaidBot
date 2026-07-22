Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
folder = fso.GetParentFolderName(WScript.ScriptFullName)

' When copied to Startup, use the tracker path stored beside this script if available.
trackerFolder = folder
candidate = folder & "\run_tracker.bat"

If Not fso.FileExists(candidate) Then
    trackerFolder = "REPLACE_TRACKER_FOLDER"
End If

command = "cmd /c cd /d """ & trackerFolder & """ && run_tracker.bat"
shell.Run command, 0, False
