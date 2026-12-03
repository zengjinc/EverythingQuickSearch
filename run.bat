@echo off
title Everything Quick Search
cd /d "%~dp0"

echo [1/2] Checking Python dependencies...
python -m pip install -q -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

echo [2/2] Starting application...
start "" python main.py
