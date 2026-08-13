param(
    [Parameter(Mandatory = $true)]
    [string]$ManifestPath
)

$ErrorActionPreference = "Stop"

$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$manifestFile = Resolve-Path $ManifestPath
$backupDir = Split-Path $manifestFile
$manifest = Get-Content $manifestFile -Raw | ConvertFrom-Json

Write-Host "Stopping write-path services..."
docker compose --project-directory $root stop eaap-orchestrator eaap-approval-workflow eaap-audit eaap-execution-gateway eaap-agents eaap-evidence-engine

Write-Host "Restoring PostgreSQL..."
$pgDump = Join-Path $backupDir $manifest.postgres
Get-Content -Encoding Byte $pgDump | docker compose --project-directory $root exec -T postgres pg_restore -U eaap -d eaap --clean --if-exists

Write-Host "Restoring Qdrant volume..."
docker compose --project-directory $root stop qdrant
docker run --rm -v eaap-control-plane_qdrant-data:/data alpine sh -c "rm -rf /data/*"
docker run --rm -v eaap-control-plane_qdrant-data:/data -v "${backupDir}:/backup" alpine sh -c "tar xzf /backup/$($manifest.qdrant) -C /data"
docker compose --project-directory $root up -d qdrant

Write-Host "Restoring NATS volume..."
docker compose --project-directory $root stop nats
docker run --rm -v eaap-control-plane_nats-data:/data alpine sh -c "rm -rf /data/*"
docker run --rm -v eaap-control-plane_nats-data:/data -v "${backupDir}:/backup" alpine sh -c "tar xzf /backup/$($manifest.nats) -C /data"
docker compose --project-directory $root up -d nats

Write-Host "Restarting services..."
docker compose --project-directory $root up -d

Write-Host "Restore complete. Validate /health, audit chain integrity, and a read-only history query before reopening write traffic."

