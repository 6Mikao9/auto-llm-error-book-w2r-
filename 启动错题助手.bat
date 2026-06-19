@echo off
chcp 65001 >nul 2>&1
REM AI 错题整理助手 启动脚本（Windows）
REM 双击即可启动 GUI，无需手动打开命令行

cd /d "%~dp0"

REM 优先使用虚拟环境的 Python
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m wrong2right.cli gui
) else (
    echo [错误] 未找到虚拟环境 .venv，请先运行: python -m venv .venv ^&^& pip install -e .
    pause
    exit /b 1
)

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [程序已退出，返回码 %ERRORLEVEL%]
    pause
)
