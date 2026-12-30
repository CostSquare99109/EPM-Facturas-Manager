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
- **Importar Excel**
- **Automatización EPM**
- **WhatsApp**
- **Historial**
- **Configuración**

La barra lateral muestra la jornada actual y su estado. En la parte superior de la página se muestra el título de la sección, y un indicador informa si hay una jornada en curso, pausada o deteniéndose.

Si al iniciar existen clientes que quedaron en estados intermedios por un cierre inesperado, la aplicación los recupera antes de abrir la ventana: vuelven a `pendiente` y sus ejecuciones pasan a `recuperada`.

## 2. Preparar el Excel

El archivo debe ser `.xlsx` o `.xlsm` (no se admite `.xls`) y contener una fila de encabezados y al menos una fila de datos. El archivo original no se modifica.

- La columna de contrato contiene el número de contrato de EPM, con o sin separadores (espacios, guiones o puntos). Se aceptan de 1 a 10 dígitos.
- La columna de teléfono contiene números móviles colombianos: 10 dígitos que empiecen por 3, o 12 dígitos con indicativo 57. Se toleran los prefijos `+` y `00` y signos como espacios, guiones y paréntesis. El número se guarda en formato internacional `57XXXXXXXXXX`.
- La hoja se elige en la aplicación; no es necesario que el archivo tenga una hoja con un nombre específico.

## 3. Importar Excel

1. Abra **Importar Excel**.
2. Pulse **Seleccionar archivo** y elija el archivo `.xlsx` o `.xlsm`.
3. Seleccione la hoja, la columna de contrato y la columna de teléfono. La aplicación intenta preseleccionar las columnas adecuadas según los encabezados.
4. Pulse **Analizar**. Se muestra la vista previa con las filas válidas y las que tienen errores.
5. Si no hay errores generales ni filas inválidas, pulse **Crear ejecución e importar**.

La importación se habilita únicamente cuando todas las filas son válidas. Si hay filas con errores, corrija el Excel y repita el análisis; no se guarda ninguna fila hasta que todas sean válidas. Los duplicados de contrato o de teléfono se marcan como error en todas las filas afectadas.

La importación crea una ejecución nueva y la convierte en la ejecución seleccionada. La selección anterior permanece en el historial.

## 4. Configuración

Antes de la primera jornada revise **Configuración**:

- **Mensaje de WhatsApp**: admite únicamente los campos `{contrato}` y `{telefono}`. No se permiten otros campos, formatos ni conversiones.
- **URLs**: direcciones `https://` del portal de EPM y de WhatsApp Web.
- **Canal de navegador**: `chromium` usa Chromium incluido en el paquete; `msedge` y `chrome` usan el navegador instalado en el equipo. Se recomienda Chromium incluido.
- **DPI de la imagen**: resolución de la conversión de la segunda página a JPG (72 a 300).
- **Tiempos**: esperas máximas de inicio de sesión, descarga, chat y resultado de EPM, y número de reintentos de consulta.
- **Confirmar con Enter**: habilita la detección de Enter en WhatsApp Web. Si se desactiva, la confirmación se realiza únicamente con el botón **Confirmar envío manual**.
- **Carpetas locales**: botones **Abrir** para la carpeta de datos, la de facturas (PDF y JPG), el perfil de EPM y el perfil de WhatsApp.

Pulse **Guardar cambios** para validar y guardar. **Restaurar predeterminados** carga los valores iniciales en el formulario; se aplican al guardar.

La sección **WhatsApp** muestra la vista previa del mensaje resultante para un cliente de la ejecución actual y los pasos del flujo de confirmación manual. También muestra la última vez que se verificó la sesión de cada servicio.

## 5. Automatización EPM

Abra **Automatización EPM** y pulse **Iniciar / Reanudar**. La aplicación pide confirmación y recuerda que:

- se abrirán dos ventanas del navegador configurado (Chromium incluido por defecto): EPM y WhatsApp Web;
- el inicio de sesión es manual;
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

### Inicio de sesión en EPM

La ventana de EPM se abre en el portal de Factura Web. Si no hay sesión activa, la aplicación muestra un aviso y espera hasta el tiempo configurado para que usted inicie sesión manualmente. El inicio de sesión puede incluir los pasos que exija el portal, incluidas verificaciones adicionales.

### Inicio de sesión en WhatsApp Web

La ventana de WhatsApp Web se abre en `https://web.whatsapp.com`. Si no hay sesión activa, la aplicación espera a que usted escanee el código QR. La sesión queda guardada en el perfil local de WhatsApp para próximas jornadas.

### Por cada cliente

1. Consulta del contrato en Factura Web.
2. Descarga del PDF y validación de firma, páginas y contrato.
3. Extracción de la segunda página y conversión a JPG.
4. Apertura del chat del teléfono en WhatsApp Web con la imagen adjunta.
5. Escritura del mensaje en el campo de comentario de la vista previa.
6. Espera de confirmación humana.

### Confirmación humana

La aplicación no pulsa el botón de enviar de WhatsApp. Usted revisa la imagen y el texto en WhatsApp Web y:

- pulsa Enter en WhatsApp Web para enviar el mensaje, o
- envía el mensaje con el botón de WhatsApp y luego pulsa **Confirmar envío manual** en la aplicación.

Si la detección de Enter está activa, la aplicación registra la confirmación por Enter. Si no lo detecta, el botón **Confirmar envío manual** permite continuar. El botón solo está activo mientras la aplicación espera confirmación y muestra un aviso antes de registrar la confirmación.

El estado `confirmado_manualmente` y la fecha de confirmación significan que la persona indicó que el envío se realizó. La aplicación no puede verificar la entrega ni la lectura del mensaje.

### Cuándo el cliente queda fallido

Un fallo propio del cliente (por ejemplo, contrato sin facturas, PDF inválido, error de WhatsApp para ese chat) deja el cliente en `fallido` con el detalle sanitizado y la jornada continúa con el siguiente. Un fallo de sesión, de inicio del navegador o el cierre de una ventana deja el cliente en `pendiente`, detiene la jornada con estado `error_sesion` y muestra el aviso correspondiente.

## 6. Clientes

La sección **Clientes** muestra los clientes de la ejecución seleccionada con fila de Excel, contrato, teléfono, estado, confirmación, fecha de confirmación, última actualización y detalle o error.

- Filtro por estado.
- Selección de un cliente para ver su detalle.
- **Abrir PDF**, **Abrir JPG** y **Abrir carpeta** para revisar los archivos locales del cliente seleccionado.
- **Actualizar** recarga la lista.

Los archivos se guardan en `facturas\ejecucion_XXXX\cliente_XXXXX\` dentro de la carpeta de datos, con nombres `contrato_<contrato>.pdf` y `contrato_<contrato>_pagina2.jpg`.

## 7. Historial

La sección **Historial** lista las ejecuciones con número, fecha de creación, archivo, hoja, estado, total, confirmados, fallidos y omitidos. Al seleccionar una ejecución se muestran sus eventos: inicio, sesión verificada, fallos, confirmaciones manuales, omisiones y cierre.

- **Usar esta ejecución** cambia la ejecución seleccionada para Panel general, Clientes y Automatización.
- **Ver clientes** abre la lista de clientes de la ejecución.
- **Abrir carpeta de datos** abre la carpeta local de la aplicación.
- **Actualizar** recarga la lista de ejecuciones.

## 8. Panel general (Dashboard)

El Panel general muestra las tarjetas de la ejecución seleccionada: total de clientes, confirmados manualmente, pendientes, en proceso, facturas descargadas, imágenes JPG listas, fallidos y omitidos; además de la barra de progreso, la información de la ejecución y los últimos eventos.

## 9. Recuperación de ejecuciones interrumpidas

Si la aplicación se cierra de forma inesperada, al volver a abrirla se recuperan los clientes que hayan quedado en estados intermedios:

- los clientes en estados intermedios, incluido `esperando_confirmacion`, vuelven a `pendiente` con un aviso de recuperación;
- sus ejecuciones pasan a `recuperada`.

Los clientes ya confirmados, omitidos o fallidos conservan su estado. Los archivos PDF y JPG que ya se hubieran guardado permanecen en su carpeta y se sobrescriben cuando el cliente se procesa de nuevo.

## 10. Autodiagnóstico y opciones de línea de comandos

Desde una terminal en la carpeta del ejecutable:

```powershell
EPMFacturas.exe --version --reporte version.txt
EPMFacturas.exe --autodiagnostico --reporte reporte.txt
EPMFacturas.exe --autodiagnostico --navegador --reporte reporte.txt
```

El ejecutable no abre ventana de consola: el resultado de `--version` y del autodiagnóstico se escribe en el archivo indicado con `--reporte`. La versión también aparece en la parte inferior de la barra lateral de la aplicación.

El autodiagnóstico verifica dependencias, SQLite, Excel y conversión PDF a JPG con datos sintéticos en un directorio temporal propio. Con `--navegador` inicia Chromium en modo headless. No usa datos reales ni abre el portal EPM. El reporte termina con `Resultado: CORRECTO` o `Resultado: CON FALLOS`.

Otras opciones:

- `--datos DIRECTORIO`: usa una carpeta de datos distinta al iniciar la aplicación. El autodiagnóstico no usa esta opción porque siempre trabaja en un directorio temporal.
- `--reporte ARCHIVO`: escribe la salida del comando en un archivo UTF-8.

## 11. Solución de problemas

| Síntoma | Qué revisar |
| --- | --- |
| El botón Iniciar / Reanudar está deshabilitado | Se necesita una ejecución seleccionada con clientes pendientes y que no haya una jornada activa. Importe un Excel o seleccione una ejecución con pendientes en Historial. |
| No aparece la ventana de EPM o WhatsApp | La aplicación abre el navegador configurado. Si eligió Edge o Chrome, verifique que esté instalado o vuelva a `chromium`. |
| Tiempo agotado esperando inicio de sesión | Inicie sesión manualmente en la ventana abierta dentro del tiempo configurado o aumente la espera en Configuración. |
| No se encontró el campo de contrato | El portal pudo cambiar sus selectores. Revise `docs/INVESTIGACION_PORTAL.md` y los registros. |
| EPM no devolvió facturas descargables | El contrato puede no tener facturas disponibles o el portal puede mostrar un mensaje distinto. Verifique el contrato y la sesión. |
| El PDF descargado no supera la validación | El archivo puede estar incompleto o no corresponder al contrato. El cliente queda fallido y puede reintentarse. |
| No se pudo adjuntar la imagen | WhatsApp Web pudo cambiar el menú de adjuntar o no había sesión activa. Revise la ventana abierta. |
| El mensaje no quedó escrito | El campo de comentario de la vista previa pudo cambiar. Revise el registro de la jornada. |
| El botón Confirmar envío manual está deshabilitado | Solo se habilita mientras la aplicación espera la confirmación de un cliente y no hay una detención solicitada. |
| No se detecta el Enter | Use **Confirmar envío manual** después de enviar el mensaje. |
| La aplicación se cerró inesperadamente | Ábrala de nuevo: los clientes en curso se recuperan. Revise `logs\aplicacion.log` y el Historial. |
| Windows muestra SmartScreen | El ejecutable no tiene firma digital. Verifique el hash SHA-256 publicado junto al ZIP. |
