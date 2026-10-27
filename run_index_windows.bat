@echo off
REM One-click setup and run of the AMRIP index layer on Windows.
REM Output: outputs\index\ (factsheets, options report, CSVs) and run_log.txt
cd /d "%~dp0"
set PY=python
%PY% --version >nul 2>&1 || set PY=py
%PY% --version || (echo Python not found. Install Python 3.10+ from python.org and tick "Add to PATH". & pause & exit /b 1)
if not exist .venv %PY% -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip -q
pip install -r requirements.txt -q
echo ==== download ==== > run_log.txt
python run_index.py download >> run_log.txt 2>&1
echo ==== build ==== >> run_log.txt
python run_index.py build >> run_log.txt 2>&1
if not exist docs\samples mkdir docs\samples
copy /y outputs\index\MAVT_factsheet.pdf docs\samples\ >nul
copy /y outputs\index\XMOM_factsheet.pdf docs\samples\ >nul
copy /y outputs\index\robustness.pdf docs\samples\ >nul
copy /y outputs\index\options\options_on_indices.pdf docs\samples\ >nul
echo ==== tests ==== >> run_log.txt
python -m pytest -q >> run_log.txt 2>&1
type run_log.txt
echo.
echo Done. Tell Claude the run has finished.
pause
