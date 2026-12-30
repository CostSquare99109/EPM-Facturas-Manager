param(
    [string]$Python = "python",
    [string]$Version = "1.0.0"
)

$ErrorActionPreference = "Stop"
$Raiz = Split-Path -Parent $PSScriptRoot
Set-Location $Raiz

$env:PLAYWRIGHT_BROWSERS_PATH = "0"
$env:PYTHONUTF8 = "1"

& $Python -m pip install --upgrade pip
& $Python -m pip install -r requirements-dev.txt
& $Python -m playwright install chromium
& $Python -m ruff check app tests main.py
& $Python -m pytest -q
& $Python -m PyInstaller --noconfirm --clean EPMFacturas.spec

if ($env:RUNNER_TEMP) {
    $Reporte = Join-Path $env:RUNNER_TEMP "autodiagnostico_local.txt"
} else {
    $Reporte = Join-Path $Raiz "dist\autodiagnostico_local.txt"
}
if (Test-Path $Reporte) { Remove-Item $Reporte -Force }
$Proceso = Start-Process -FilePath "dist\EPMFacturas\EPMFacturas.exe" `
    -ArgumentList "--autodiagnostico --navegador --reporte `"$Reporte`"" `
    -Wait -PassThru
if (-not (Test-Path $Reporte)) {
    throw "El autodiagnostico no genero el reporte (codigo $($Proceso.ExitCode))"
}
Get-Content $Reporte -Encoding UTF8
if ($Proceso.ExitCode -ne 0) {
    throw "El autodiagnostico fallo con codigo $($Proceso.ExitCode)"
}
if (-not (Select-String -Path $Reporte -Pattern "Resultado: CORRECTO" -Quiet)) {
    throw "El reporte de autodiagnostico no indica Resultado: CORRECTO"
}

$Staging = "dist\EPMFacturas_Portable"
if (Test-Path $Staging) { Remove-Item $Staging -Recurse -Force }
New-Item -ItemType Directory -Path $Staging | Out-Null
Copy-Item "dist\EPMFacturas\*" $Staging -Recurse
Copy-Item "LEEME.txt" $Staging
Copy-Item "docs\PRIVACIDAD.md" $Staging

$Zip = "dist\EPM-Facturas-Manager-$Version-windows-x64.zip"
if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path "$Staging\*" -DestinationPath $Zip -CompressionLevel Optimal
Get-FileHash $Zip -Algorithm SHA256 | Format-List
Write-Host "Paquete generado: $Zip"
