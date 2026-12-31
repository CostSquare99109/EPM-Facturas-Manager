# Arquitectura

## Visión general

EPM Facturas Manager es una aplicación de escritorio Python con interfaz CustomTkinter. La interfaz se ejecuta en el hilo principal de Tk y la automatización se ejecuta en un hilo de trabajo secundario. Ambos se comunican mediante un bus de eventos en memoria y el estado persistente en SQLite.

El principio central es que la aplicación nunca envía mensajes por sí sola: prepara la vista previa en WhatsApp Web y registra una confirmación humana explícita.

## Capas

```text
main.py
  └── app/arranque.py
        ├── app/config.py              Configuración, rutas y sanitización
        ├── app/services/repositorio.py SQLite
        └── app/interface/              Ventana, componentes y páginas
              ├── app/interface/contexto.py
              ├── app/interface/ventana.py
              └── app/interface/paginas/
app/services/orquestador.py             Flujo por cliente
  ├── app/services/navegador.py         Sesión de Chromium y contextos persistentes
  ├── app/services/epm.py               Consulta y descarga en EPM
  ├── app/services/pdf_service.py       Validación de PDF y conversión a JPG
  └── app/services/whatsapp.py          Vista previa y confirmación humana
```

## Módulos principales

| Módulo | Responsabilidad |
| --- | --- |
| `app/core/estados.py` | Enumeración de estados de cliente y ejecución y etiquetas en español. |
| `app/core/eventos.py` | `Evento` y `BusEventos`, cola acotada con publicación no bloqueante. |
| `app/core/control.py` | `ControlEjecucion` con eventos de hilo para pausa, detención, omisión y confirmación. |
| `app/config.py` | `Configuracion` validada, `RutasApp`, carga y guardado de JSON, enmascarado y sanitización. |
| `app/utils/normalizacion.py` | Normalización de contratos y teléfonos colombianos. |
| `app/models/` | Dataclasses `Cliente` (con propietario, inquilino, retrasos, precio y color) y `Ejecucion`. |
| `app/services/repositorio.py` | Esquema SQLite con migración compatible, operaciones CRUD, eventos, estadísticas y recuperación. |
| `app/services/pdf_service.py` | Validación del PDF, hash, conversión de la segunda página a JPG, verificación de la imagen y lectura del "Valor a pagar" con detección de color. |
| `app/services/navegador.py` | Carga perezosa de Playwright, opciones de contexto y `SesionNavegadores`. |
| `app/services/epm.py` | Automatización de Históricos Factura: sesión, selección del tipo de consulta, selección del contrato, consulta, análisis de "Pagado en" y descarga del PDF por tres vías. |
| `app/services/whatsapp.py` | Apertura del chat, adjunto de imagen, texto, detector de Enter y confirmación. |
| `app/services/orquestador.py` | Recorrido de clientes, transición de estados, eventos y cierre de jornada. |
| `app/interface/` | Ventana principal, siete páginas, componentes visuales y contexto compartido. |
| `app/diagnostico.py` | Autodiagnóstico con datos sintéticos y verificación opcional de Chromium. |
| `app/arranque.py` | Preparación de rutas y configuración, recuperación y registro rotativo. |

## Hilos y eventos

- **Hilo principal**: crea la ventana CustomTkinter, procesa eventos cada 80 ms con `after` y atiende los botones.
- **Hilo de trabajo**: lo crea la página de Automatización al iniciar o reanudar una jornada. Es el único que usa Playwright.
- **Bus de eventos**: `BusEventos` usa una cola acotada (`maxsize=5000`) y publicación no bloqueante. Los eventos llevan tipo y datos.
- **ControlEjecucion**: usa `threading.Event` para pausa, detención, omisión, confirmación y espera activa de confirmación.

La confirmación por botón solo es válida durante la espera activa: `confirmar()` marca la señal únicamente si `iniciar_espera_confirmacion()` fue llamado y no hay detención pendiente. El orquestador limpia la señal al salir de la espera.

## Flujo de una jornada

1. La UI valida que exista una ejecución con clientes pendientes y pide confirmación.
2. El hilo de trabajo instancia `Orquestador` y ejecuta.
3. El orquestador inicia `SesionNavegadores` con dos contextos persistentes (`perfiles/epm` y `perfiles/whatsapp`) y descargas en `temporales/descargas_epm`.
4. `AutomatizadorEPM.asegurar_acceso_facturas` abre Históricos Factura, espera la sesión manual y espera a que la persona elija el tipo de consulta "Facturas Inscritas" (detecta cuando el selector de factura tiene opciones). `AutomatizadorWhatsApp.abrir_y_esperar_sesion` abre WhatsApp Web y espera la sesión activa o el escaneo del QR.
5. Por cada cliente pendiente:
   - `consultando_epm`: selecciona el contrato en "Seleccionar factura", pulsa Consultar y analiza la tabla: primera fila con texto en "Pagado en" → factura pagada; primera fila vacía → cuenta las filas vacías consecutivas como retrasos.
   - Si la factura está paga: estado `factura_pagada`, sin PDF, sin JPG y sin mensaje; registra el evento `factura_pagada` y continúa.
   - `descargando`: descarga el PDF de la factura más reciente desde la tabla, valida los bytes y lo guarda en `facturas/ejecucion_XXXX/cliente_XXXXX/contrato_<contrato>.pdf`; guarda los retrasos.
   - `procesando_pdf`: convierte la segunda página a JPG con el DPI configurado y lee el "Valor a pagar" con su color (rojo o verde).
   - `preparando_whatsapp`: formatea el mensaje con `{inquilino}`, `{propietario}`, `{mes_actual}` y `{mes_pasado}` y prepara la vista previa con imagen en WhatsApp Web.
   - `esperando_confirmacion`: publica el evento `confirmacion_pendiente` y espera.
   - Según el resultado: `confirmado_manualmente`, `omitido` o vuelta a `pendiente` si se detiene o hay error de sesión.
6. Los errores propios del cliente lo dejan en `fallido` con el error sanitizado y la jornada continúa. Los errores de autenticación, de navegador o de ventana cerrada detienen la jornada con `error_sesion`.
7. Al finalizar se cierra la sesión de navegadores y se actualiza el estado de la ejecución: `finalizada`, `finalizada_con_errores`, `interrumpida`, `error_sesion` o `error`.

## Estados y persistencia

- La base SQLite usa WAL, `foreign_keys = ON`, `busy_timeout = 30000` y una conexión por operación.
- Tablas: `ejecuciones`, `clientes` y `eventos`.
- Restricciones: contrato único por ejecución (`UNIQUE (ejecucion_id, contrato)`), borrado en cascada de clientes y eventos al eliminar una ejecución y `SET NULL` en `eventos.cliente_id` al eliminar un cliente.
- `repositorio.recuperar_interrumpidas()` se ejecuta al preparar la aplicación: busca clientes en estados en curso (incluido `esperando_confirmacion`), los devuelve a `pendiente` con un aviso de recuperación, registra un evento y marca sus ejecuciones como `recuperada`.
- Las estadísticas del Panel general se calculan con consultas agregadas sobre `clientes`.

## Sanitización

- `enmascarar_contrato` deja visibles los dos últimos caracteres (`***67`).
- `enmascarar_telefono` deja visibles los tres últimos dígitos (`***233`).
- `sanitizar_error` reemplaza teléfonos (en sus variantes con y sin indicativo 57 y solo dígitos) y contratos de tres o más dígitos por sus versiones enmascaradas, compacta espacios y limita el texto a 600 caracteres.
- Los eventos publicados por el orquestador usan siempre `_sanitizar`, que aplica la función con el contrato y el teléfono del cliente en curso.

## Decisiones de diseño relevantes

- **Dependencias inyectables**: el orquestador acepta `fabrica_sesion`, `fabrica_epm` y `fabrica_whatsapp`, lo que permite probar el flujo completo sin Playwright ni navegador.
- **Playwright perezoso**: `cargar_playwright()` importa Playwright solo cuando se necesita, de modo que el núcleo y las pruebas sin navegador funcionan aunque no esté instalado.
- **Navegadores en el paquete**: en ejecución congelada se define `PLAYWRIGHT_BROWSERS_PATH=0` para usar Chromium dentro de la carpeta del paquete.
- **Dos contextos persistentes separados**: aíslan las sesiones de EPM y WhatsApp y permiten descargas dirigidas en la carpeta temporal de EPM.
- **Ventanas visibles**: los contextos usan `--start-maximized` y `no_viewport=True` en modo visible, sin argumentos de evasión.
- **Confirmación humana explícita**: el estado `confirmado_manualmente` solo se alcanza por Enter detectado o por el botón de la aplicación durante la espera activa.

## Pruebas

- **Unitarias** (`tests/test_*.py`): configuración (incluida la plantilla de mensaje y los meses), normalización, PDF con precio en rojo y verde, repositorio (incluida la migración desde el esquema 1.0.0), orquestador con fábricas falsas que simulan EPM (incluida la factura pagada) y WhatsApp, control, diagnóstico, arranque e interfaz (estas últimas se omiten sin `tkinter` o sin entorno gráfico).
- **Integración** (`tests/integracion/`): Playwright real con Chromium headless. El portal EPM simulado se sirve desde un servidor HTTP local (sin interceptación de peticiones, para que Chromium no cancele las descargas) y WhatsApp Web usa rutas simuladas de Playwright. Se omiten si Playwright Python no está disponible.
  - EPM: descarga de PDF con retrasos, factura pagada sin descarga, varios conteos de retrasos y contrato sin selección posible.
  - WhatsApp: preparación y confirmación por Enter, preparación y confirmación por botón, omisión y detención.
  - Orquestador completo con sesión de navegador real, dos clientes, confirmación por Enter en el primero y por botón en el segundo, verificación de archivos, retrasos, precio y eventos; y otra jornada con un cliente pagado que se omite sin descargar.
