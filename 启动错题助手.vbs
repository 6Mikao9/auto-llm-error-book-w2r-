' AI 错题整理助手 - 静默启动脚本（无黑色控制台窗口）
' 双击运行即可启动 GUI，不会弹出命令行窗口

Set objShell = CreateObject("WScript.Shell")
strProjectDir = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
strPython = strProjectDir & "\.venv\Scripts\pythonw.exe"

' 若 pythonw.exe 不存在则回退到 python.exe（会有窗口）
Set fso = CreateObject("Scripting.FileSystemObject")
If Not fso.FileExists(strPython) Then
    strPython = strProjectDir & "\.venv\Scripts\python.exe"
End If

objShell.CurrentDirectory = strProjectDir
objShell.Run """" & strPython & """ -m wrong2right.cli gui", 0, False
