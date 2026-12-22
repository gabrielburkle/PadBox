@echo off
cd /d "%~dp0"
echo === Construindo o instalador do PadBox ===
where python >nul 2>nul
if errorlevel 1 (
  echo Python nao encontrado. Instale em https://www.python.org/downloads/ e marque "Add python.exe to PATH".
  pause
  exit /b 1
)
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt -r requirements-build.txt
if errorlevel 1 goto :erro

echo.
echo === 1/2 Gerando o programa (PyInstaller) ===
pyinstaller --noconfirm --clean padbox.spec
if errorlevel 1 goto :erro

echo.
echo === 2/2 Gerando o instalador (Inno Setup) ===
set "ISCC="
for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe") do if exist %%P set "ISCC=%%~P"
if not defined ISCC (
  echo Inno Setup nao encontrado. Instalando pelo winget...
  winget install --id JRSoftware.InnoSetup -e --silent --accept-package-agreements --accept-source-agreements
  for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe") do if exist %%P set "ISCC=%%~P"
)
if not defined ISCC (
  echo Nao consegui achar o Inno Setup. Instale em https://jrsoftware.org/isdl.php e rode este arquivo de novo.
  pause
  exit /b 1
)
"%ISCC%" installer\padbox.iss
if errorlevel 1 goto :erro

echo.
echo Pronto! O instalador esta em: %~dp0dist\PadBox-Setup-1.0.0.exe
explorer /select,"%~dp0dist\PadBox-Setup-1.0.0.exe"
pause
exit /b 0

:erro
echo.
echo Algo deu errado. Leia as mensagens acima.
pause
exit /b 1
