@echo off
setlocal
chcp 65001 >nul
title One by One
pushd "%~dp0" || exit /b 1
if not exist "app\start.py" goto missing
if not exist "runtime\python.exe" goto setup
if not exist "runtime\dependencies.zip" goto missing
goto run
:setup
if not exist "tools\bootstrap.ps1" goto missing
echo Preparing Python and app dependencies in the local runtime folder.
echo This first run needs access to python.org and files.pythonhosted.org.
powershell.exe -NoProfile -File ".\tools\bootstrap.ps1"
if errorlevel 1 goto failed
:run
"runtime\python.exe" -I -B -X utf8 "app\start.py"
if errorlevel 1 goto failed
popd
exit /b 0
:missing
echo Please extract all files into a new folder before running Start.cmd.
:failed
pause
popd
exit /b 1
