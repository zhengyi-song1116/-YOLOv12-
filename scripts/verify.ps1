#Requires -Version 5.1
<#
.SYNOPSIS
    YoloPest 只读环境校验：检查仓库结构、工具链、敏感文件与依赖一致性。

.DESCRIPTION
    本脚本不修改任何文件（除 PowerShell 自身的只读查询），用于 CI 前置检查与交付前自检。
    全部检查通过返回 0，否则返回 1 并汇总失败项。

.EXAMPLE
    .\scripts\verify.ps1
#>
[CmdletBinding()]
param(
    [string]$PythonPath = '',
    [string]$NpmPath = '',
    [string]$NodePath = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'SilentlyContinue'

$RepoRoot = Split-Path -Parent $PSScriptRoot
if (-not $PythonPath) {
    if ($env:YOLOPEST_PYTHON) { $PythonPath = $env:YOLOPEST_PYTHON } else { $PythonPath = 'D:\anaconda\envs\yolov12\python.exe' }
}
if (-not $NpmPath) {
    if ($env:YOLOPEST_NPM) { $NpmPath = $env:YOLOPEST_NPM } else { $NpmPath = 'D:\nodejs\npm.cmd' }
}
if (-not $NodePath) { $NodePath = 'D:\nodejs\node.exe' }

$script:Checks = @()

function Add-Check {
    param(
        [string]$Name,
        [bool]$Passed,
        [string]$Detail = ''
    )
    $script:Checks += [pscustomobject]@{ Name = $Name; Passed = $Passed; Detail = $Detail }
    if ($Passed) {
        Write-Host ("[PASS] {0}" -f $Name) -ForegroundColor Green
    }
    else {
        Write-Host ("[FAIL] {0}  {1}" -f $Name, $Detail) -ForegroundColor Red
    }
}

function Test-FileExists {
    param([string]$RelativePath)
    $full = Join-Path $RepoRoot $RelativePath
    Add-Check -Name "文件存在：$RelativePath" -Passed (Test-Path -LiteralPath $full) -Detail $full
}

Write-Host "===== YoloPest 只读校验 =====" -ForegroundColor Cyan
Write-Host "仓库根目录：$RepoRoot"

# 1. 版本与关键文件
$version = ''
if (Test-Path -LiteralPath (Join-Path $RepoRoot 'VERSION')) {
    $version = (Get-Content -LiteralPath (Join-Path $RepoRoot 'VERSION') -Raw).Trim()
}
Add-Check -Name 'VERSION 存在且符合 X.Y.Z' -Passed ($version -match '^\d+\.\d+\.\d+$') -Detail "value=$version"

$requiredFiles = @(
    'backend/requirements.txt',
    'backend/requirements-dev.txt',
    'backend/pytest.ini',
    'backend/main.py',
    'frontend/package.json',
    'frontend/package-lock.json',
    'docs/DESIGN_CONTRACT.md',
    'docs/ENVIRONMENT.md',
    'docs/BUILD.md',
    'scripts/build.ps1',
    'scripts/verify.ps1',
    '.github/workflows/ci.yml',
    '.github/dependabot.yml',
    '.gitignore'
)
foreach ($file in $requiredFiles) { Test-FileExists -RelativePath $file }

# 2. 工具链
if (Test-Path -LiteralPath $PythonPath) {
    $pyVersion = (& $PythonPath --version 2>&1 | Out-String).Trim()
    Add-Check -Name 'Python 可执行且版本 >= 3.11' -Passed ($pyVersion -match '3\.(1[1-9]|[2-9]\d)') -Detail $pyVersion
    $modules = (& $PythonPath -c "import fastapi, sqlalchemy, pytest, pytest_asyncio, pytest_cov, openai, redis, asyncpg, httpx; print('ok')" 2>&1 | Out-String).Trim()
    Add-Check -Name '后端关键依赖可导入' -Passed ($modules -eq 'ok') -Detail $modules
}
else {
    Add-Check -Name 'Python 可执行' -Passed $false -Detail $PythonPath
}

if (Test-Path -LiteralPath $NodePath) {
    $nodeVersion = (& $NodePath --version 2>&1 | Out-String).Trim()
    Add-Check -Name 'Node.js 可执行' -Passed ($nodeVersion -match '^v\d+\.') -Detail $nodeVersion
}
else {
    Add-Check -Name 'Node.js 可执行' -Passed $false -Detail $NodePath
}

if (Test-Path -LiteralPath $NpmPath) {
    $npmVersion = (& $NpmPath --version 2>&1 | Out-String).Trim()
    Add-Check -Name 'npm 可执行' -Passed ($npmVersion -match '^\d+\.\d+\.\d+') -Detail $npmVersion
    $frontendDir = Join-Path $RepoRoot 'frontend'
    $nodeModules = Test-Path -LiteralPath (Join-Path $frontendDir 'node_modules')
    Add-Check -Name 'frontend/node_modules 已安装' -Passed $nodeModules
    if ($nodeModules) {
        Push-Location -LiteralPath $frontendDir
        try {
            $lsOutput = (& $NpmPath ls --depth=0 2>&1 | Out-String)
            $lsExit = $LASTEXITCODE
        }
        finally {
            Pop-Location
        }
        Add-Check -Name 'npm ls --depth=0 无缺失依赖' -Passed ($lsExit -eq 0) -Detail ($lsOutput.Trim() -split "`n" | Select-Object -Last 3 | Out-String).Trim()
    }
}
else {
    Add-Check -Name 'npm 可执行' -Passed $false -Detail $NpmPath
}

# 3. 敏感文件与 git 状态
Push-Location -LiteralPath $RepoRoot
try {
    $envIgnored = (& git check-ignore .env 2>&1 | Out-String).Trim()
    Add-Check -Name '.env 被 git 忽略' -Passed ($LASTEXITCODE -eq 0 -and $envIgnored -eq '.env') -Detail $envIgnored

    $envTracked = (& git ls-files --error-unmatch .env 2>&1 | Out-String).Trim()
    Add-Check -Name '.env 未被 git 跟踪' -Passed ($LASTEXITCODE -ne 0) -Detail $envTracked

    $devEnvTracked = (& git ls-files --error-unmatch backend/.env.development 2>&1 | Out-String).Trim()
    Add-Check -Name 'backend/.env.development 未被跟踪' -Passed ($LASTEXITCODE -ne 0) -Detail $devEnvTracked

    $secretHits = (& git grep -n -I -E 'sk-[A-Za-z0-9]{16,}' -- . 2>&1 | Out-String).Trim()
    $secretHitsSafe = $secretHits -replace 'sk-[A-Za-z0-9]{16,}', 'sk-***REDACTED***'
    Add-Check -Name '已跟踪文件无真实 DeepSeek Key' -Passed ($LASTEXITCODE -ne 0) -Detail $secretHitsSafe

    $large = @()
    $tracked = @(& git ls-files 2>&1)
    foreach ($rel in $tracked) {
        $full = Join-Path $RepoRoot $rel
        if (Test-Path -LiteralPath $full) {
            $len = (Get-Item -LiteralPath $full).Length
            if ($len -gt 5MB) { $large += ("{0} ({1:N1} MB)" -f $rel, ($len / 1MB)) }
        }
    }
    Add-Check -Name '无 >5MB 的已跟踪文件' -Passed ($large.Count -eq 0) -Detail ($large -join '; ')
}
finally {
    Pop-Location
}

# 4. 契约与证据结构
$contractPath = Join-Path $RepoRoot 'docs\DESIGN_CONTRACT.md'
if (Test-Path -LiteralPath $contractPath) {
    $contractText = Get-Content -LiteralPath $contractPath -Raw
    Add-Check -Name '契约文件包含 single source of truth 声明' -Passed ($contractText -match 'single source of truth') 
    $plansContract = 'D:\dsstudy\plans\DESIGN_CONTRACT.md'
    if (Test-Path -LiteralPath $plansContract) {
        $hashA = (Get-FileHash -LiteralPath $contractPath -Algorithm SHA256).Hash
        $hashB = (Get-FileHash -LiteralPath $plansContract -Algorithm SHA256).Hash
        Add-Check -Name 'docs/DESIGN_CONTRACT.md 与 plans 版本一致' -Passed ($hashA -eq $hashB) -Detail "$hashA / $hashB"
    }
}

$requiredDirs = @('evidence/build', 'evidence/test', 'evidence/deps', 'evidence/docs', 'evidence/analysis', 'evidence/debug', 'evidence/review', 'evidence/acceptance', 'evidence/ai', 'evidence/frontend', 'evidence/llm', 'evidence/video', 'evidence/env', 'report')
foreach ($dir in $requiredDirs) {
    Add-Check -Name "目录存在：$dir" -Passed (Test-Path -LiteralPath (Join-Path $RepoRoot $dir))
}

# 5. 汇总
$failed = @($script:Checks | Where-Object { -not $_.Passed })
Write-Host ''
Write-Host ("===== 校验完成：{0} 项通过，{1} 项失败 =====" -f ($script:Checks.Count - $failed.Count), $failed.Count) -ForegroundColor $(if ($failed.Count -eq 0) { 'Green' } else { 'Red' })
if ($failed.Count -gt 0) {
    foreach ($item in $failed) { Write-Host ("  - {0} {1}" -f $item.Name, $item.Detail) }
    exit 1
}
exit 0
