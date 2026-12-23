@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Freefall VN - Windows
set "PACKAGE=%~dp0FreefallVN.pyz"
if not exist "%PACKAGE%" (
  echo Hay giai nen toan bo tep ZIP truoc khi cai dat.
  pause
  exit /b 1
)
echo Freefall VN - Cai cho tai khoan Windows hien tai
echo Kiem tra Python 3.11+ va Tk...
call :detect
if defined RUNTIME goto setup
echo Can Python 3.11 tro len, co Tk. Khong can CUDA hay GPU roi.
where.exe winget.exe >nul 2>&1
if errorlevel 1 goto missing
choice /c YN /m "Cai Python 3.12 tu nguon winget cho tai khoan nay"
if errorlevel 2 exit /b 1
if errorlevel 1 (
  winget.exe install --exact --id Python.Python.3.12 --source winget --scope user
  call :detect
)
if not defined RUNTIME goto missing
:setup
"%RUNTIME%" %FLAGS% -I -B -S "%PACKAGE%" --install
if errorlevel 1 (
  echo Cai dat khong thanh cong. Kiem tra thong bao o tren.
  pause
  exit /b 1
)
exit /b 0

:detect
set "RUNTIME="
set "FLAGS="
for %%V in (314 313 312 311 315) do (
  if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" -I -S -B -c "import sys,ssl,tkinter,winreg;sys.exit(sys.version_info[:2]<(3,11))" >nul 2>&1
    if not errorlevel 1 (
      set "RUNTIME=%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
      exit /b 0
    )
  )
)
where.exe py.exe >nul 2>&1
if not errorlevel 1 (
  py.exe -3 -I -S -B -c "import sys,ssl,tkinter,winreg;sys.exit(sys.version_info[:2]<(3,11))" >nul 2>&1
  if not errorlevel 1 (
    set "RUNTIME=py.exe"
    set "FLAGS=-3"
    exit /b 0
  )
)
where.exe python.exe >nul 2>&1
if not errorlevel 1 (
  python.exe -I -S -B -c "import sys,ssl,tkinter,winreg;sys.exit(sys.version_info[:2]<(3,11))" >nul 2>&1
  if not errorlevel 1 set "RUNTIME=python.exe"
)
exit /b 0

:missing
echo Cai Python 3.11+ co Tcl/Tk tu https://www.python.org/downloads/windows/
echo Sau do mo lai Cai-dat.cmd. Neu khong muon cai, chi can dong cua so nay.
pause
exit /b 1
