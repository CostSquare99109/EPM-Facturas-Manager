# Privacidad y manejo de datos

EPM Facturas Manager procesa datos personales de clientes (contratos, teléfonos, facturas) y sesiones de servicios en línea. Este documento describe qué guarda la aplicación, dónde lo guarda y qué recomendaciones aplican.

## Datos que guarda la aplicación

De forma predeterminada todo se guarda en `%LOCALAPPDATA%\EPMFacturas` del usuario de Windows que ejecuta el programa. La ubicación puede cambiarse con la variable de entorno `EPM_FACTURAS_DATOS` o con la opción `--datos DIRECTORIO`.

| Ruta | Contenido |
| --- | --- |
| `datos.db` | Base SQLite con ejecuciones, clientes (contrato, teléfono, estado, confirmación, rutas de archivos, error) y eventos. Las estadísticas se calculan a partir de estas tablas. |
| `config.json` | Mensaje de WhatsApp, URLs, canal de navegador, tiempos, DPI y referencia del último Excel utilizado (ruta, hoja y columnas seleccionadas). |
| `perfiles\epm` | Perfil de Chromium con las cookies y el almacenamiento local del portal EPM. |
| `perfiles\whatsapp` | Perfil de Chromium con la sesión de WhatsApp Web. |
| `facturas\ejecucion_XXXX\cliente_XXXXX\` | PDF descargado y JPG de la segunda página de cada cliente procesado. |
| `temporales\descargas_epm` | Descargas temporales de EPM; se limpian al iniciar una jornada. |
| `logs\aplicacion.log` | Registro rotativo de la aplicación. |

## Qué no guarda

- La aplicación no solicita contraseñas ni códigos de verificación y no los escribe en su base de datos, configuración ni registros. El inicio de sesión ocurre en la ventana visible del navegador.
- Los perfiles de navegador sí conservan las cookies, el almacenamiento local y las sesiones que el propio navegador guarda al iniciar sesión. Protéjalos como protegería una contraseña.
- No envía datos a servidores propios ni a servicios de terceros distintos de EPM y WhatsApp Web, con los que el navegador se comunica directamente.
- No incluye telemetría ni analítica.

## Sesiones de navegador

Los perfiles `perfiles\epm` y `perfiles\whatsapp` contienen sesiones iniciadas. Cualquier persona con acceso a esas carpetas y al equipo puede usar esas sesiones:

- No comparta la carpeta de datos ni la incluya en repositorios, copias públicas, correos o mensajería.
- Use una cuenta de Windows con contraseña o bloqueo automático.
- Si entrega o vende el equipo, elimine la carpeta de datos o cierre sesión en los servicios desde el navegador.

## Registros y sanitización

Los mensajes de error y los eventos se sanitizan antes de guardarse o mostrarse. Los contratos y teléfonos se reemplazan por versiones enmascaradas (por ejemplo, `***67` o `***233`) cuando aparecen en el texto del error; se contemplan las variantes del teléfono con y sin indicativo 57. En el texto libre no se reemplazan contratos de menos de tres dígitos para evitar sustituciones accidentales.

El registro de la aplicación (`logs\aplicacion.log`, rotativo de 1 MB con hasta 3 copias) contiene diagnósticos técnicos: marca de tiempo, nivel y trazas de excepciones de la interfaz, que pueden incluir rutas locales. No contiene credenciales. Los errores del procesamiento de cada cliente se guardan sanitizados en la base de datos.

El Excel original no se copia a la carpeta de datos; solo se guardan la ruta, la hoja y las letras de las columnas seleccionadas junto con los clientes importados.

## Repositorio y control de versiones

El repositorio debe ser privado. El archivo `.gitignore` excluye:

- `datos/`, `facturas/`, `perfiles/`, `temporales/`, `logs/`;
- bases SQLite (`*.db` y archivos auxiliares);
- `config.json` y variantes corruptas;
- archivos de Excel (`*.xlsx`, `*.xlsm`, `*.xls`), PDF, JPG y variables de entorno;
- compilaciones (`build/`, `dist/`) y cachés de Python.

Antes de cada `git add`, revise `git status` para confirmar que no aparecen archivos con datos reales. No agregue secretos, perfiles ni facturas ni siquiera en ramas privadas.

## Archivos de los clientes

Los PDF y JPG procesados quedan en la carpeta de facturas hasta que usted los elimine. Si solo necesita el historial de estados, puede borrar esas carpetas; las rutas guardadas en SQLite quedarán sin archivo asociado.

Para eliminar todos los datos locales, cierre la aplicación y borre la carpeta de datos (por ejemplo, `%LOCALAPPDATA%\EPMFacturas`). Esta acción es irreversible y elimina también las sesiones guardadas.

## Datos sintéticos en pruebas y diagnóstico

Las pruebas automatizadas y el autodiagnóstico usan exclusivamente datos sintéticos: contratos, teléfonos, PDF y Excel ficticios en directorios temporales. El autodiagnóstico no abre el portal EPM ni usa los datos reales de la carpeta de la aplicación.

## Obligaciones del usuario

El tratamiento de facturas y teléfonos de clientes puede estar sujeto a normas de protección de datos personales. Quien opera la aplicación debe contar con autorización para tratar esa información, limitar su uso a la finalidad prevista y aplicar medidas de seguridad razonables en el equipo y en las copias de respaldo.
