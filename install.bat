@echo off
REM Windows 더블클릭/터미널 실행용 런처. py 런처가 있으면 우선 사용한다.
setlocal
where py >nul 2>nul
if %errorlevel%==0 (
    py "%~dp0install.py" %*
) else (
    python "%~dp0install.py" %*
)
echo.
pause
