@echo off
title Everything Portable EXE Builder
cd /d "%~dp0"

echo [1/3] Checking PyInstaller dependencies...
python -m pip install -q pyinstaller -i https://pypi.tuna.tsinghua.edu.cn/simple

echo [2/3] Building portable single-file executable...
pyinstaller --noconsole --onefile --clean --name="EverythingQuickSearch" --icon="assets/app.ico" --add-data="config.json;." --add-data="assets;assets" --add-binary="core/Everything64.dll;core" --add-binary="core/Everything32.dll;core" main.py

if %ERRORLEVEL% equ 0 (
    echo.
    echo [3/3] Build succeeded! Executable located at: dist\EverythingQuickSearch.exe
) else (
    echo.
    echo [ERROR] Build failed, please check errors above.
)
pause
