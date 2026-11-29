#Requires -Version 5.1
<#
.SYNOPSIS
    YoloPest 单命令构建脚本：clean -> compile -> test -> package。

.DESCRIPTION
    - 任一阶段失败立即中止，输出可读错误并以非 0 退出码结束。
    - 记录每个阶段耗时、总耗时，汇总写入 evidence/build/build-run.json。
    - 默认使用 YOLOPEST_PYTHON（或 D:\anaconda\envs\yolov12\python.exe）与 D:\nodejs\npm.cmd。
    - compile 阶段执行 python -m compileall 与标准 `npm run build`（不做任何降级/绕过）。
    - package 阶段生成 dist/yolopest-<VERSION>.zip，排除 node_modules/.venv/.conda/
      model_weights/.git/evidence 等大目录，以及 .env 等敏感文件。

.EXAMPLE
    .\scripts\build.ps1
    一次性执行 clean -> compile -> test -> package。

.EXAMPLE
    .\scripts\build.ps1 -Stage test
    只运行测试阶段（用于诊断；最终构建必须不带 -Stage 参数）。
#>
[CmdletBinding()]
param(
    [ValidateSet('all', 'clean', 'compile', 'test', 'package')]
    [string]$Stage = 'all',

    [string]$PythonPath = '',

    [string]$NpmPath = '',

    [string]$Version = '',

    [string]$LogDir = '',

    [string]$ReportPath = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$RepoRoot = Split-Path -Parent $PSScriptRoot
if (-not $PythonPath) {
    if ($env:YOLOPEST_PYTHON) { $PythonPath = $env:YOLOPEST_PYTHON } else { $PythonPath = 'D:\anaconda\envs\yolov12\python.exe' }
}
if (-not $NpmPath) {
    if ($env:YOLOPEST_NPM) { $NpmPath = $env:YOLOPEST_NPM } else { $NpmPath = 'D:\nodejs\npm.cmd' }
}
$VersionFile = Join-Path $RepoRoot 'VERSION'
if (-not $Version) {
    if (-not (Test-Path $VersionFile)) { throw "缺少版本文件：$VersionFile" }
    $Version = (Get-Content -LiteralPath $VersionFile -Raw).Trim()
}
if ($Version -notmatch '^\d+\.\d+\.\d+$') { throw "VERSION 格式非法（应为 X.Y.Z）：$Version" }
if (-not $LogDir) { $LogDir = Join-Path $RepoRoot 'evidence\build\logs' }
if (-not $ReportPath) { $ReportPath = Join-Path $RepoRoot 'evidence\build\build-run.json' }

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$LogFile = Join-Path $LogDir "build-$Stamp.log"
$PackageDir = Join-Path $RepoRoot 'dist'

$script:StageResults = @()
$script:CurrentStage = ''
$script:CurrentStageWatch = $null
$script:Artifact = $null
$script:TotalWatch = [System.Diagnostics.Stopwatch]::StartNew()

function Write-Log {
    param([string]$Message)
    $line = '[{0}] {1}' -f (Get-Date -Format 'HH:mm:ss'), $Message
    Write-Host $line
    Add-Content -LiteralPath $LogFile -Value $line -Encoding UTF8
}

function Save-BuildReport {
    param(
        [string]$Status,
        [string]$FailedStage = '',
        [string]$ErrorMessage = ''
    )
    $payload = [ordered]@{
        timestamp     = (Get-Date).ToString('o')
        version       = $Version
        python        = $PythonPath
        npm           = $NpmPath
        logFile       = $LogFile
        status        = $Status
        failedStage   = $FailedStage
        error         = $ErrorMessage
        totalSeconds  = [math]::Round($script:TotalWatch.Elapsed.TotalSeconds, 2)
        stages        = $script:StageResults
        artifact      = $script:Artifact
    }
    $json = $payload | ConvertTo-Json -Depth 8
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($ReportPath, $json, $utf8NoBom)
}

function Stop-BuildWithError {
    param(
        [string]$FailedStage,
        [string]$Detail
    )
    $script:TotalWatch.Stop()
    if (-not ($script:StageResults | Where-Object { $_.name -eq $FailedStage })) {
        $seconds = 0
        if ($script:CurrentStageWatch) { $seconds = [math]::Round($script:CurrentStageWatch.Elapsed.TotalSeconds, 2) }
        $script:StageResults += [pscustomobject]@{ name = $FailedStage; status = 'failed'; seconds = $seconds }
    }
    Write-Host ''
    Write-Host "[FAIL] 阶段 '$FailedStage' 失败：$Detail" -ForegroundColor Red
    Write-Host "       完整日志：$LogFile"
    Write-Log "[FAIL] 阶段 '$FailedStage' 失败：$Detail"
    Save-BuildReport -Status 'failed' -FailedStage $FailedStage -ErrorMessage $Detail
    exit 1
}

function Invoke-NativeStep {
    param(
        [string]$Name,
        [string]$File,
        [string[]]$Arguments,
        [string]$WorkingDirectory
    )
    if (-not (Test-Path -LiteralPath $File)) {
        $stageName = if ($script:CurrentStage) { $script:CurrentStage } else { $Name }
        Stop-BuildWithError -FailedStage $stageName -Detail "可执行文件不存在：$File"
    }
    if (-not (Test-Path -LiteralPath $WorkingDirectory)) {
        $stageName = if ($script:CurrentStage) { $script:CurrentStage } else { $Name }
        Stop-BuildWithError -FailedStage $stageName -Detail "工作目录不存在：$WorkingDirectory"
    }
    Write-Log "运行：$File $($Arguments -join ' ')  (cwd=$WorkingDirectory)"
    $tempOut = Join-Path $LogDir "step-$Stamp-$Name.out"
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'SilentlyContinue'
    Push-Location -LiteralPath $WorkingDirectory
    try {
        & $File @Arguments *> $tempOut
        $code = $LASTEXITCODE
    }
    finally {
        Pop-Location
        $ErrorActionPreference = $previous
    }
    if (Test-Path -LiteralPath $tempOut) {
        Get-Content -LiteralPath $tempOut | ForEach-Object {
            Write-Host $_
            Add-Content -LiteralPath $LogFile -Value $_ -Encoding UTF8
        }
    }
    $tail = @()
    if (Test-Path -LiteralPath $tempOut) {
        $tail = @(Get-Content -LiteralPath $tempOut -Tail 20)
        Remove-Item -LiteralPath $tempOut -Force -ErrorAction SilentlyContinue
    }
    return [pscustomobject]@{ ExitCode = $code; Tail = $tail }
}

function Invoke-Stage {
    param([string]$Name, [scriptblock]$Body)
    Write-Host ''
    Write-Host "===== 阶段：$Name =====" -ForegroundColor Cyan
    Write-Log "===== 阶段开始：$Name ====="
    $watch = [System.Diagnostics.Stopwatch]::StartNew()
    $script:CurrentStage = $Name
    $script:CurrentStageWatch = $watch
    try {
        & $Body
    }
    catch {
        $watch.Stop()
        Stop-BuildWithError -FailedStage $Name -Detail $_.Exception.Message
    }
    $watch.Stop()
    $seconds = [math]::Round($watch.Elapsed.TotalSeconds, 2)
    $script:StageResults += [pscustomobject]@{ name = $Name; status = 'passed'; seconds = $seconds }
    $script:CurrentStage = ''
    $script:CurrentStageWatch = $null
    Write-Host "[OK] 阶段 '$Name' 完成，耗时 ${seconds}s" -ForegroundColor Green
    Write-Log "[OK] 阶段 '$Name' 完成，耗时 ${seconds}s"
}

function Invoke-CleanStage {
    $targets = @(
        (Join-Path $RepoRoot 'dist'),
        (Join-Path $RepoRoot 'frontend\dist')
    )
    foreach ($target in $targets) {
        if (Test-Path -LiteralPath $target) {
            Write-Log "删除：$target"
            Remove-Item -LiteralPath $target -Recurse -Force
        }
        else {
            Write-Log "跳过（不存在）：$target"
        }
    }
    $backendDir = Join-Path $RepoRoot 'backend'
    if (Test-Path -LiteralPath $backendDir) {
        $cacheDirs = @(Get-ChildItem -LiteralPath $backendDir -Recurse -Directory -Filter '__pycache__' -ErrorAction SilentlyContinue)
        foreach ($cache in $cacheDirs) {
            Remove-Item -LiteralPath $cache.FullName -Recurse -Force -ErrorAction SilentlyContinue
        }
        Write-Log "已清理 backend 下 __pycache__：$($cacheDirs.Count) 个"
    }
}

function Invoke-CompileStage {
    $compileTargets = @(
        'backend/app',
        'backend/tests',
        'backend/main.py',
        'backend/create_tables.py',
        'backend/scripts'
    ) | ForEach-Object { Join-Path $RepoRoot $_ } | Where-Object { Test-Path -LiteralPath $_ }
    if ($compileTargets.Count -eq 0) {
        Stop-BuildWithError -FailedStage 'compile' -Detail '未找到任何可编译的 Python 目标'
    }
    $pyArgs = @('-m', 'compileall', '-q') + $compileTargets
    $pyResult = Invoke-NativeStep -Name 'compileall' -File $PythonPath -Arguments $pyArgs -WorkingDirectory $RepoRoot
    if ($pyResult.ExitCode -ne 0) {
        Stop-BuildWithError -FailedStage 'compile' -Detail "python -m compileall 失败（退出码 $($pyResult.ExitCode)），请按上面语法错误修复"
    }

    $frontendDir = Join-Path $RepoRoot 'frontend'
    if (-not (Test-Path -LiteralPath (Join-Path $frontendDir 'node_modules'))) {
        Stop-BuildWithError -FailedStage 'compile' -Detail 'frontend/node_modules 不存在，请先在 frontend 执行 npm ci（禁止随意升级依赖）'
    }
    $npmResult = Invoke-NativeStep -Name 'npm-build' -File $NpmPath -Arguments @('run', 'build') -WorkingDirectory $frontendDir
    if ($npmResult.ExitCode -ne 0) {
        $detail = "npm run build 失败（退出码 $($npmResult.ExitCode)）。请查看上方 tsc/eslint 错误；若是 esbuild 临时文件 'Access is denied'，见 docs/BUILD.md 已知问题（不得用降级参数冒充最终构建）。"
        Stop-BuildWithError -FailedStage 'compile' -Detail $detail
    }
}

function Invoke-TestStage {
    $backendDir = Join-Path $RepoRoot 'backend'
    if (-not (Test-Path -LiteralPath (Join-Path $backendDir 'tests'))) {
        Stop-BuildWithError -FailedStage 'test' -Detail 'backend/tests 不存在'
    }
    $testResult = Invoke-NativeStep -Name 'pytest' -File $PythonPath -Arguments @('-m', 'pytest', 'tests', '-q') -WorkingDirectory $backendDir
    if ($testResult.ExitCode -ne 0) {
        $detail = "后端测试失败（退出码 $($testResult.ExitCode)）。最后输出：`n$($testResult.Tail -join "`n")"
        Stop-BuildWithError -FailedStage 'test' -Detail $detail
    }
}

function Invoke-PackageStage {
    Add-Type -AssemblyName System.IO.Compression | Out-Null
    Add-Type -AssemblyName System.IO.Compression.FileSystem | Out-Null
    $frontendDist = Join-Path $RepoRoot 'frontend\dist'
    if (-not (Test-Path -LiteralPath $frontendDist)) {
        Stop-BuildWithError -FailedStage 'package' -Detail 'frontend/dist 不存在：请先执行 compile 阶段生成前端产物'
    }
    if (-not (Test-Path -LiteralPath $PackageDir)) {
        New-Item -ItemType Directory -Force -Path $PackageDir | Out-Null
    }
    $zipPath = Join-Path $PackageDir ("yolopest-{0}.zip" -f $Version)
    if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath -Force }

    $manifestPath = Join-Path $PackageDir 'BUILD-INFO.txt'
    $manifest = @(
        "YoloPest build package",
        "version: $Version",
        "built_at: $((Get-Date).ToString('o'))",
        "built_by: scripts/build.ps1",
        "log: $LogFile"
    ) -join [Environment]::NewLine
    [System.IO.File]::WriteAllText($manifestPath, $manifest, (New-Object System.Text.UTF8Encoding($false)))

    $excludeDirNames = @('.git', 'node_modules', '.venv', '.conda', '__pycache__', '.pytest_cache', '.mypy_cache', '.ruff_cache', '.tmp-esbuild', 'model_weights', 'evidence', 'htmlcov')
    $excludeRelFiles = @('.env', 'backend\.env.development', 'backend\.coverage', 'backend\coverage.xml', 'backend\coverage.json', '.coverage')
    # 运行期测试/上传产物：处置照片由工单 API 测试生成，不得进入发布包
    $excludeRelPrefixes = @('backend\app\static\disposal\')

    $files = @(Get-ChildItem -LiteralPath $RepoRoot -Recurse -File -Force | Where-Object {
        $rel = $_.FullName.Substring($RepoRoot.Length + 1)
        $parts = $rel -split '\\'
        if ($parts[0] -eq 'dist') { return $false }
        if ($_.FullName -eq $LogFile) { return $false }
        if ($excludeRelFiles -contains $rel) { return $false }
        foreach ($prefix in $excludeRelPrefixes) {
            if ($rel.StartsWith($prefix, [System.StringComparison]::OrdinalIgnoreCase)) { return $false }
        }
        foreach ($part in $parts) {
            if ($excludeDirNames -contains $part) { return $false }
        }
        if ($_.Extension -eq '.pyc') { return $false }
        return $true
    })
    Write-Log "打包文件数（不含排除项）：$($files.Count)"

    $zip = [System.IO.Compression.ZipFile]::Open($zipPath, [System.IO.Compression.ZipArchiveMode]::Create)
    try {
        foreach ($file in $files) {
            $rel = $file.FullName.Substring($RepoRoot.Length + 1) -replace '\\', '/'
            [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $file.FullName, $rel, [System.IO.Compression.CompressionLevel]::Optimal)
        }
        [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $manifestPath, 'BUILD-INFO.txt', [System.IO.Compression.CompressionLevel]::Optimal)
    }
    finally {
        $zip.Dispose()
    }

    $zipItem = Get-Item -LiteralPath $zipPath
    $hash = (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash
    $script:Artifact = [ordered]@{
        path        = $zipPath
        bytes       = $zipItem.Length
        files       = $files.Count + 1
        sha256      = $hash
    }
    Remove-Item -LiteralPath $manifestPath -Force -ErrorAction SilentlyContinue
    Write-Log ("产物：{0}（{1:N1} MB，{2} 个文件，SHA256={3}）" -f $zipPath, ($zipItem.Length / 1MB), ($files.Count + 1), $hash)
}

try {
    Write-Log "YoloPest 构建开始：version=$Version stage=$Stage"
    Write-Log "仓库根目录：$RepoRoot"
    Write-Log "Python：$PythonPath"
    Write-Log "npm：$NpmPath"

    $stages = @()
    if ($Stage -eq 'all') { $stages = @('clean', 'compile', 'test', 'package') } else { $stages = @($Stage) }

    foreach ($current in $stages) {
        switch ($current) {
            'clean' { Invoke-Stage -Name 'clean' -Body { Invoke-CleanStage } }
            'compile' { Invoke-Stage -Name 'compile' -Body { Invoke-CompileStage } }
            'test' { Invoke-Stage -Name 'test' -Body { Invoke-TestStage } }
            'package' { Invoke-Stage -Name 'package' -Body { Invoke-PackageStage } }
        }
    }

    $script:TotalWatch.Stop()
    $total = [math]::Round($script:TotalWatch.Elapsed.TotalSeconds, 2)
    Write-Host ''
    Write-Host "===== 构建成功（version=$Version，总耗时 ${total}s）=====" -ForegroundColor Green
    foreach ($item in $script:StageResults) {
        Write-Host ("  {0,-8} {1,7}s  {2}" -f $item.name, $item.seconds, $item.status)
    }
    if ($script:Artifact) {
        Write-Host ("  产物：{0}（{1:N1} MB）" -f $script:Artifact.path, ($script:Artifact.bytes / 1MB))
    }
    Save-BuildReport -Status 'passed'
    exit 0
}
catch {
    $script:TotalWatch.Stop()
    Write-Host "[FAIL] 未捕获异常：$($_.Exception.Message)" -ForegroundColor Red
    Write-Log "[FAIL] 未捕获异常：$($_.Exception.Message)"
    Save-BuildReport -Status 'failed' -FailedStage 'unknown' -ErrorMessage $_.Exception.Message
    exit 1
}
