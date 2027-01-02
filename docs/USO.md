# Guía de uso

Esta guía describe el manejo de EPM Facturas Manager desde el paquete portable de Windows.

## 1. Primer inicio

1. Descomprima el paquete en una carpeta con permisos de escritura.
2. Ejecute `EPMFacturas.exe`.
3. Windows puede mostrar un aviso de SmartScreen porque el ejecutable no está firmado digitalmente. Verifique que el archivo proviene del artefacto del repositorio y elija ejecutarlo de todos modos si confía en el origen.
4. La aplicación crea sus datos en `%LOCALAPPDATA%\EPMFacturas` y abre la ventana principal.

La barra lateral contiene siete secciones:

- **Panel general** (Dashboard)
- **Clientes**
- **Clientes (alta manual)**
- **Automatización EPM**
- **WhatsApp**
- **Historial**
- **Configuración**

La barra lateral muestra la jornada actual y su estado. En la parte superior de la página se muestra el título de la sección, y un indicador informa si hay una jornada en curso, pausada o deteniéndose.

Si al iniciar existen clientes que quedaron en estados intermedios por un cierre inesperado, la aplicación los recupera antes de abrir la ventana: vuelven a `pendiente` y sus ejecuciones pasan a `recuperada`.

## 2. Registrar clientes (alta manual)

1. Abra **Clientes (alta manual)**.
2. Capture el **Número de contrato (EPM)**, con o sin separadores (espacios, guiones o puntos); se aceptan de 1 a 10 dígitos.
3. Capture el **Nombre del propietario** y el **Nombre del inquilino**; ambos son obligatorios y se usan en el mensaje de WhatsApp.
4. Capture el **Número de teléfono del inquilino**: números móviles colombianos de 10 dígitos que empiecen por 3, o 12 dígitos con indicativo 57. Se toleran los prefijos `+` y `00` y signos como espacios, guiones y paréntesis. El número se guarda en formato internacional `57XXXXXXXXXX`.
5. Pulse **Agregar cliente**. El cliente queda en la tabla de la página; puede seleccionarlo para editarlo o eliminarlo antes de iniciar.
6. Al terminar, pulse **Iniciar jornada** para crear la ejecución con los clientes listados.

No se permiten contratos duplicados en la lista. Crear la ejecución la convierte en la ejecución seleccionada; la selección anterior permanece en el historial.

## 3. Configuración

Antes de la primera jornada revise **Configuración**:

- **Mensaje de WhatsApp**: admite los campos `{contrato}`, `{telefono}`, `{propietario}`, `{inquilino}`, `{mes_actual}` y `{mes_pasado}`. Los meses se calculan con la fecha local: `{mes_actual}` es el mes en curso y `{mes_pasado}` el mes anterior (cruzando año si corresponde). No se permiten otros campos, formatos ni conversiones.
- **URLs**: direcciones `https://` del portal de EPM y de WhatsApp Web.
- **Canal de navegador**: `chromium` usa Chromium incluido en el paquete; `msedge` y `chrome` usan el navegador instalado lanzado por la aplicación; `chrome_real` abre una ventana normal de Google Chrome instalado (sin banderas de automatización) y la aplicación se conecta a ella por un puerto local de depuración (`127.0.0.1`) para continuar tras su inicio de sesión manual. Use `chrome_real` si Cloudflare bloquea el inicio de sesión en los demás canales; no cierre esa ventana de Chrome durante la jornada. Se recomienda Chromium incluido en uso normal.
- **DPI de la imagen**: resolución de la conversión de la segunda página a JPG (72 a 300).
- **Tiempos**: esperas máximas de inicio de sesión, descarga, chat y resultado de EPM, y número de reintentos de consulta.
- **Confirmar con Enter**: habilita la detección de Enter en WhatsApp Web. Si se desactiva, la confirmación se realiza únicamente con el botón **Confirmar envío manual**.
- **Carpetas locales**: botones **Abrir** para la carpeta de datos, la de facturas (PDF y JPG), el perfil de EPM y el perfil de WhatsApp.

Pulse **Guardar cambios** para validar y guardar. **Restaurar predeterminados** carga los valores iniciales en el formulario; se aplican al guardar.

La sección **WhatsApp** muestra la vista previa del mensaje resultante para un cliente de la ejecución actual y los pasos del flujo de confirmación manual. También muestra la última vez que se verificó la sesión de cada servicio.

## 4. Automatización EPM

Abra **Automatización EPM** y pulse **Iniciar / Reanudar**. La aplicación pide confirmación y recuerda que:

- se abrirán dos ventanas del navegador configurado (Chromium incluido por defecto): EPM y WhatsApp Web;
- el inicio de sesión es manual;
- en la ventana de EPM debe elegir el tipo de consulta "Facturas Inscritas" cuando aparezca el formulario de Históricos;
- la aplicación no envía mensajes por sí sola;
- la confirmación es humana.

Durante la jornada puede usar:

| Botón | Efecto |
| --- | --- |
| **Iniciar / Reanudar** | Inicia una jornada nueva o retoma una ejecución detenida que tiene clientes pendientes. |
| **Pausar** | Detiene el avance antes de iniciar el siguiente cliente; la operación en curso continúa. |
| **Reanudar** | Continúa la jornada pausada. |
| **Saltar cliente** | Marca el cliente en curso para omitirlo. La omisión se aplica en el siguiente punto de control (la espera de confirmación): descarta la vista previa sin enviar y pasa al siguiente cliente. Si se pulsa durante la consulta o la preparación, el cliente se omite al llegar a la confirmación. |
| **Detener** | Pide confirmación y detiene la jornada. El cliente en curso vuelve a `pendiente` y la vista previa se descarta; los clientes ya confirmados, omitidos o fallidos no se modifican. |
| **Confirmar envío manual** | Registra la confirmación humana cuando usted ya envió el mensaje y la aplicación no detectó el Enter. Pide un aviso de confirmación y solo está activo durante la espera de confirmación. |
| **Reintentar fallidos** | Devuelve a `pendiente` los clientes en estado `fallido` de la ejecución seleccionada y abre el diálogo para iniciar una jornada nueva. Solo está activo si no hay una jornada en curso y existen fallidos. |

### Inicio de sesión y consulta en EPM

La ventana de EPM se abre en Históricos Factura (`#/panelUsuario/historico-factura`). Si no hay sesión activa, la aplicación muestra un aviso y espera hasta el tiempo configurado para que usted inicie sesión manualmente; el inicio de sesión puede incluir los pasos que exija el portal, incluidas verificaciones adicionales.

Con la sesión iniciada, el formulario pide el tipo de consulta: elija **Facturas Inscritas**. La aplicación espera a que aparezca el selector de factura y, por cada cliente, selecciona el contrato en "Seleccionar factura", pulsa **Consultar** y analiza la tabla de resultados. Si el portal no muestra facturas para el contrato, el cliente queda fallido y la jornada continúa.

### Inicio de sesión en WhatsApp Web

La ventana de WhatsApp Web se abre en `https://web.whatsapp.com`. Si no hay sesión activa, la aplicación espera a que usted escanee el código QR. La sesión queda guardada en el perfil local de WhatsApp para próximas jornadas.

### Por cada cliente

1. Consulta del contrato en Históricos Factura.
2. Si la primera fila tiene texto en "Pagado en", la factura más reciente está paga: el cliente queda en `factura_pagada` ("Factura Pagada"), no se descarga ni se prepara mensaje y se pasa al siguiente cliente.
3. Si la primera fila está vacía, se cuentan las filas vacías consecutivas hacia abajo hasta la primera con texto; ese número son los retrasos y se guarda solo en la aplicación (no se envía en el mensaje).
4. Descarga del PDF de la factura más reciente desde la tabla y validación de firma, páginas y contrato.
5. Extracción de la segunda página, conversión a JPG y lectura del "Valor a pagar": el precio se muestra en la interfaz y en rojo cuando el PDF lo muestra en rojo (el color no bloquea el envío).
6. Apertura del chat del teléfono en WhatsApp Web con la imagen adjunta.
7. Escritura del mensaje en el campo de comentario de la vista previa.
8. Espera de confirmación humana.

### Confirmación humana

La aplicación no pulsa el botón de enviar de WhatsApp. Usted revisa la imagen y el texto en WhatsApp Web y:

- pulsa Enter en WhatsApp Web para enviar el mensaje, o
- envía el mensaje con el botón de WhatsApp y luego pulsa **Confirmar envío manual** en la aplicación.

Si la detección de Enter está activa, la aplicación registra la confirmación por Enter. Si no lo detecta, el botón **Confirmar envío manual** permite continuar. El botón solo está activo mientras la aplicación espera confirmación y muestra un aviso antes de registrar la confirmación.

El estado `confirmado_manualmente` y la fecha de confirmación significan que la persona indicó que el envío se realizó. La aplicación no puede verificar la entrega ni la lectura del mensaje.

### Cuándo el cliente queda fallido

Un fallo propio del cliente (por ejemplo, contrato sin facturas, PDF inválido, error de WhatsApp para ese chat) deja el cliente en `fallido` con el detalle sanitizado y la jornada continúa con el siguiente. Un fallo de sesión, de inicio del navegador o el cierre de una ventana deja el cliente en `pendiente`, detiene la jornada con estado `error_sesion` y muestra el aviso correspondiente.

## 5. Clientes

La sección **Clientes** muestra los clientes de la ejecución seleccionada con fila, contrato, teléfono, retrasos, precio, estado, confirmación, fecha de confirmación, última actualización y detalle o error. El precio se muestra en rojo cuando la factura lo muestra en rojo; los retrasos solo se ven en la aplicación.

- Filtro por estado.
- Selección de un cliente para ver su detalle.
- **Abrir PDF**, **Abrir JPG** y **Abrir carpeta** para revisar los archivos locales del cliente seleccionado.
- **Actualizar** recarga la lista.

Los archivos se guardan en `facturas\ejecucion_XXXX\cliente_XXXXX\` dentro de la carpeta de datos, con nombres `contrato_<contrato>.pdf` y `contrato_<contrato>_pagina2.jpg`.

## 6. Historial

La sección **Historial** lista las ejecuciones con número, fecha de creación, estado, total, confirmados, pagadas, fallidos y omitidos. Al seleccionar una ejecución se muestran sus eventos: inicio, sesión verificada, facturas pagadas, fallos, confirmaciones manuales, omisiones y cierre.

- **Usar esta ejecución** cambia la ejecución seleccionada para Panel general, Clientes y Automatización.
- **Ver clientes** abre la lista de clientes de la ejecución.
- **Abrir carpeta de datos** abre la carpeta local de la aplicación.
- **Actualizar** recarga la lista de ejecuciones.

## 7. Panel general (Dashboard)

El Panel general muestra las tarjetas de la ejecución seleccionada: total de clientes, confirmados manualmente, pendientes, en proceso, facturas descargadas, imágenes JPG listas, facturas pagadas, fallidos y omitidos; además de la barra de progreso, la información de la ejecución y los últimos eventos.

## 8. Recuperación de ejecuciones interrumpidas

Si la aplicación se cierra de forma inesperada, al volver a abrirla se recuperan los clientes que hayan quedado en estados intermedios:

- los clientes en estados intermedios, incluido `esperando_confirmacion`, vuelven a `pendiente` con un aviso de recuperación;
- sus ejecuciones pasan a `recuperada`.

Los clientes ya confirmados, omitidos o fallidos conservan su estado. Los archivos PDF y JPG que ya se hubieran guardado permanecen en su carpeta y se sobrescriben cuando el cliente se procesa de nuevo.

## 9. Autodiagnóstico y opciones de línea de comandos

Desde una terminal en la carpeta del ejecutable:

```powershell
EPMFacturas.exe --version --reporte version.txt
EPMFacturas.exe --autodiagnostico --reporte reporte.txt
EPMFacturas.exe --autodiagnostico --navegador --reporte reporte.txt
```

El ejecutable no abre ventana de consola: el resultado de `--version` y del autodiagnóstico se escribe en el archivo indicado con `--reporte`. La versión también aparece en la parte inferior de la barra lateral de la aplicación.

El autodiagnóstico verifica dependencias, SQLite y conversión PDF a JPG con datos sintéticos en un directorio temporal propio. Con `--navegador` inicia Chromium en modo headless. No usa datos reales ni abre el portal EPM. El reporte termina con `Resultado: CORRECTO` o `Resultado: CON FALLOS`.

Otras opciones:

- `--datos DIRECTORIO`: usa una carpeta de datos distinta al iniciar la aplicación. El autodiagnóstico no usa esta opción porque siempre trabaja en un directorio temporal.
- `--reporte ARCHIVO`: escribe la salida del comando en un archivo UTF-8.

## 10. Solución de problemas

| Síntoma | Qué revisar |
| --- | --- |
| El botón Iniciar / Reanudar está deshabilitado | Se necesita una ejecución seleccionada con clientes pendientes y que no haya una jornada activa. Registre clientes en "Clientes (alta manual)" o seleccione una ejecución con pendientes en Historial. |
| No aparece la ventana de EPM o WhatsApp | La aplicación abre el navegador configurado. Si eligió Edge o Chrome, verifique que esté instalado o vuelva a `chromium`. |
| Tiempo agotado esperando inicio de sesión | Inicie sesión manualmente en la ventana abierta dentro del tiempo configurado o aumente la espera en Configuración. |
| No apareció el selector de factura | En la ventana de EPM elija el tipo de consulta "Facturas Inscritas"; la aplicación espera hasta que aparezca el selector de factura. |
| No se encontró el campo de contrato o la columna "Pagado en" | El portal pudo cambiar sus selectores. Revise `docs/INVESTIGACION_PORTAL.md` y los registros. |
| EPM no devolvió facturas descargables | El contrato puede no tener facturas disponibles o el portal puede mostrar un mensaje distinto. Verifique el contrato y la sesión. |
| El PDF descargado no supera la validación | El archivo puede estar incompleto o no corresponder al contrato. El cliente queda fallido y puede reintentarse. |
| No se pudo adjuntar la imagen | WhatsApp Web pudo cambiar el menú de adjuntar o no había sesión activa. Revise la ventana abierta. |
| El mensaje no quedó escrito | El campo de comentario de la vista previa pudo cambiar. Revise el registro de la jornada. |
| El botón Confirmar envío manual está deshabilitado | Solo se habilita mientras la aplicación espera la confirmación de un cliente y no hay una detención solicitada. |
| No se detecta el Enter | Use **Confirmar envío manual** después de enviar el mensaje. |
| La aplicación se cerró inesperadamente | Ábrala de nuevo: los clientes en curso se recuperan. Revise `logs\aplicacion.log` y el Historial. |
| Windows muestra SmartScreen | El ejecutable no tiene firma digital. Verifique el hash SHA-256 publicado junto al ZIP. |
