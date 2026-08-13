param(
    [string]$OutputDirectory = ".\backups",
    [string]$Timestamp = (Get-Date -Format "yyyyMMdd-HHmmss")
)

$ErrorActionPreference = "Stop"

$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$out = Join-Path $root $OutputDirectory
New-Item -ItemType Directory -Force -Path $out | Out-Null

$backupPrefix = Join-Path $out "eaap-$Timestamp"

Write-Host "Creating PostgreSQL backup..."
docker compose --project-directory $root exec -T postgres pg_dump -U eaap -d eaap --format=custom | Set-Content -Encoding Byte "$backupPrefix-postgres.dump"

Write-Host "Creating Qdrant volume archive..."
docker run --rm -v eaap-control-plane_qdrant-data:/data -v "${out}:/backup" alpine sh -c "tar czf /backup/eaap-$Timestamp-qdrant.tgz -C /data ."

Write-Host "Creating NATS data archive..."
docker run --rm -v eaap-control-plane_nats-data:/data -v "${out}:/backup" alpine sh -c "tar czf /backup/eaap-$Timestamp-nats.tgz -C /data ."

Write-Host "Writing manifest..."
$manifest = [ordered]@{
    timestamp = $Timestamp
    postgres = "eaap-$Timestamp-postgres.dump"
    qdrant = "eaap-$Timestamp-qdrant.tgz"
    nats = "eaap-$Timestamp-nats.tgz"
    note = "Vault dev mode is not a production persistence model. Use enterprise Vault snapshot procedures for production."
}
$manifest | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 "$backupPrefix-manifest.json"

Write-Host "Backup complete: $out"

