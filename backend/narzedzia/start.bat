@echo off
rem Wspolna czesc plikow uruchom.bat, nowa_baza.bat i testy.bat.
rem Szuka odpowiedniego Pythona i uruchamia narzedzia\uruchom.py
rem (ten plik robi cala reszte - opis w jego naglowku).
setlocal
cd /d "%~dp0.."

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m narzedzia.uruchom %*
    goto koniec
)

rem Pierwsze uruchomienie: szukamy Pythona 3.11 - 3.15, najpierw 3.13
for %%v in (3.13 3.12 3.14 3.11 3.15) do (
    py -%%v -c "pass" >nul 2>&1
    if not errorlevel 1 (
        echo Znaleziony Python %%v
        py -%%v -m narzedzia.uruchom %*
        goto koniec
    )
)

python -m narzedzia.uruchom %*

:koniec
echo.
pause
endlocal
