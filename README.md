# EPM Facturas Manager

Aplicación de escritorio para Windows 10/11 que apoya el procesamiento local de facturas de EPM: registra los clientes manualmente (contrato, propietario, inquilino y teléfono), consulta el contrato en Históricos Factura de EPM, omite los clientes cuya factura ya aparece pagada, cuenta los retrasos, descarga el PDF de la factura más reciente, extrae su segunda página como imagen JPG, lee el valor a pagar y deja preparado el mensaje con la imagen en WhatsApp Web.

La aplicación **no envía mensajes automáticamente**. Deja la vista previa lista en WhatsApp Web y registra la confirmación humana cuando la persona pulsa Enter en WhatsApp o el botón **Confirmar envío manual** de la aplicación. Tampoco verifica si el mensaje fue entregado o leído.

## Características

- Interfaz de escritorio con CustomTkinter y siete módulos: Panel general (Dashboard), Clientes, Clientes (alta manual), Automatización EPM, WhatsApp, Historial y Configuración.
- Alta manual de clientes con número de contrato (EPM), nombre del propietario, nombre del inquilino y número de teléfono del inquilino, con normalización y validación de contratos y teléfonos.
- Consulta en Históricos Factura: la persona elige el tipo de consulta ("Facturas Inscritas") y la aplicación selecciona el contrato, pulsa Consultar y analiza la tabla. Si la primera fila tiene texto en "Pagado en", el cliente queda como "Factura Pagada" y se omite sin descargar ni enviar nada. Si está vacía, se cuentan las filas vacías consecutivas hacia abajo hasta la primera con texto: ese número son los retrasos, que se muestran solo en la aplicación.
- Descarga del PDF de la factura más reciente desde la misma tabla de Históricos por tres vías complementarias: evento de descarga del navegador, respuestas con contenido PDF y ventanas emergentes. El archivo se valida por firma `%PDF`, número de páginas y presencia del contrato.
- Lectura del "Valor a pagar" en la segunda página del PDF: la aplicación muestra el precio en la interfaz y lo pinta en rojo cuando el PDF lo muestra en rojo (el color no bloquea el envío).
- Conversión de la segunda página del PDF a JPG con verificación de legibilidad.
- Preparación del mensaje en WhatsApp Web con la imagen adjunta y el texto configurado. La confirmación del envío es humana.
- Base de datos SQLite local con estados diferenciados por cliente, recuperación de ejecuciones interrumpidas y bitácora de eventos.
- Registros y mensajes de error sanitizados: contratos y teléfonos se muestran enmascarados.
- Paquete portable para Windows con ejecutable compilado mediante PyInstaller y verificaciones automáticas en GitHub Actions.

## Requisitos

- Windows 10 u 11 de 64 bits para usar el paquete portable.
- Una cuenta con acceso a EPM (Facturaweb) para iniciar sesión manualmente.
- WhatsApp Web con sesión iniciada o teléfono disponible para escanear el código QR.

El paquete portable incluye Python, las dependencias y Chromium, por lo que no requiere instalaciones adicionales en el equipo de destino.

## Inicio rápido con el paquete portable

1. Descargue el ZIP `EPM-Facturas-Manager-1.1.0-windows-x64.zip` desde el artefacto del workflow de GitHub Actions.
2. Descomprima todo el contenido en una carpeta con permisos de escritura, por ejemplo `C:\Users\<usuario>\EPMFacturasManager`. No ejecute el programa desde dentro del ZIP.
3. Abra `EPMFacturas.exe`.
4. En **Configuración** revise el mensaje de WhatsApp, las URLs, los tiempos de espera y el DPI de la imagen.
5. En **Clientes (alta manual)** registre cada cliente: número de contrato (EPM), nombre del propietario, nombre del inquilino y número de teléfono del inquilino. Propietario e inquilino se usan en el mensaje. Al terminar, pulse **Iniciar jornada**.
6. En **Automatización EPM** pulse **Iniciar**. Se abrirán dos ventanas del navegador configurado (Chromium incluido por defecto):
   - La de EPM, donde debe iniciar sesión manualmente si el portal lo solicita y elegir el tipo de consulta "Facturas Inscritas" cuando se muestre el formulario de Históricos.
   - La de WhatsApp Web, donde debe escanear el código QR si no hay sesión activa.
7. La aplicación consulta cada contrato en Históricos Factura; si la factura más reciente aparece pagada, omite al cliente; en caso contrario descarga el PDF, convierte la segunda página a JPG, lee el valor a pagar y prepara la vista previa en WhatsApp Web.
8. Revise la imagen y el texto en WhatsApp Web y envíe el mensaje pulsando Enter o el botón de enviar de WhatsApp. La aplicación detecta el Enter y registra la confirmación. Si no detecta el Enter, pulse **Confirmar envío manual** únicamente después de haber enviado el mensaje.
9. Al terminar, revise el **Historial** y el **Panel general**. Los clientes con error quedan como fallidos y pueden reintentarse.

Antes de usar el programa en un equipo nuevo puede ejecutar:

```powershell
EPMFacturas.exe --version --reporte version.txt
EPMFacturas.exe --autodiagnostico --navegador --reporte reporte.txt
```

El ejecutable no abre ventana de consola: el resultado de `--version` y del autodiagnóstico se escribe en el archivo indicado con `--reporte`. El reporte de autodiagnóstico debe terminar con `Resultado: CORRECTO`.

## Flujo de trabajo

1. **Clientes (alta manual)**: se registra cada cliente con contrato, propietario, inquilino y teléfono; los datos se normalizan y se pueden agregar, editar o eliminar antes de crear la ejecución con **Iniciar jornada**.
2. **Automatización EPM**: el hilo de trabajo abre EPM y WhatsApp Web, verifica la sesión y procesa los clientes pendientes en orden. En la ventana de EPM la persona inicia sesión y elige el tipo de consulta "Facturas Inscritas"; la aplicación selecciona el contrato y pulsa Consultar.
3. **Por cada cliente**: consulta en Históricos Factura, omisión si la factura más reciente está pagada (estado "Factura Pagada"), conteo de retrasos, descarga y validación del PDF, conversión de la segunda página a JPG, lectura del valor a pagar (en rojo si el PDF lo muestra en rojo) y preparación del mensaje con la imagen en WhatsApp Web.
4. **Confirmación humana**: la aplicación espera a que la persona pulse Enter en WhatsApp Web o el botón **Confirmar envío manual**. No se considera enviado por el simple hecho de abrir el chat.
5. **Cierre**: al finalizar la jornada se registra el resultado. Si la aplicación se cierra o se interrumpe, los clientes que estaban en proceso vuelven a pendiente al recuperar la ejecución.

## Estados

### Clientes

| Estado | Significado |
| --- | --- |
| `pendiente` | Cliente listo para procesarse en una ejecución. |
| `consultando_epm` | Consultando el contrato en EPM. |
| `descargando` | Descargando el PDF de la factura. |
| `procesando_pdf` | Validando el PDF y convirtiendo la segunda página a JPG. |
| `preparando_whatsapp` | Preparando la vista previa en WhatsApp Web. |
| `esperando_confirmacion` | Vista previa lista; se espera la confirmación humana. |
| `confirmado_manualmente` | La persona confirmó el envío con Enter o con el botón de la aplicación. |
| `factura_pagada` | La factura más reciente aparece pagada en el portal; no se descargó ni se preparó mensaje. |
| `omitido` | La persona omitió el cliente. |
| `fallido` | El cliente presentó un error; se registra el detalle sanitizado. |

### Ejecuciones

| Estado | Significado |
| --- | --- |
| `en_curso` | La ejecución está en curso. |
| `recuperada` | La ejecución se reanudó tras una interrupción. |
| `interrumpida` | La ejecución se detuvo antes de terminar. |
| `finalizada` | Todos los clientes terminaron en un estado final. |
| `finalizada_con_errores` | Terminó con al menos un cliente fallido. |
| `error_sesion` | Falló el inicio de sesión o se cerró una ventana del navegador. |
| `error` | Error interno no asociado a un cliente concreto. |

## Datos locales y privacidad

La aplicación guarda todo en `%LOCALAPPDATA%\EPMFacturas` de forma predeterminada:

- `datos.db`: base SQLite con ejecuciones, clientes y eventos; las estadísticas se calculan a partir de estas tablas.
- `config.json`: preferencias de la aplicación.
- `perfiles\epm` y `perfiles\whatsapp`: perfiles de Chromium con las sesiones iniciadas.
- `facturas\ejecucion_XXXX\cliente_XXXXX\`: PDF original y JPG de la segunda página.
- `logs\aplicacion.log`: registro rotativo de la aplicación.
- `temporales\descargas_epm`: descargas temporales de EPM.

Los perfiles contienen sesiones activas y las facturas contienen datos de terceros. No comparta esas carpetas ni las suba a repositorios. Puede cambiar la ubicación de los datos con la variable de entorno `EPM_FACTURAS_DATOS` o con la opción `--datos DIRECTORIO`.

El repositorio no debe contener bases de datos, configuraciones locales, perfiles de navegador, facturas, archivos de clientes ni secretos. El archivo `.gitignore` excluye esas rutas.

Más detalles en [docs/PRIVACIDAD.md](docs/PRIVACIDAD.md).

## Limitaciones y advertencias

- El inicio de sesión en EPM y en WhatsApp Web es manual. La aplicación no solicita, almacena ni escribe credenciales.
- La aplicación no evita ni resuelve mecanismos de seguridad del portal, como Cloudflare, captchas o autenticación de dos factores. Si el portal bloquea la automatización, el proceso se detiene y se informa del error.
- Los selectores de EPM y de WhatsApp Web dependen de las interfaces públicas de terceros y pueden cambiar sin aviso. Las pruebas de integración usan páginas HTML locales que simulan esos selectores; no se ha validado la zona autenticada real de EPM.
- En Históricos Factura la tabla muestra hasta 10 filas por página; la aplicación cuenta las filas vacías de "Pagado en" dentro de esa página. El conteo de retrasos y el precio se muestran solo en la aplicación y nunca se envían en el mensaje.
- La confirmación humana por Enter se detecta dentro de la página de WhatsApp Web. Si el navegador o la página no permiten detectarla, la persona debe usar el botón **Confirmar envío manual** después de enviar el mensaje.
- La aplicación no confirma la entrega ni la lectura del mensaje. El estado `confirmado_manualmente` significa que la persona indicó que el envío se realizó, no que el destinatario lo haya recibido.
- La conversión de la segunda página a JPG asume que la factura de EPM tiene al menos dos páginas y que el detalle útil está en la segunda. La aplicación valida las páginas y la legibilidad básica, pero no interpreta el contenido de la factura.
- El programa fue diseñado para facturas de EPM; no se ha probado con otros portales ni con flujos masivos de gran volumen.

Más detalles en [docs/LIMITACIONES.md](docs/LIMITACIONES.md).

## Desarrollo

Requisitos para desarrollar: Python 3.12 en Windows o Python 3.12 o superior en otros sistemas para el núcleo y las pruebas sin interfaz.

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m ruff check app tests main.py
```

En Windows, para instalar también Chromium dentro del paquete de Playwright:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = "0"
python -m playwright install chromium
```

La interfaz gráfica necesita `tkinter`. En Windows viene incluido con Python; en Termux u otros entornos sin `tkinter` las pruebas de interfaz se omiten automáticamente. Las pruebas de integración con Playwright real se omiten si Playwright no está disponible.

## Compilación para Windows

El flujo de compilación está definido en `.github/workflows/build-windows.yml` y en `EPMFacturas.spec`:

1. Configura Python 3.12, instala `requirements-dev.txt` e instala Chromium con `PLAYWRIGHT_BROWSERS_PATH=0`.
2. Ejecuta Ruff, las pruebas y PyInstaller en modo carpeta (`onedir`).
3. Ejecuta el autodiagnóstico del ejecutable compilado con verificación del navegador incluido.
4. Arma el ZIP portable con el ejecutable, la carpeta `_internal`, `LEEME.txt` y `PRIVACIDAD.md`, calcula su SHA-256 y lo publica como artefacto.

Para reproducción local en Windows:

```powershell
.\scripts\compilar_windows.ps1
```

Más detalles en [docs/COMPILACION.md](docs/COMPILACION.md).

## Estructura del proyecto

```text
facturas_epm_windows/
├── main.py                     Punto de entrada y opciones de línea de comandos
├── EPMFacturas.spec            Especificación de PyInstaller
├── app/
│   ├── arranque.py             Inicio, recuperación y registro rotativo
│   ├── config.py               Configuración, rutas y sanitización
│   ├── diagnostico.py          Autodiagnóstico del ejecutable
│   ├── core/                   Estados, eventos y control de ejecución
│   ├── interface/              Ventana principal, componentes y siete páginas
│   ├── models/                 Cliente y ejecución
│   ├── services/               Repositorio SQLite, PDF, navegador, EPM, WhatsApp y orquestador
│   └── utils/                  Normalización y utilidades de tiempo
├── assets/                     Icono y metadatos de versión
├── config/                     Configuración de ejemplo
├── docs/                       Documentación funcional, técnica y de privacidad
├── scripts/                    Generación del icono y compilación local
├── tests/                      Pruebas unitarias y de integración
└── .github/workflows/          Flujo de compilación y entrega del paquete
```

## Documentación

- [Guía de uso](docs/USO.md)
- [Privacidad y manejo de datos](docs/PRIVACIDAD.md)
- [Limitaciones y alcance](docs/LIMITACIONES.md)
- [Investigación del portal EPM y selectores](docs/INVESTIGACION_PORTAL.md)
- [Arquitectura](docs/ARQUITECTURA.md)
- [Compilación y verificación del paquete](docs/COMPILACION.md)
