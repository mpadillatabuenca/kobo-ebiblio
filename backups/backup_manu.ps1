# Respaldo espejo exclusivo de la biblioteca C:\Calibre\Manu hacia Google Drive para escritorio
# usando robocopy /MIR y regeneracion automatica del catalogo CSV para consulta movil.

$ErrorActionPreference = "Stop"

$LibraryPath = "C:\Calibre\Manu"
$CsvPath     = "C:\Calibre\catalogo_libros_manu.csv"

Write-Host "==============================================" -ForegroundColor Cyan
Write-Host "  Respaldo Calibre (Manu) -> Google Drive" -ForegroundColor Cyan
Write-Host "==============================================" -ForegroundColor Cyan

# 1. Comprobar que Calibre está cerrado
$calibreProcs = Get-Process -Name "calibre","calibre-parallel","calibre-server","ebook-viewer","ebook-edit" -ErrorAction SilentlyContinue
if ($calibreProcs) {
    Write-Host "`n[ERROR] Calibre está abierto en este momento:" -ForegroundColor Red
    $calibreProcs | ForEach-Object { Write-Host "  - $($_.Name) (PID $($_.Id))" -ForegroundColor Red }
    Write-Host "Cierra Calibre por completo antes de ejecutar el respaldo para evitar corrupción de metadata.db." -ForegroundColor Yellow
    exit 1
}

# 2. Comprobar que existe la biblioteca local
if (-not (Test-Path -LiteralPath (Join-Path $LibraryPath "metadata.db"))) {
    Write-Host "`n[ERROR] No se encontró metadata.db en $LibraryPath." -ForegroundColor Red
    exit 1
}

# 3. Localizar calibredb.exe
$calibredb = (Get-Command calibredb -ErrorAction SilentlyContinue).Source
if (-not $calibredb) {
    foreach ($p in @("C:\Program Files\Calibre2\calibredb.exe", "C:\Program Files (x86)\Calibre2\calibredb.exe")) {
        if (Test-Path -LiteralPath $p) { $calibredb = $p; break }
    }
}
if (-not $calibredb) {
    Write-Host "`n[ERROR] No se encontró calibredb.exe." -ForegroundColor Red
    exit 1
}

# 4. Regenerar el catálogo CSV exclusivo de Manu
Write-Host "`n[1/3] Generando catálogo CSV en $CsvPath..." -ForegroundColor Green
& $calibredb catalog $CsvPath --with-library $LibraryPath --fields "title,authors,#origen,#porcentaje,series" --sort-by title
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Falló la generación del catálogo CSV (código $LASTEXITCODE)." -ForegroundColor Red
    exit $LASTEXITCODE
}

# 5. Autodetectar la unidad montada de Google Drive para escritorio ("Mi unidad" / "My Drive")
$DriveRoot = $null
foreach ($d in (Get-PSDrive -PSProvider FileSystem -ErrorAction SilentlyContinue)) {
    foreach ($sub in @("Mi unidad", "My Drive")) {
        $candidate = Join-Path $d.Root $sub
        if (Test-Path -LiteralPath $candidate) {
            $DriveRoot = $candidate
            break
        }
    }
    if ($DriveRoot) { break }
}

if (-not $DriveRoot) {
    Write-Host "`n[AVISO] No se encontró Google Drive montado ('Mi unidad' o 'My Drive')." -ForegroundColor Yellow
    Write-Host "Abre Google Drive para escritorio, inicia sesión con tu cuenta de Google para que monte la unidad (p. ej. G:\Mi unidad) y vuelve a ejecutar Respaldar_Manu.bat." -ForegroundColor Yellow
    Write-Host "(No hace falta activar copias de seguridad de carpetas del PC; este script solo respalda C:\Calibre\Manu y el CSV)." -ForegroundColor Gray
    Write-Host "`nEl catálogo CSV local sí se ha actualizado correctamente." -ForegroundColor Green
    exit 2
}

$BackupRoot = Join-Path $DriveRoot "Backups"
$RemoteLib  = Join-Path $BackupRoot "Calibre_Manu"
$RemoteCsv  = Join-Path $BackupRoot "catalogo_libros_manu.csv"

if (-not (Test-Path -LiteralPath $RemoteLib)) {
    New-Item -ItemType Directory -Path $RemoteLib -Force | Out-Null
}

# 6. Sincronización espejo unidireccional (Local -> Google Drive) solo de C:\Calibre\Manu
Write-Host "`n[2/3] Sincronizando biblioteca espejo hacia $RemoteLib..." -ForegroundColor Green
& robocopy $LibraryPath $RemoteLib /MIR /R:2 /W:2 /NP
$rcRobo = $LASTEXITCODE
if ($rcRobo -ge 8) {
    Write-Host "[ERROR] robocopy falló con código $rcRobo." -ForegroundColor Red
    exit $rcRobo
}

# 7. Copiar el catálogo CSV actualizado a Google Drive
Write-Host "`n[3/3] Copiando catálogo CSV hacia $RemoteCsv..." -ForegroundColor Green
Copy-Item -LiteralPath $CsvPath -Destination $RemoteCsv -Force

Write-Host "`n[OK] Respaldo espejo (robocopy código $rcRobo) y catálogo CSV completados correctamente en $BackupRoot." -ForegroundColor Cyan
exit 0