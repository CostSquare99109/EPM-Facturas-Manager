import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pymupdf
import pytest


def requerir_playwright():
    from app.services.navegador import cargar_playwright

    try:
        return cargar_playwright()
    except Exception as exc:
        pytest.skip(f"Playwright no disponible en este entorno: {exc}")


HTML_INICIO = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>Portal EPM simulado</title>
</head>
<body>
  <h1>Bienvenido al portal de EPM</h1>
  <p>Inicie sesión para continuar.</p>
</body>
</html>
"""


def html_historicos(configuracion):
    contratos = json.dumps(configuracion.get("contratos", ["1234567", "7654321"]))
    pagados = json.dumps(sorted(configuracion.get("pagados", ())))
    retrasos = json.dumps(configuracion.get("retrasos", {}))
    return """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>Ver mis históricos - simulado</title>
<style>
  body { font-family: sans-serif; }
  epm-select, epm-button { display: block; margin: 8px 0; }
  app-custom-epm-table { display: block; margin-top: 12px; }
  table { border-collapse: collapse; width: 100%; }
  th, td { border: 1px solid #999; padding: 4px 8px; font-size: 13px; }
  .oculto { display: none; }
</style>
</head>
<body>
  <h1>Ver mis históricos</h1>
  <app-formulario-historicos>
    <div class="cardSeletcTypeConsulta">
      <label>Selecciona el tipo de consulta</label>
      <epm-select formControlName="tipoFactura" id="tipoFactura">
        <option value="">Seleccione</option>
        <option value="1">Facturas Inscritas</option>
        <option value="2">Otras Facturas</option>
      </epm-select>
    </div>
    <div id="bloqueContrato" class="oculto">
      <label>Seleccionar factura</label>
      <epm-select formControlName="numeroBusqueda" id="numeroBusqueda"></epm-select>
    </div>
    <epm-button id="consultar" disabled>Consultar</epm-button>
  </app-formulario-historicos>
  <div id="resultados"></div>
  <script>
    const CONTRATOS = __CONTRATOS__;
    const PAGADOS = new Set(__PAGADOS__);
    const RETRASOS = __RETRASOS__;
    const bloqueContrato = document.getElementById('bloqueContrato');
    const selectorContrato = document.getElementById('numeroBusqueda');
    const botonConsultar = document.getElementById('consultar');
    const resultados = document.getElementById('resultados');
    const tipoFactura = document.getElementById('tipoFactura');
    tipoFactura.addEventListener('change', () => {
      if (tipoFactura.value === '1') {
        bloqueContrato.classList.remove('oculto');
        selectorContrato._sincronizar(
          CONTRATOS.map((contrato) => ({ value: contrato, text: contrato + ' - Servicios públicos' }))
        );
        selectorContrato.value = '';
      } else {
        bloqueContrato.classList.add('oculto');
        selectorContrato.value = '';
      }
      actualizarBoton();
    });
    selectorContrato.addEventListener('change', actualizarBoton);
    selectorContrato.addEventListener('epmChange', actualizarBoton);
    selectorContrato.addEventListener('epmInput', actualizarBoton);
    function actualizarBoton() {
      const valido = tipoFactura.value === '1' && selectorContrato.value !== '';
      if (valido) {
        botonConsultar.removeAttribute('disabled');
      } else {
        botonConsultar.setAttribute('disabled', '');
      }
    }
    botonConsultar.addEventListener('epmClick', () => {
      if (botonConsultar.hasAttribute('disabled')) {
        return;
      }
      const contrato = selectorContrato.value;
      resultados.innerHTML = '';
      const tabla = document.createElement('app-custom-epm-table');
      tabla.innerHTML = crearTabla(contrato);
      resultados.appendChild(tabla);
    });
    function crearTabla(contrato) {
      const filas = 10;
      const pagada = PAGADOS.has(contrato);
      const vacias = pagada ? 0 : Math.max(1, RETRASOS[contrato] || 1);
      let cuerpo = '';
      for (let indice = 0; indice < filas; indice += 1) {
        let pagadoEn = '';
        if (indice === 0 && pagada) {
          pagadoEn = '01/12/2026';
        } else if (indice >= vacias && !pagada) {
          pagadoEn = '01/11/2026';
        }
        const botonPdf = indice === 0
          ? '<div><button aria-label="Abrir documento" type="button">PDF</button></div>'
          : '';
        cuerpo += '<tr>' +
          '<td>' + (12 - indice) + '/2026</td>' +
          '<td>F-' + (100 - indice) + '</td>' +
          '<td>$ 156.789,00</td>' +
          '<td>—</td>' +
          '<td>' + pagadoEn + '</td>' +
          '<td>—</td>' +
          '<td>' + botonPdf + '</td>' +
          '</tr>';
      }
      return '<table aria-label="table">' +
        '<thead><tr>' +
        '<th>Año/mes</th><th>Número factura</th><th>Valor factura</th>' +
        '<th>Pago sin recargo</th><th>Pagado en</th><th>Fecha de pago</th>' +
        '<th>Descargar PDF</th>' +
        '</tr></thead><tbody>' + cuerpo + '</tbody></table>';
    }
    resultados.addEventListener('click', (evento) => {
      const boton = evento.target.closest('button[aria-label="Abrir documento"]');
      if (!boton) {
        return;
      }
      const contrato = selectorContrato.value;
      window.open(location.origin + '/factura.pdf?contrato=' + contrato, '_blank');
    });
  </script>
  <script>
    class EpmSelectSim extends HTMLElement {
      constructor() {
        super();
        this.attachShadow({ mode: 'open' });
        this.shadowRoot.innerHTML = '<style>select{width:100%}</style><div class="epm-select"><select></select></div>';
        this._select = this.shadowRoot.querySelector('select');
        this.value = '';
        this._select.addEventListener('change', () => {
          this.value = this._select.value;
          this.dispatchEvent(new CustomEvent('change', { bubbles: true }));
          this.dispatchEvent(new CustomEvent('epmChange', { bubbles: true }));
          this.dispatchEvent(new CustomEvent('epmInput', { bubbles: true }));
        });
      }
      connectedCallback() {
        this._sincronizar(
          Array.from(this.querySelectorAll(':scope > option')).map((opcion) => ({
            value: opcion.value,
            text: opcion.textContent,
          }))
        );
      }
      _sincronizar(opciones) {
        this._select.innerHTML = '';
        for (const opcion of opciones) {
          const copia = document.createElement('option');
          copia.value = opcion.value;
          copia.textContent = opcion.text;
          this._select.appendChild(copia);
        }
      }
      set value(valor) {
        this._select.value = valor;
        this._valor = valor;
      }
      get value() {
        return this._valor || '';
      }
    }
    customElements.define('epm-select', EpmSelectSim);
    class EpmButtonSim extends HTMLElement {
      constructor() {
        super();
        this.attachShadow({ mode: 'open' });
        this.shadowRoot.innerHTML =
          '<style>button{width:100%;height:100%;min-height:32px}</style>' +
          '<button type="button"><slot></slot></button>';
        this._boton = this.shadowRoot.querySelector('button');
        this._boton.addEventListener('click', () => {
          if (this.hasAttribute('disabled')) {
            return;
          }
          this.dispatchEvent(new CustomEvent('epmClick', { bubbles: true }));
        });
      }
      connectedCallback() {
        this._observador = new MutationObserver(() => this._actualizarDisabled());
        this._observador.observe(this, { attributes: true, attributeFilter: ['disabled'] });
        this._actualizarDisabled();
      }
      _actualizarDisabled() {
        if (this.hasAttribute('disabled')) {
          this._boton.setAttribute('disabled', '');
        } else {
          this._boton.removeAttribute('disabled');
        }
      }
    }
    customElements.define('epm-button', EpmButtonSim);
  </script>
</body>
</html>
""".replace("__CONTRATOS__", contratos).replace("__PAGADOS__", pagados).replace("__RETRASOS__", retrasos)


HTML_WHATSAPP = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>WhatsApp simulado</title>
<style>
  #main { display: none; }
  #main.visible { display: block; }
  .oculto { display: none; }
</style>
</head>
<body>
  <div id="pane-side"></div>
  <div id="main">
    <header id="cabecera"></header>
    <div id="acciones">
      <button aria-label="Adjuntar" type="button" id="adjuntar">Adjuntar</button>
      <div id="menu" class="oculto">
        <button id="fotos" type="button">Fotos y videos</button>
      </div>
      <input id="archivo" type="file" accept="image/*" class="oculto">
    </div>
    <div id="vista-previa" class="oculto">
      <div id="campo" contenteditable="true" role="textbox"
        aria-label="Comentario" aria-placeholder="Escribe un comentario"></div>
      <button id="descartar" type="button">Descartar</button>
    </div>
  </div>
  <script>
    const TELEFONO_AUTO_ENTER = '__TELEFONO_AUTO__';
    const parametros = new URLSearchParams(location.search);
    const telefono = (parametros.get('phone') || '').replace(/\\D/g, '');
    const main = document.getElementById('main');
    if (location.pathname.endsWith('/send') && telefono) {
      main.classList.add('visible');
      document.getElementById('cabecera').textContent =
        '+57 ' + telefono.slice(2, 5) + ' ' + telefono.slice(5, 8) + ' ' + telefono.slice(8);
    } else {
      document.getElementById('pane-side').style.display = 'block';
    }
    document.getElementById('adjuntar').addEventListener('click', () => {
      document.getElementById('menu').classList.remove('oculto');
    });
    document.getElementById('fotos').addEventListener('click', () => {
      document.getElementById('archivo').click();
    });
    let intervaloEnter = null;
    document.getElementById('archivo').addEventListener('change', () => {
      document.getElementById('vista-previa').classList.remove('oculto');
      document.getElementById('menu').classList.add('oculto');
      document.getElementById('campo').focus();
      if (
        TELEFONO_AUTO_ENTER !== '' &&
        telefono === TELEFONO_AUTO_ENTER &&
        !intervaloEnter
      ) {
        intervaloEnter = setInterval(() => {
          if (!document.getElementById('vista-previa').classList.contains('oculto')) {
            window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
          }
        }, 400);
      }
    });
    document.getElementById('descartar').addEventListener('click', () => {
      document.getElementById('vista-previa').classList.add('oculto');
      document.getElementById('campo').textContent = '';
    });
  </script>
</body>
</html>
"""


def crear_pdf_factura(contrato="1234567", color_verde=True):
    documento = pymupdf.open()
    portada = documento.new_page()
    portada.insert_text((72, 72), "EPM Factura de servicios publicos", fontsize=16)
    portada.insert_text((72, 110), f"Contrato: {contrato}", fontsize=12)
    detalle = documento.new_page()
    detalle.insert_text((60, 60), "Detalle de facturacion EPM", fontsize=16)
    for linea in range(1, 38):
        texto = (
            f"Linea {linea:02d}  Concepto de consumo energia   "
            f"valor unitario 1234,56   subtotal 98765,43   contrato {contrato}"
        )
        detalle.insert_text((50, 60 + linea * 20), texto, fontsize=10)
    detalle.insert_text((400, 700), "Valor a pagar", fontsize=10, color=(0, 0, 0))
    color = (0, 0.5, 0) if color_verde else (0.8, 0, 0)
    detalle.insert_text((470, 730), "$ 156.789,00", fontsize=14, color=color)
    datos = documento.tobytes()
    documento.close()
    return datos


def html_whatsapp(telefono_auto_enter=""):
    return HTML_WHATSAPP.replace("'__TELEFONO_AUTO__'", json.dumps(str(telefono_auto_enter or "")))


class ServidorEPM:
    def __init__(self, fabrica_pdf=crear_pdf_factura, configuracion=None):
        self.fabrica_pdf = fabrica_pdf
        self.configuracion = configuracion or {}
        simulador = self

        class Manejador(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, formato, *args):
                pass

            def do_GET(self):
                destino = urlparse(self.path)
                if destino.path.endswith("/factura.pdf"):
                    consulta = parse_qs(destino.query)
                    contrato = (consulta.get("contrato") or ["1234567"])[0]
                    cuerpo = simulador.fabrica_pdf(contrato)
                    tipo = "application/pdf"
                    disposicion = 'attachment; filename="factura.pdf"'
                elif destino.path.startswith("/inicio"):
                    cuerpo = HTML_INICIO.encode("utf-8")
                    tipo = "text/html; charset=utf-8"
                    disposicion = None
                else:
                    cuerpo = html_historicos(simulador.configuracion).encode("utf-8")
                    tipo = "text/html; charset=utf-8"
                    disposicion = None
                self.send_response(200)
                self.send_header("Content-Type", tipo)
                if disposicion:
                    self.send_header("Content-Disposition", disposicion)
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)

        self._servidor = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
        self._hilo = threading.Thread(target=self._servidor.serve_forever, daemon=True)

    @property
    def url(self):
        return f"http://127.0.0.1:{self._servidor.server_address[1]}"

    def iniciar(self):
        self._hilo.start()

    def cerrar(self):
        self._servidor.shutdown()
        self._servidor.server_close()
        self._hilo.join(timeout=5)


def instalar_rutas_whatsapp(pagina, telefono_auto_enter=""):
    html = html_whatsapp(telefono_auto_enter)

    def manejador(ruta):
        ruta.fulfill(
            status=200,
            headers={"content-type": "text/html; charset=utf-8"},
            body=html,
        )

    pagina.route("https://whatsapp.test/**", manejador)