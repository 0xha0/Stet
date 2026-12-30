# Installs Stet on Windows for the current user, with uv if it is missing. Run it again to update.
#
#   powershell -ExecutionPolicy ByPass -c "irm https://github.com/0xha0/Stet/releases/latest/download/install.ps1 | iex"
#
# $env:STET_PACKAGE names another package to install, as a URL.

$ErrorActionPreference = "Stop"

function Install-Stet {
    $package = $env:STET_PACKAGE
    if (-not $package) { $package = "https://github.com/0xha0/Stet/releases/latest/download/stet.tar.gz" }

    if (Get-Process stet -ErrorAction SilentlyContinue) {
        throw "Stet is running. Close its window, then run this again."
    }

    Read-Path
    if (-not (Test-Program uv)) {
        Write-Host "Installing uv ..."
        powershell -NoProfile -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
        Read-Path
        if (-not (Test-Program uv)) { throw "uv could not be installed. See https://docs.astral.sh/uv/" }
    }

    Write-Host "Installing Stet ..."
    uv tool install --force --refresh-package stet "stet @ $package"
    if ($LASTEXITCODE) { throw "Stet could not be installed." }
    uv tool update-shell
    Read-Path

    $program = Join-Path (uv tool dir --bin) "stet.exe"
    $shortcut = Join-Path ([Environment]::GetFolderPath("Programs")) "Stet.lnk"
    $link = (New-Object -ComObject WScript.Shell).CreateShortcut($shortcut)
    $link.TargetPath = $program
    $link.Arguments = "serve --open"
    $link.Description = "Review LaTeX documents together with your coding agent"
    $link.Save()

    Write-Host ""
    if (-not (Test-Program latexmk)) {
        Write-Host "TeX Live is still missing. Install it from https://tug.org/texlive/windows.html before you use Stet."
    } elseif (-not (Test-Program pdftoppm)) {
        Write-Host "Your TeX Live lacks some programs that Stet needs. Run: tlmgr install wintools"
    }
    Write-Host "Stet is installed. Open 'Stet' in the Start menu, or run: stet serve --open"
}

function Test-Program($name) { [bool](Get-Command $name -ErrorAction SilentlyContinue) }

# What an installer has just added to the PATH is not known to this window yet.
function Read-Path {
    $added = "Machine", "User" | ForEach-Object { [Environment]::GetEnvironmentVariable("Path", $_) }
    $env:Path = (@($env:Path) + $added | Where-Object { $_ }) -join ";"
}

Install-Stet
