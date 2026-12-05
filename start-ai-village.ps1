#!/usr/bin/env pwsh
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RepoRoot

$PythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $PythonCmd) {
    Write-Error "Python 3.11+ was not found in PATH. Install Python 3.11+ and retry."
    exit 1
}

& $PythonCmd.Source -m api.launcher @args
exit $LASTEXITCODE
