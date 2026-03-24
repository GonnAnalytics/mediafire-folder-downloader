@echo off
chcp 65001 >nul
title MediaFire Downloader - Instalador

echo.
echo  ============================================
echo    MEDIAFIRE FOLDER DOWNLOADER - INSTALADOR
echo  ============================================
echo.

py --version >nul 2>&1
if %errorlevel% == 0 goto found_py

python --version >nul 2>&1
if %errorlevel% == 0 goto found_python

echo  [!] Python no esta instalado.
echo      Se abrira la pagina de descarga en tu navegador.
echo      Instala marcando Add python.exe to PATH y volvé a ejecutar.
echo.
start https://www.python.org/downloads/
pause
exit /b 1

:found_py
set PYCMD=py
goto install

:found_python
set PYCMD=python
goto install

:install
echo  [1/3] Python encontrado. OK
echo.
echo  [2/3] Instalando dependencias (requests, beautifulsoup4)...
%PYCMD% -m pip install requests beautifulsoup4 --quiet --disable-pip-version-check
if %errorlevel% neq 0 (
    echo  [!] Error al instalar. Revisa tu conexion a internet.
    pause
    exit /b 1
)
echo        OK

echo.
echo  [3/3] Iniciando el programa...
echo  ============================================
echo.
%PYCMD% %~dp0mediafire_downloader_gui.py

if %errorlevel% neq 0 (
    echo.
    echo  [!] El programa cerro con un error.
    pause
)
