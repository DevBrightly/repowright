#Requires -Version 5.1
<#
.SYNOPSIS
    Install RepoWright on Windows.

.DESCRIPTION
    Adds uv when it is missing, then installs RepoWright in an isolated
    environment with `uv tool install`. No administrator rights are needed.

.EXAMPLE
    irm https://raw.githubusercontent.com/DevBrightly/repowright/main/install.ps1 | iex

.EXAMPLE
    irm https://raw.githubusercontent.com/DevBrightly/repowright/main/install.ps1 -OutFile install.ps1
    .\install.ps1 -DryRun

.NOTES
    Environment:
      REPOWRIGHT_VERSION  install a specific version from PyPI
      REPOWRIGHT_FROM     install from a local path or Git URL instead
#>

[CmdletBinding()]
param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

function Write-Step {
    param([string]$Message)
    Write-Host $Message
}

function Stop-Install {
    param([string]$Message)
    Write-Error $Message
    exit 1
}

$From = $env:REPOWRIGHT_FROM
$Version = $env:REPOWRIGHT_VERSION

Write-Step "Installing RepoWright on Windows."

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Warning "Git was not found. RepoWright needs Git to save and send your work."
    Write-Step "  Install Git first: https://git-scm.com/download/win"
    Write-Step ""
}

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Step "uv is not installed. Installing it now..."
    if ($DryRun) {
        Write-Step "  would run: irm https://astral.sh/uv/install.ps1 | iex"
    }
    else {
        Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
        $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
    }
}

if (-not $DryRun -and -not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Stop-Install "uv is still not on PATH. Open a new terminal and run this installer again."
}

if ($From) {
    $Target = $From
}
elseif ($Version) {
    $Target = "repowright==$Version"
}
else {
    $Target = "repowright"
}

Write-Step "Installing $Target with uv..."
if ($DryRun) {
    Write-Step "  would run: uv tool install --force $Target"
}
else {
    & uv tool install --force $Target
    if ($LASTEXITCODE -ne 0) {
        if (-not $From -and -not $Version) {
            Write-Warning "The PyPI install failed. Trying the GitHub repository instead."
            & uv tool install --force "git+https://github.com/DevBrightly/repowright.git"
            if ($LASTEXITCODE -ne 0) {
                Stop-Install "uv could not install RepoWright."
            }
        }
        else {
            Stop-Install "uv could not install RepoWright."
        }
    }
}

$toolBin = Join-Path $env:USERPROFILE ".local\bin"
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($userPath -notlike "*$toolBin*") {
    Write-Step ""
    Write-Step "Add RepoWright to your PATH for new terminals:"
    Write-Step "  $toolBin"
    Write-Step "The uv installer usually adds this for you."
}

Write-Step ""
Write-Step "RepoWright is installed."
Write-Step ""
Write-Step "Next steps:"
Write-Step "  rw doctor    check Git, GitHub CLI, and your project folders"
Write-Step "  rw           see your projects and choose what to do"
Write-Step ""
Write-Step "Optional: jump to a project with:"
Write-Step "  Set-Location (rw path PROJECT)"
