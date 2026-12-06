@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>nul || goto missing
for %%V in (3.12 3.13 3.11) do (
    py -%%V -c "import sys,struct;sys.exit(struct.calcsize('P') != 8)" >nul 2>nul
    if not errorlevel 1 (
        py -%%V -m venv .venv
        if errorlevel 1 goto fail
        goto install
    )
)
:missing
echo Install 64-bit Python 3.12 or 3.13 with the Windows py launcher, then retry.
pause
exit /b 1
:install
".venv\Scripts\python.exe" -m pip install --upgrade pip || goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
".venv\Scripts\python.exe" scripts\restore_model.py || goto fail
".venv\Scripts\python.exe" manage.py model-check || goto fail
".venv\Scripts\python.exe" -m unittest discover -s tests -v || goto fail
".venv\Scripts\python.exe" manage.py demo || goto fail
echo Save the displayed passwords. Start the app with run_windows.bat.
pause
exit /b 0
:fail
echo Setup stopped. See the error above and README.md.
pause
exit /b 1
