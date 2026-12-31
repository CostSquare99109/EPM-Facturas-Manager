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

HTML_EPM = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>Factura Web simulada</title>
<style>
  body { font-family: sans-serif; }
  app-card-consulta-factura { display: block; }
  app-card-factura { display: block; border: 1px solid #999; padding: 8px; margin-top: 8px; }
</style>
</head>
<body>
  <h1>Servicios públicos - Factura Web</h1>
  <app-card-consulta-factura>
    <label for="campoContrato">Contrato</label>
    <div id="numeroContrato"><input id="campoContrato" type="text" name="numeroContrato" aria-label="Número de contrato"></div>
    <button id="consultarFactura" type="button">Consultar</button>
  </app-card-consulta-factura>
  <div id="resultados"></div>
  <script>
    const boton = document.getElementById('consultarFactura');
    const campo = document.getElementById('campoContrato');
    const resultados = document.getElementById('resultados');
    boton.addEventListener('click', () => {
      const contrato = campo.value.replace(/\\D/g, '');
      resultados.innerHTML = '';
      if (!contrato) { return; }
      if (contrato === '9999999') {
        const alerta = document.createElement('div');
        alerta.setAttribute('role', 'alert');
        alerta.textContent = 'No se encontraron facturas para el contrato';
        resultados.appendChild(alerta);
        return;
      }
      const tarjeta = document.createElement('app-card-factura');
      const titulo = document.createElement('p');
      titulo.textContent = 'Factura del contrato ' + contrato;
      tarjeta.appendChild(titulo);
      const descargar = document.createElement('button');
      descargar.setAttribute('aria-label', 'Descargar factura');
      descargar.textContent = 'Descargar factura';
      descargar.addEventListener('click', () => {
        const enlace = document.createElement('a');
        enlace.href = 'factura.pdf?contrato=' + contrato;
        enlace.download = 'factura_' + contrato + '.pdf';
        document.body.appendChild(enlace);
        enlace.click();
        setTimeout(() => enlace.remove(), 1000);
      });
      tarjeta.appendChild(descargar);
      resultados.appendChild(tarjeta);
    });
  </script>
</body>
</html>
"""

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


def crear_pdf_factura(contrato="1234567"):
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
    datos = documento.tobytes()
    documento.close()
    return datos


def html_whatsapp(telefono_auto_enter=""):
    return HTML_WHATSAPP.replace("'__TELEFONO_AUTO__'", json.dumps(str(telefono_auto_enter or "")))


class ServidorEPM:
    def __init__(self, fabrica_pdf=crear_pdf_factura):
        self.fabrica_pdf = fabrica_pdf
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
                else:
                    cuerpo = HTML_EPM.encode("utf-8")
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
