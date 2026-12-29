# 《面向考公考研群体的压力画像与心理预警系统》绿色免安装版一键打包脚本
# 执行方式：在项目根目录运行 powershell -ExecutionPolicy Bypass -File .\build_client.ps1

$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$FrontendDir = Join-Path $RootDir "frontend"
$BackendDir = Join-Path $RootDir "backend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$ReleaseRoot = Join-Path $RootDir "dist_release"
$AppName = "心晴备考守护"
$TargetAppDir = Join-Path $ReleaseRoot $AppName
$ZipPath = Join-Path $ReleaseRoot "${AppName}_绿色免安装版.zip"

Write-Host "=====================================================" -ForegroundColor Cyan
Write-Host " 开始构建绿色免安装分发包：$AppName" -ForegroundColor Cyan
Write-Host "=====================================================" -ForegroundColor Cyan

if (-not (Test-Path $VenvPython)) {
    throw "未找到后端虚拟环境：$VenvPython，请先完成虚拟环境创建与依赖安装。"
}

# 1. 构建前端 Vue 生产产物
Write-Host "`n[1/5] 构建前端 Vue 3 + Vite 静态产物..." -ForegroundColor Green
Push-Location $FrontendDir
try {
    & npm.cmd run build
    if ($LASTEXITCODE -ne 0) { throw "前端打包失败（ExitCode=$LASTEXITCODE）" }
} finally {
    Pop-Location
}

# 2. 检查内置种子数据
$SeedJson = Join-Path $BackendDir "app\data\seed_data.json"
if (-not (Test-Path $SeedJson)) {
    Write-Host "`n[2/5] 正在从本地 MySQL 导出最新演示种子数据..." -ForegroundColor Green
    & $VenvPython (Join-Path $BackendDir "scripts\export_seed_from_mysql.py")
    if ($LASTEXITCODE -ne 0) { throw "种子数据导出失败" }
} else {
    Write-Host "`n[2/5] 已检测到内置种子数据：$SeedJson" -ForegroundColor Green
}

# 3. 清理旧产物并执行 PyInstaller 打包
Write-Host "`n[3/5] 使用 PyInstaller 打包 FastAPI + Vue 静态托管为绿色单目录程序..." -ForegroundColor Green
if (Test-Path $ReleaseRoot) {
    Remove-Item -Path $ReleaseRoot -Recurse -Force
}
New-Item -ItemType Directory -Path $ReleaseRoot -Force | Out-Null

$BuildWorkDir = Join-Path $BackendDir "build_pyinstaller"
if (Test-Path $BuildWorkDir) {
    Remove-Item -Path $BuildWorkDir -Recurse -Force
}

$FrontendDist = Join-Path $FrontendDir "dist"

Push-Location $BackendDir
try {
    $pyArgs = @(
        "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--console",
        "--name", $AppName,
        "--distpath", $ReleaseRoot,
        "--workpath", $BuildWorkDir,
        "--specpath", $BuildWorkDir,
        "--add-data", "${FrontendDist};frontend_dist",
        "--add-data", "${SeedJson};app/data",
        "--hidden-import", "aiosqlite",
        "--hidden-import", "sqlite3",
        "--hidden-import", "sqlalchemy.dialects.sqlite",
        "--hidden-import", "sqlalchemy.dialects.sqlite.aiosqlite",
        "--hidden-import", "sqlalchemy.dialects.mysql",
        "--hidden-import", "sqlalchemy.dialects.mysql.aiomysql",
        "--hidden-import", "aiomysql",
        "--hidden-import", "pymysql",
        "--hidden-import", "uvicorn.logging",
        "--hidden-import", "uvicorn.loops",
        "--hidden-import", "uvicorn.loops.auto",
        "--hidden-import", "uvicorn.protocols",
        "--hidden-import", "uvicorn.protocols.http",
        "--hidden-import", "uvicorn.protocols.http.auto",
        "--hidden-import", "uvicorn.protocols.http.h11_impl",
        "--hidden-import", "uvicorn.protocols.websockets",
        "--hidden-import", "uvicorn.protocols.websockets.auto",
        "--hidden-import", "uvicorn.lifespan",
        "--hidden-import", "uvicorn.lifespan.on",
        "--hidden-import", "bcrypt",
        "--hidden-import", "jwt",
        "--hidden-import", "multipart",
        "--hidden-import", "python_multipart",
        "--hidden-import", "pydantic_settings",
        "launcher.py"
    )
    & $VenvPython @pyArgs
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller 打包失败（ExitCode=$LASTEXITCODE）" }
} finally {
    Pop-Location
}

# 4. 写入简洁启动 bat 与双击使用说明
Write-Host "`n[4/5] 生成「启动系统.bat」并拷贝《双击使用说明.txt》..." -ForegroundColor Green
$GuideSrc = Join-Path $BackendDir "packaging\双击使用说明.txt"
Copy-Item -Path $GuideSrc -Destination (Join-Path $TargetAppDir "双击使用说明.txt") -Force

$BatContent = "@echo off`r`nchcp 65001 >nul`r`ncd /d `"%~dp0`"`r`nstart `"`" `"%~dp0${AppName}.exe`"`r`n"
[System.IO.File]::WriteAllText((Join-Path $TargetAppDir "启动系统.bat"), $BatContent, (New-Object System.Text.UTF8Encoding($false)))

# 5. 自动压缩成可微信/网盘直接发送的 .zip 分发包
Write-Host "`n[5/5] 正在压缩生成绿色免安装 ZIP 分发包..." -ForegroundColor Green
Compress-Archive -Path $TargetAppDir -DestinationPath $ZipPath -Force

$ZipSizeMB = [Math]::Round((Get-Item $ZipPath).Length / 1MB, 1)
Write-Host "`n=====================================================" -ForegroundColor Cyan
Write-Host " 打包完成！" -ForegroundColor Green
Write-Host " 绿色运行目录：$TargetAppDir" -ForegroundColor Yellow
Write-Host " 可直接发送压缩包：$ZipPath（约 ${ZipSizeMB} MB）" -ForegroundColor Yellow
Write-Host "=====================================================" -ForegroundColor Cyan
