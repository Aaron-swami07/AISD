param([switch]$Build)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$dockerCommand = Get-Command docker -ErrorAction SilentlyContinue
if (-not $dockerCommand) {
    throw 'Docker Desktop is unavailable. Install/start Docker Desktop with Linux containers; no installation is performed by this script.'
}
$containerOS = & docker info --format '{{.OSType}}' 2>$null
if ($LASTEXITCODE -ne 0 -or $containerOS -ne 'linux') {
    throw 'A running Linux Docker engine is required. Native Windows containers cannot run this Railway image.'
}
if (-not $Build) {
    Write-Output 'LINUX_ENGINE_READY; build not requested; no container or database started.'
    exit 0
}
# No env files, database networks, mounts, published ports or activation flags.
& docker build --file "$projectRoot/backend/Dockerfile.worker" --tag unisport-worker-candidate:local "$projectRoot/backend"
if ($LASTEXITCODE -ne 0) { throw 'Candidate image build failed.' }
& docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges unisport-worker-candidate:local
if ($LASTEXITCODE -ne 0) { throw 'Offline default-plan smoke check failed.' }
& docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --entrypoint python unisport-worker-candidate:local -B -c 'import os,sys; assert sys.platform == "linux"; assert os.getuid() != 0; from pathlib import Path; assert not Path("/app/.env").exists(); print("LINUX_NONROOT_NO_ENV_PASSED")'
if ($LASTEXITCODE -ne 0) { throw 'Linux image isolation check failed.' }
Write-Output 'OFFLINE_CONTAINER_CHECKS_PASSED; no worker/API activation or database access.'
