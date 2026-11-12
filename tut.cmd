@echo off
rem Launcher for Windows. Put this folder on PATH to run "tut ...".
rem Keep this file ASCII only: cmd.exe garbles non-ASCII text here.
set PYTHONUTF8=1
python "%~dp0tut" %*
