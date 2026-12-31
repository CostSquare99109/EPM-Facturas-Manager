# Compilación y verificación del paquete

## Descripción general

El ejecutable de Windows se compila con PyInstaller en modo carpeta (`onedir`) usando `EPMFacturas.spec`. El resultado es `dist\EPMFacturas\EPMFacturas.exe` junto con la carpeta `_internal`, que contiene las dependencias, los recursos y Chromium de Playwright. El flujo de GitHub Actions arma un ZIP portable y lo publica como artefacto.

## Requisitos de compilación

- Windows 10/11 x64 o el runner `windows-latest` de GitHub Actions.
- Python 3.12 de 64 bits.
- Dependencias de `requirements-dev.txt`:
  - `playwright==1.66.1`
  - `pymupdf==1.26.7`
  - `customtkinter==5.2.2`
  - `pillow==12.3.0`
  - `openpyxl==3.1.5`
  - `pyinstaller==6.22.3`
  - `pytest==9.2.0`
  - `ruff==0.16.2`

Chromium se instala dentro del paquete de Playwright con `PLAYWRIGHT_BROWSERS_PATH=0`:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = "0"
python -m playwright install chromium
```

## Qué hace `EPMFacturas.spec`

1. Verifica que existan los navegadores de Playwright en `playwright\driver\package\.local-browsers\chromium-*`. Si no existen, detiene la compilación con un mensaje claro.
2. Recolecta con `collect_all` los datos, binarios y submódulos de `customtkinter`, `playwright` y `pymupdf`.
3. Incluye `assets\icono.ico` en la carpeta `assets` del paquete.
4. Excluye `tkinter.test`, `pytest` y `_pytest`.
5. Genera un ejecutable sin consola (`console=False`) con icono y metadatos de versión de `assets\version_info.txt`.
6. Genera una colección `onedir` llamada `EPMFacturas` con `_internal` como carpeta de contenidos.

En ejecución congelada, `configurar_entorno_playwright()` define `PLAYWRIGHT_BROWSERS_PATH=0` si no está definido, para que Playwright busque Chromium dentro del paquete y no en la carpeta del usuario.

## Flujo de GitHub Actions

Archivo: `.github/workflows/build-windows.yml`.

Se activa manualmente (`workflow_dispatch`) o con push a `main` cuando cambian archivos relevantes.

Pasos:

1. Descarga del código y configuración de Python 3.12 con caché de pip.
2. Instalación de `requirements-dev.txt`.
3. Instalación de Chromium con `PLAYWRIGHT_BROWSERS_PATH=0`.
4. `python -m ruff check app tests main.py`.
5. `python -m pytest -q`, que incluye las pruebas unitarias, las de interfaz y las de integración con Playwright real y HTML local simulado.
6. `python -m PyInstaller --noconfirm --clean EPMFacturas.spec`.
7. Ejecución del autodiagnóstico del ejecutable compilado:

   ```powershell
   EPMFacturas.exe --autodiagnostico --navegador --reporte <archivo>
   ```

   Como el ejecutable no tiene consola, el paso lo inicia con `Start-Process -Wait -PassThru`, espera el reporte y verifica que el código de salida sea 0 y que el archivo contenga `Resultado: CORRECTO`. El autodiagnóstico trabaja en un directorio temporal propio. El reporte incluye la verificación de Python, dependencias, SQLite, Excel, conversión PDF a JPG y el inicio de Chromium headless con una página de prueba.
8. Armado del ZIP portable `EPM-Facturas-Manager-1.0.0-windows-x64.zip` con `EPMFacturas.exe`, `_internal`, `LEEME.txt` y `PRIVACIDAD.md`. El paso comprueba que el ZIP contenga el ejecutable y `_internal`, que no incluya bases de datos, configuraciones, Excel, ni carpetas de datos o perfiles, y genera el archivo `.sha256`.
9. Publicación del ZIP, su `.sha256` y el reporte de autodiagnóstico como artefacto `EPM-Facturas-Manager-windows-x64` con retención de 30 días.

## Compilación local en Windows

Desde la raíz del repositorio:

```powershell
.\scripts\compilar_windows.ps1
```

El script instala dependencias, Chromium, ejecuta Ruff, las pruebas, PyInstaller, el autodiagnóstico del ejecutable y arma el ZIP en `dist\`. Muestra el hash SHA-256 del ZIP al terminar; para verificar el código de salida y el reporte usa `Start-Process -Wait -PassThru` igual que el workflow.

## Publicación y descarga del artefacto

El repositorio debe ser privado. Crear el repositorio, hacer push y ejecutar el workflow requiere autorización explícita del propietario. Una vez autorizado, el flujo es:

```bash
gh repo create <propietario>/<repositorio> --private --source . --remote origin
git add .
git commit -m "Crear aplicacion EPM Facturas Manager"
git push -u origin main
gh run list --workflow build-windows.yml
gh run watch <id-ejecucion>
```

Para descargar el artefacto:

```bash
gh run download <id-ejecucion> --name EPM-Facturas-Manager-windows-x64 --dir descargas
```

Verificación esperada del artefacto:

1. `EPM-Facturas-Manager-1.0.0-windows-x64.zip` existe y tiene un tamaño de varios cientos de megabytes por incluir Chromium.
2. El archivo `.sha256` coincide con el hash calculado localmente (`sha256sum` en Linux/Termux o `Get-FileHash` en Windows).
3. El reporte de autodiagnóstico termina con `Resultado: CORRECTO` y muestra `[OK] Navegador Chromium`.
4. Al descomprimir el ZIP aparecen `EPMFacturas.exe`, `_internal\`, `LEEME.txt` y `PRIVACIDAD.md`, sin datos de usuarios ni perfiles.

## Estado de verificación

- Verificado en Termux (Android ARM64): pruebas unitarias, Ruff, compilación de módulos Python, autodiagnóstico sin Playwright ni interfaz gráfica y generación del icono.
- Verificado en Windows (GitHub Actions, ejecución 52881346607 del 2026-12-31, commit `610df49`): Ruff limpio, las 102 pruebas pasan (unitarias, interfaz con Tkinter real e integración con Chromium real), compilación con PyInstaller, autodiagnóstico del ejecutable con `Resultado: CORRECTO` (incluye Chromium headless con página de prueba) y ZIP publicado como artefacto.
- Artefacto verificado localmente: `EPM-Facturas-Manager-1.0.0-windows-x64.zip` de 579 856 186 bytes con 2038 entradas; SHA-256 `657a59f1554b1dcfa570190bf5840447d98a4b728e69129ea1c0b9a5ada3c594` confirmado con `sha256sum -c`. El ZIP contiene `EPMFacturas.exe` (6 673 088 bytes), `_internal` con Chromium 1260 embebido y `node.exe` del driver de Playwright, `LEEME.txt` y `PRIVACIDAD.md`; sin bases de datos, configuraciones, Excel ni carpetas de datos.

Incidentes ajenos ocurridos durante la primera semana de este workflow: una degradación de GitHub Actions (resuelta) retrasó la asignación de runners, y las primeras pruebas de integración revelaron que Chromium cancela descargas cuando la petición es interceptada con `page.route`; por eso el portal EPM simulado se sirve desde un servidor HTTP local.
