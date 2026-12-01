@echo off
chcp 65001 >nul
rem assist-keep 一键脚本（Windows）
rem 用法：run.cmd            → 检查环境
rem       run.cmd install    → 注入一次
setlocal
set "HERE=%~dp0"
set "PY=python"

where python >nul 2>nul || (
  echo [!] 没有找到 python，请先安装 Python 3.8+ 并勾选 Add to PATH
  pause
  exit /b 2
)

rem 优先用已装好 frida 的解释器（如果存在）
if exist "%USERPROFILE%\frida-env\Scripts\python.exe" set "PY=%USERPROFILE%\frida-env\Scripts\python.exe"

"%PY%" -c "import frida" >nul 2>nul || (
  echo [*] 安装依赖 frida ...
  "%PY%" -m pip install -r "%HERE%requirements.txt"
)

if "%~1"=="" (
  "%PY%" -m assist_keep doctor
) else (
  "%PY%" -m assist_keep %*
)
pause
