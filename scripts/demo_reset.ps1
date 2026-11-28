<#
.SYNOPSIS
Restores tracked Souk Express files and archives prior demo audit runs.
.DESCRIPTION
Run in a disposable recording checkout. The script leaves untracked files and
the index intact. Matching run folders move under preaudit-out/.demo-archive/.
.PARAMETER KeepRun
Run IDs to keep in the active output folder, such as an offline demo fallback.
#>
[CmdletBinding(SupportsShouldProcess)]
param([string[]] $KeepRun = @())

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$relativeTarget = 'targets/souk-express'

git -C $root ls-files --error-unmatch -- $relativeTarget | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "No tracked Souk Express files found in $root."
}

git -C $root diff --cached --quiet -- $relativeTarget
if ($LASTEXITCODE -ne 0) {
    throw 'Cannot reset the demo target while it has staged changes or Git cannot read the index.'
}

if ($PSCmdlet.ShouldProcess($relativeTarget, 'Restore tracked files from HEAD')) {
    git -C $root restore --source=HEAD --worktree -- $relativeTarget
    if ($LASTEXITCODE -ne 0) {
        throw 'Git could not restore the Souk Express target.'
    }
}

$outputRoot = Join-Path $root 'preaudit-out'
if (-not (Test-Path -LiteralPath $outputRoot -PathType Container)) {
    return
}
if ((Get-Item -LiteralPath $outputRoot -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
    throw 'The demo output directory must be a real directory within the checkout.'
}

$archiveRoot = Join-Path $outputRoot '.demo-archive'
if ((Test-Path -LiteralPath $archiveRoot) -and
    ((Get-Item -LiteralPath $archiveRoot -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'The demo archive must be a real directory within the output folder.'
}

$demoTargets = @(
    [IO.Path]::GetFullPath((Join-Path $root $relativeTarget))
    [IO.Path]::GetFullPath((Join-Path $root 'targets/souk-express-hardened'))
)
$batch = Join-Path $archiveRoot ([guid]::NewGuid().ToString())

foreach ($run in Get-ChildItem -LiteralPath $outputRoot -Directory) {
    if ($run.Name -in $KeepRun -or
        $run.Name -cnotmatch '^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}_souk-express(-hardened)?(-\d+)?$' -or
        ($run.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        continue
    }

    $manifestPath = Join-Path $run.FullName 'manifest.json'
    if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf) -or
        ((Get-Item -LiteralPath $manifestPath -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        continue
    }

    try {
        $manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($manifest.run_id -cne $run.Name -or -not $manifest.target_root) {
            continue
        }
        $target = $manifest.target_root
        if (-not [IO.Path]::IsPathRooted($target)) {
            $target = Join-Path $root $target
        }
        if ($demoTargets -cnotcontains [IO.Path]::GetFullPath($target)) {
            continue
        }
    } catch {
        Write-Warning "Skipping demo run with an unreadable manifest: $($run.Name)"
        continue
    }

    if ($PSCmdlet.ShouldProcess($run.FullName, "Move audit run to $batch")) {
        if (-not (Test-Path -LiteralPath $batch)) {
            New-Item -ItemType Directory -Path $batch | Out-Null
        }
        Move-Item -LiteralPath $run.FullName -Destination $batch
    }
}
