<#
.SYNOPSIS
Downloads vault-config.zip from GitHub Releases and cleanly replaces <VaultPath>\_config.
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [string]$VaultPath = $(if ($env:OBSIDIAN_VAULT_PATH) { $env:OBSIDIAN_VAULT_PATH } else { (Get-Location).Path }),

    [string]$Repo = $(if ($env:VAULT_CONFIG_REPO) { $env:VAULT_CONFIG_REPO } else { 'Paul3756769/ObsidianSetup' })
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

if (-not (Test-Path -LiteralPath $VaultPath -PathType Container)) {
    throw "Target vault directory does not exist: '$VaultPath'."
}

$ResolvedVault = (Resolve-Path -LiteralPath $VaultPath).Path
$Url = "https://github.com/$Repo/releases/latest/download/vault-config.zip"

$TmpDir = Join-Path ([System.IO.Path]::GetTempPath()) ('vault-config-' + [System.Guid]::NewGuid().ToString('N'))
$ZipPath = Join-Path $TmpDir 'vault-config.zip'
$ExtractDir = Join-Path $TmpDir 'extract'
$TargetConfig = Join-Path $ResolvedVault '_config'

try {
    New-Item -ItemType Directory -Path $ExtractDir -Force | Out-Null
    Invoke-WebRequest -Uri $Url -OutFile $ZipPath -UseBasicParsing
    Expand-Archive -LiteralPath $ZipPath -DestinationPath $ExtractDir -Force

    $StagedConfig = Join-Path $ExtractDir '_config'
    if (-not (Test-Path -LiteralPath $StagedConfig -PathType Container)) {
        throw "Archive does not contain expected '_config' root directory."
    }

    if (Test-Path -LiteralPath $TargetConfig) {
        Remove-Item -LiteralPath $TargetConfig -Recurse -Force
    }
    Copy-Item -LiteralPath $StagedConfig -Destination $TargetConfig -Recurse -Force
    Write-Output "Updated '$TargetConfig' from '$Url'."
}
finally {
    if (Test-Path -LiteralPath $TmpDir) {
        Remove-Item -LiteralPath $TmpDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
