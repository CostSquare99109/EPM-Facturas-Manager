from pathlib import Path

from PyInstaller.utils.hooks import collect_all, get_package_paths

RAIZ = Path(SPECPATH)

_, ruta_playwright = get_package_paths("playwright")
ruta_navegadores = Path(ruta_playwright) / "driver" / "package" / ".local-browsers"
if not ruta_navegadores.is_dir() or not any(ruta_navegadores.glob("chromium-*")):
    raise SystemExit(
        "No se encontraron los navegadores de Playwright en "
        f"{ruta_navegadores}. Instale Chromium con PLAYWRIGHT_BROWSERS_PATH=0 antes de compilar."
    )

datas = [(str(RAIZ / "assets" / "icono.ico"), "assets")]
binaries = []
hiddenimports = []

for paquete in ("customtkinter", "playwright", "pymupdf"):
    datos_paquete, binarios_paquete, ocultos_paquete = collect_all(paquete)
    datas += datos_paquete
    binaries += binarios_paquete
    hiddenimports += ocultos_paquete

a = Analysis(
    ["main.py"],
    pathex=[str(RAIZ)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter.test", "pytest", "_pytest"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="EPMFacturas",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(RAIZ / "assets" / "icono.ico"),
    version=str(RAIZ / "assets" / "version_info.txt"),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="EPMFacturas",
)
