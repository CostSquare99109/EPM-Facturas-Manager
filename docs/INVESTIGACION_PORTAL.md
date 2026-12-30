# Investigación del portal EPM y selectores

Este documento registra la información técnica usada por la aplicación para interactuar con Factura Web de EPM y WhatsApp Web, y las pautas para mantenerla cuando cambien.

## Portal EPM

- Dirección de inicio: `https://aplicaciones.epm.com.co/facturaweb/`
- Ruta de consulta de facturas: `https://aplicaciones.epm.com.co/facturaweb/#/facturas/pagar-servicios-publicos`
- El portal es una aplicación Angular de una sola página.
- El inicio de sesión utiliza Azure AD B2C. La aplicación considera que no hay sesión iniciada cuando la URL contiene `b2c.epm.com.co`, `login.microsoftonline` o `login.live.com`, cuando hay un campo `#signInName` o de contraseña visible, o cuando el texto de la página contiene `Regístrate o inicia sesión`.

La información proviene de la revisión de los paquetes JavaScript públicos servidos por el portal. No se ha validado el flujo completo con credenciales reales ni con facturas reales.

## Selectores de EPM usados por la aplicación

Los selectores se definen en `app/services/epm.py`.

### Campo de contrato

Se prueban en orden, con el primero visible:

1. `#numeroContrato input:visible`
2. `input#numeroContrato:visible`
3. `input[name='numeroContrato']:visible`
4. `epm-input#numeroContrato input:visible`
5. `app-card-consulta-factura input[type='text']:visible`

### Botón Consultar

1. `#consultarFactura button:visible`
2. `button#consultarFactura:visible`
3. `#consultarFactura:visible`
4. `app-card-consulta-factura button:has-text('Consultar'):visible`
5. `app-card-consulta-factura epm-button:has-text('Consultar'):visible`

### Resultados

- Tarjetas de factura: `app-card-factura:visible`.
- Una tarjeta corresponde al contrato cuando sus dígitos contienen el contrato consultado.
- Botón de descarga dentro de la tarjeta: `button[aria-label='Descargar factura']:visible`.
- Mensajes de "sin resultados": elementos `[role='alert']:visible`, `epm-notification:visible` o `.epm-notification:visible` cuyo texto coincida con expresiones como "no se encontró", "no hay facturas", "sin facturas", "contrato no encontrado" o "no existe factura".

### Detección de sesión iniciada

Se considera sesión iniciada cuando la URL no está en un dominio de inicio de sesión, no hay campos `#signInName` o de contraseña visibles, el texto no contiene "Regístrate o inicia sesión" y además:

- existe un elemento `app-card-consulta-factura:visible`, o
- el texto de la página contiene alguna de estas expresiones: "Servicios públicos", "Cerrar sesión", "Mis facturas" o "Panel".

### Descarga del PDF

La aplicación intenta tres vías alrededor del clic en el botón de descarga:

1. Evento `download` de la página y de cualquier ventana emergente que se abra.
2. Respuestas de red cuyo encabezado `content-type` contenga `pdf`, leídas con `respuesta.body()`.
3. Ventanas emergentes abiertas durante el clic: se escuchan para capturar descargas y se cierran al finalizar el intento.

El resultado se valida con `app/services/pdf_service.py`:

- la firma del archivo debe empezar por `%PDF-`;
- debe tener al menos dos páginas;
- el número de contrato debe aparecer en el texto extraíble, admitiendo separadores entre dígitos;
- se rechazan PDFs protegidos con contraseña.

## WhatsApp Web

- Dirección base: `https://web.whatsapp.com`
- Apertura de chat: `<url_base>/send?phone=<telefono>` con el teléfono en formato internacional sin signos, por ejemplo `573001112233`.
- La aplicación no pulsa el botón de enviar.

### Selectores de WhatsApp Web

Definidos en `app/services/whatsapp.py`.

- Sesión activa: presencia de `#pane-side` o `#main`.
- Código QR: `canvas[aria-label*='QR' i]:visible`, `canvas[aria-label*='código' i]:visible` o textos como "Vincular un dispositivo", "Escanea el código QR" o "Para usar WhatsApp Web".
- Cabecera del chat: `#main header:visible`. El texto de la cabecera se compara con el teléfono solicitado y también se verifica el parámetro `phone` de la URL.
- Teléfono rechazado: diálogos visibles o texto de la página que indiquen que el número compartido mediante la URL no es válido. En ese caso el cliente queda fallido sin preparar la vista previa.
- Botón Adjuntar: `button[aria-label='Adjuntar']`, `button[title='Adjuntar']`, `[aria-label='Adjuntar']`, `[title='Adjuntar']`, iconos `plus-rounded` o `plus`, y equivalentes en inglés (`Attach`).
- Opción del menú: texto `Fotos y videos`, `Photos & videos` o `Photos and videos`.
- Selección del archivo: se espera el evento de selector de archivos al pulsar la opción y se asigna el JPG con `set_files`.
- Campo de comentario: elementos `div[contenteditable='true']:visible` o `[contenteditable='true'][role='textbox']:visible`. Se prefiere el que tenga atributos `aria-label` o `aria-placeholder` con palabras como "comentario", "caption", "descripción" o "description".
- Botón para descartar la vista previa: botones visibles cuyo texto sea exactamente `Descartar`, `Discard`, `Salir` o `Leave`; también se pulsa Escape.
- Detección de Enter: se instala un listener de `keydown` en `window` que marca `window.__epmConfirmacionEnter` cuando la tecla es Enter sin Shift y sin composición de texto.

### Confirmación manual

La aplicación espera la confirmación con un ciclo que revisa el evento de omisión, el de detención, el botón de la interfaz y el detector de Enter. Cuando la persona confirma por Enter se registra `confirmado_enter`; cuando usa el botón se registra `confirmado_boton`. Ambos casos dejan el cliente en `confirmado_manualmente`.

## Cómo actualizar los selectores

1. Reproduzca el problema con una sesión manual en la ventana de Chromium.
2. Identifique el nuevo selector con las herramientas de desarrollo del navegador.
3. Actualice las constantes del automatizador correspondiente en `app/services/epm.py` o `app/services/whatsapp.py`.
4. Actualice las páginas HTML simuladas de `tests/integracion/simuladores.py` para que reflejen el cambio.
5. Ejecute `python -m pytest -q` y `python -m ruff check app tests main.py`.
6. Si el cambio afecta al portal, anote aquí el selector anterior, el nuevo y la fecha.

## Lo que no se hace

- No se inyectan scripts para resolver desafíos de Cloudflare, captchas ni controles de acceso.
- No se automatiza el inicio de sesión ni se piden credenciales.
- No se usan argumentos de navegador para ocultar la automatización.
- No se descargan facturas por fuera de la interfaz del portal.
