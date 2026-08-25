MsgBox "Script launched, have fun.", "Info", "Iconi"

^+z::
{
    ; Copying the text
    A_Clipboard := ""
    Send "^c"

    if !ClipWait(1) {
        MsgBox "Something went wrong while copying text.", "Error", "Iconx"
        return
    }

    selectedText := A_Clipboard


    ; Checking length
    if StrLen(selectedText) < 200 {
        MsgBox "Selected text is too short! Did you copy it correctly?", "Error", "Iconx"
        return
    }


    ; Creating the role desc file
    txtFile := A_ScriptDir "\prompt_role_desc.txt"
    FileDelete(txtFile)
    FileAppend(selectedText, txtFile, "UTF-8")


    ; Executing the Python script
    pyFile := A_ScriptDir "\main.py"

    if FileExist(pyFile) {
        Run('cmd.exe /k python "' pyFile '"')
    } else {
        MsgBox "Could not locate the Python script.", "Error", "Iconx"
    }


    ; Open the output window
    outputFolder := A_ScriptDir "\.OUTPUT"

	if !DirExist(outputFolder)
    	DirCreate(outputFolder)

    shell := ComObject("Shell.Application")

    for window in shell.Windows {
        try {
            if InStr(window.FullName, "explorer.exe")
                && (window.Document.Folder.Self.Path = outputFolder)
            {
                window.Visible := true
                window.Document.Focus()
                WinActivate(window.HWND)
                return
            }
        }
    }

    ; If output folder isn't open already
    Run('explorer.exe "' outputFolder '"')
}