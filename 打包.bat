@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo  一键打包 piracy-monitor (英文产物名)
echo ============================================
echo.

REM ---------- 1. 用英文 spec 打包 ----------
echo [1/4] 开始 PyInstaller 打包（英文名，约需 1-3 分钟）...
python -m PyInstaller --clean --noconfirm piracy-monitor.spec
if errorlevel 1 (
    echo [错误] PyInstaller 打包失败，请查看上方日志。
    pause
    exit /b 1
)
echo [1/4] 打包完成。
echo.

REM ---------- 2. 复制说明文档进产物目录 ----------
echo [2/4] 复制说明文档到产物目录...
set "OUTDIR=dist\piracy-monitor"
set "README_CN=说明【不要把exe移到外面打开，会生出很多文件！！】.txt"
set "README_EN=README.txt"

if exist "%README_CN%" (
    copy /Y "%README_CN%" "%OUTDIR%\%README_CN%" >nul
) else (
    echo [警告] 未找到中文说明文档，跳过。
)
if exist "%README_EN%" (
    copy /Y "%README_EN%" "%OUTDIR%\%README_EN%" >nul
) else (
    echo [警告] 未找到 README.txt，跳过。
)
echo [2/4] 说明文档处理完成。
echo.

REM ---------- 3. 压缩成 rar（英文文件名） ----------
echo [3/4] 压缩 dist\piracy-monitor 为 piracy-monitor.rar ...
set "RAREXE=D:\Program Files\WinRAR\Rar.exe"
if exist "%RAREXE%" (
    if exist "dist\piracy-monitor.rar" del /q "dist\piracy-monitor.rar"
    "%RAREXE%" a -r -ep1 -y "dist\piracy-monitor.rar" "dist\piracy-monitor\*" >nul
    if errorlevel 1 (
        echo [警告] rar 压缩失败，请检查 WinRAR 路径。
    ) else (
        echo [3/4] 已生成 dist\piracy-monitor.rar
    )
) else (
    echo [警告] 未找到 WinRAR，跳过 rar 压缩。
)
echo.

REM ---------- 4. 完成 ----------
echo [4/4] 全部完成！
echo.
echo 产物目录: dist\piracy-monitor\
echo 压缩包  : dist\piracy-monitor.rar
echo.
echo 提示: 分发请发 rar 压缩包；运行请保持整个文件夹，勿把 exe 移出文件夹。
echo.
pause
endlocal
