# Limitaciones y alcance

Este documento resume qué hace la aplicación, qué no hace y qué aspectos no se han podido verificar en un entorno real.

## Alcance funcional

EPM Facturas Manager apoya un flujo operativo concreto:

1. Registrar los clientes manualmente con contrato, propietario, inquilino y teléfono.
2. Consultar un contrato en Históricos Factura de EPM: omitir clientes con la factura más reciente pagada, contar los retrasos y descargar la factura en PDF.
3. Convertir la segunda página del PDF a JPG y leer el "Valor a pagar" con su color.
4. Preparar el mensaje con la imagen en WhatsApp Web.
5. Registrar la confirmación humana del envío.

La aplicación no interpreta el contenido de la factura, no calcula valores, no administra respuestas de los clientes y no corrige los datos capturados por la persona.

## Qué no hace la aplicación

- No envía mensajes de WhatsApp automáticamente ni programa envíos. La vista previa queda abierta para que la persona la revise y envíe.
- No pulsa el botón Enviar de WhatsApp Web.
- No verifica la entrega ni la lectura del mensaje. El estado `confirmado_manualmente` refleja la confirmación de la persona, no una confirmación del destinatario.
- No solicita, almacena ni escribe credenciales de EPM o WhatsApp.
- No evade Cloudflare, captchas, controles de acceso, autenticación de dos factores ni otras medidas de seguridad. Si el portal presenta un desafío de este tipo, el proceso no lo resuelve y se informa como error o tiempo agotado.
- No automatiza el inicio de sesión ni el escaneo del código QR.
- No garantiza compatibilidad con versiones futuras de EPM ni de WhatsApp Web.

## Aspectos no verificados en entorno real

El desarrollo se realizó en Termux (Android ARM64), donde no hay `tkinter`, Playwright para Python ni Windows. Por eso:

- La interfaz gráfica no se ha abierto todavía en Termux. Las pruebas de interfaz están escritas y se omiten automáticamente cuando no hay entorno gráfico; están preparadas para ejecutarse en el workflow de Windows.
- Las pruebas de integración con Playwright real usan páginas HTML locales que reproducen los selectores de EPM y WhatsApp Web. Se omiten en Termux y están preparadas para ejecutarse en el workflow de Windows.
- La compilación con PyInstaller y el autodiagnóstico del ejecutable están preparados para ejecutarse en el workflow de Windows; aún no se han ejecutado.
- No se ha validado la zona autenticada real de EPM ni la descarga de facturas reales. Los selectores se obtuvieron de los paquetes públicos del portal y de la interfaz pública de WhatsApp Web, pero el portal puede cambiar o comportarse distinto con una sesión real y datos reales.
- No se ha validado el flujo real de WhatsApp Web con una cuenta y un teléfono reales. El comportamiento del menú de adjuntar, del campo de comentario y de la detección de Enter puede variar según la versión, el idioma o las pruebas A/B de WhatsApp.

Cualquier uso con datos reales debe hacerse primero con un conjunto pequeño de clientes de prueba y bajo supervisión.

## Dependencia de selectores de terceros

La automatización localiza elementos por selectores CSS, atributos ARIA, textos visibles y estructura del DOM. EPM y WhatsApp Web son aplicaciones de terceros que cambian sin aviso. Si un selector deja de existir:

- La aplicación registra un error claro y, según el caso, marca el cliente como fallido o detiene la jornada por error de sesión.
- Es necesario actualizar los selectores en `app/services/epm.py` o `app/services/whatsapp.py` y las páginas simuladas de `tests/integracion/simuladores.py`.

Los detalles de los selectores están en [INVESTIGACION_PORTAL.md](INVESTIGACION_PORTAL.md).

## Confirmación por Enter

La detección de Enter se basa en un detector JavaScript instalado en la página de WhatsApp Web. Puede no detectar el Enter si:

- la persona envía el mensaje con el botón de WhatsApp en lugar de Enter;
- WhatsApp Web se recarga o cambia de página después de preparar la vista previa;
- el navegador no ejecuta el detector por un cambio de la página;
- la opción **Confirmar con Enter** está desactivada en Configuración.

En esos casos existe el botón **Confirmar envío manual**, que solo está activo mientras la aplicación espera confirmación. La aplicación muestra un aviso de confirmación antes de registrar el envío manual.

## PDFs de EPM

- Se asume que la factura tiene al menos dos páginas y que la segunda contiene el detalle que se desea compartir. Un PDF de una sola página se rechaza como incompleto.
- La validación comprueba la firma `%PDF`, el número de páginas y que el número de contrato aparezca en el texto extraíble. Un PDF escaneado solo como imagen podría no contener texto del contrato y ser rechazado.
- La validación de la imagen JPG comprueba que el archivo sea JPEG y que tenga contenido visible suficiente. No es un OCR ni una verificación semántica de la factura.
- En Históricos Factura la aplicación descarga el PDF de la primera fila (la factura más reciente) y lo valida. El estado de pago se lee de la columna "Pagado en": texto en la primera fila significa factura pagada; filas vacías consecutivas hacia abajo se cuentan como retrasos.
- El conteo de retrasos usa la página actual de la tabla (10 filas). Si todas las filas visibles estuvieran vacías, se cuenta lo que haya y se informa con el valor disponible.
- El precio se lee del texto de la segunda página cerca del rótulo "Valor a pagar" y su color se detecta por el color del texto y, como respaldo, por muestreo de píxeles. Si el portal cambia el formato del recuadro, la lectura puede fallar y la aplicación continúa con precio vacío (el color nunca bloquea el envío).

## Límites técnicos y operativos

- La aplicación usa SQLite local y un solo hilo de automatización. No está diseñada para ejecuciones concurrentes sobre la misma carpeta de datos.
- No hay firma digital del ejecutable. Windows SmartScreen puede mostrar una advertencia la primera vez.
- El paquete incluye Chromium, por lo que el ZIP y la carpeta descomprimida ocupan varios cientos de megabytes.
- El programa se diseñó para Windows 10/11 de 64 bits. No se ha probado en Windows 7/8, Linux ni macOS.
- La aplicación no es un servicio: si se cierra la ventana o se apaga el equipo, la jornada se interrumpe. Al reabrir se recuperan los clientes en proceso.
- El canal `msedge` o `chrome` depende de que esos navegadores estén instalados y permitan perfiles persistentes. El canal recomendado es `chromium`.
- El canal `chrome_real` abre el Google Chrome instalado como ventana normal y se conecta por un puerto de depuración solo local (`127.0.0.1`, puerto libre elegido por la aplicación) con el perfil propio de la aplicación (`perfiles\epm`); no use su perfil personal de Chrome con este canal. Al terminar la jornada la aplicación cierra esa ventana de Chrome. La verificación de Cloudflare sigue resolviéndola la persona al iniciar sesión; la aplicación no la evade.
- Los tiempos configurados son esperas máximas; una conexión lenta o un portal que responde despacio puede agotarlos. Auméntelos en Configuración si es necesario.

## Recomendaciones de operación

- Pruebe primero con dos o tres clientes registrados a mano, propios o de prueba.
- Revise cada vista previa de WhatsApp antes de enviar.
- No deje la jornada desatendida en la etapa de confirmación.
- Mantenga copias de seguridad de la carpeta de datos solo si aplica controles de acceso adecuados, porque contiene sesiones y facturas.
- Actualice la aplicación solo desde el repositorio del proyecto y verifique el SHA-256 del ZIP publicado.
