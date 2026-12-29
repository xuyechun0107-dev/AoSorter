@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
  py -3.12 -m venv .venv || exit /b 1
)
if /i "%~1"=="--prepared" goto ready
"%PY%" -m pip install -r requirements-windows.txt || exit /b 1
"%PY%" -m pip check || exit /b 1
:ready
if exist dist\AoSorter exit /b 2
set "PYTHONPATH=%CD%\src"
"%PY%" -c "import sys,platform; assert platform.machine()=='AMD64' and sys.maxsize>2**32 and sys.version_info[:2]==(3,12)" || exit /b 1
"%PY%" -m unittest discover -s tests -v || exit /b 1
"%PY%" windows_resources.py || exit /b 1
"%PY%" build_driver.py || exit /b 1
"%PY%" -m PyInstaller --paths build --add-binary "build/PhoneDriver.exe:." --hidden-import driver_digest --noupx --windowed --onedir --name AoSorter --icon "build\AoSorter.ico" --version-file "build\AoSorter.version" --add-data "src/ui:ui" --add-data "src/VERSION:." --hidden-import pymobiledevice3.osu.win_util --exclude-module frequency --exclude-module playwright --exclude-module IPython --hidden-import main src/win_start.py || exit /b 1
"%PY%" make_setup.py || exit /b 1
