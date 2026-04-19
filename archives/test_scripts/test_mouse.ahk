; TFT Bot - Test Mouse Movement
; Run this script to test smooth mouse movement

#NoEnv
SendMode Input
SetWorkingDir %A_ScriptDir%

; Test 1: Move to shop slot 1 (775, 988)
MsgBox, Test mouse movement`n`nClick OK to move to shop slot 1 (775, 988)

; Get current position
MouseGetPos, startX, startY
ToolTip, Starting position: %startX%, %startY%

; Move to slot 1 - fast and smooth
MouseClick, Left, 775, 988, 1, 0.05

Sleep, 500
ToolTip, Clicked slot 1!

; Move to slot 2
Sleep, 1000
MouseClick, Left, 975, 988, 1, 0.05

Sleep, 500
ToolTip, Clicked slot 2!

; Move back to start
Sleep, 1000
MouseClick, Left, %startX%, %startY%, 1, 0.05

ToolTip, Done!
Sleep, 1000
ToolTip
