@echo off
setlocal
cd /d "%~dp0"

rem Preferir o launcher do Python no Windows, mas aceitar instalacoes sem py.exe.
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul
    if not errorlevel 1 (
        py -3 "HUB\bootstrap.py" %*
        goto finished
    )
)
where python >nul 2>nul
if not errorlevel 1 (
    python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul
    if not errorlevel 1 (
        python "HUB\bootstrap.py" %*
        goto finished
    )
)
echo Python 3.11 ou mais recente nao foi encontrado.
echo Instale o Python em https://www.python.org/downloads/windows/
echo Durante a instalacao, marque "Add python.exe to PATH" e abra este arquivo novamente.
goto failed

:finished
if errorlevel 1 goto failed
exit /b 0

:failed
echo.
echo Nao foi possivel iniciar o MID Launcher. Confira o erro acima e tente novamente.
pause
exit /b 1
