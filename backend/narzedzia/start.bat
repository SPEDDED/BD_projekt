@echo off
setlocal
cd /d "%~dp0.."

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m narzedzia.uruchom %*
    goto koniec
)

for %%v in (3.13 3.12 3.14 3.11 3.15) do (
    py -%%v -c "pass" >nul 2>&1
    if not errorlevel 1 (
        py -%%v -m narzedzia.uruchom %*
        goto koniec
    )
)

python -m narzedzia.uruchom %*

:koniec
echo.
pause
endlocal
