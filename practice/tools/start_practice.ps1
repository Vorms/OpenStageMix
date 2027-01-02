# SPDX-License-Identifier: Apache-2.0
# Private PC launch only. Supply PRACTICE_DAV_USER and PRACTICE_DAV_FOLDER at runtime.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Base,
    [Parameter(Mandatory)][string]$Address,
    [ValidateRange(1,10)][int]$CacheGiB = 5,
    [ValidateRange(1,900)][int]$TimeoutSeconds = 300
)
$ErrorActionPreference = 'Stop'
if (-not $env:PRACTICE_DAV_USER -or -not $env:PRACTICE_DAV_FOLDER) {
    throw 'Set PRACTICE_DAV_USER and PRACTICE_DAV_FOLDER for this session.'
}
$privateRoot = Join-Path $env:LOCALAPPDATA 'OpenStagePractice'
$server = Join-Path $PSScriptRoot 'http_library.py'
py -3 -B $server --nextcloud --prompt-password --base $Base --address $Address `
    --cache (Join-Path $privateRoot 'Cache') --logs (Join-Path $privateRoot 'Reports') `
    --cache-gib $CacheGiB --timeout $TimeoutSeconds
exit $LASTEXITCODE
