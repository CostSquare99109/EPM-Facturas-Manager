import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app.core.estados import ESTADOS_EN_CURSO, EstadoProcesamiento
from app.models.cliente import Cliente
from app.models.ejecucion import Ejecucion
from app.utils.tiempo import ahora_iso

COLUMNAS_ACTUALIZABLES = {
    "estado",
    "ruta_pdf",
    "ruta_imagen",
    "hash_pdf",
    "error",
    "retrasos",
    "precio",
    "precio_en_rojo",
    "confirmado_manualmente",
    "fecha_confirmacion",
}

COLUMNAS_CLIENTE_110 = {
    "propietario": "TEXT NOT NULL DEFAULT ''",
    "inquilino": "TEXT NOT NULL DEFAULT ''",
    "retrasos": "INTEGER NOT NULL DEFAULT 0",
    "precio": "TEXT",
    "precio_en_rojo": "INTEGER NOT NULL DEFAULT 0",
}


class Repositorio:
    def __init__(self, ruta):
        self.ruta = Path(ruta)
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.inicializar()

    @contextmanager
    def _conexion(self):
        conexion = sqlite3.connect(self.ruta, timeout=30)
        conexion.row_factory = sqlite3.Row
        conexion.execute("PRAGMA foreign_keys = ON")
        conexion.execute("PRAGMA busy_timeout = 30000")
        try:
            yield conexion
            conexion.commit()
        except Exception:
            conexion.rollback()
            raise
        finally:
            conexion.close()

    def inicializar(self):
        with self._conexion() as conexion:
            conexion.execute("PRAGMA journal_mode = WAL")
            conexion.executescript(
                """
                CREATE TABLE IF NOT EXISTS ejecuciones (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    creada_en TEXT NOT NULL,
                    archivo_origen TEXT NOT NULL DEFAULT '',
                    hoja TEXT NOT NULL DEFAULT '',
                    columna_contrato TEXT NOT NULL DEFAULT '',
                    columna_telefono TEXT NOT NULL DEFAULT '',
                    mensaje TEXT NOT NULL,
                    estado TEXT NOT NULL DEFAULT 'en_curso',
                    finalizada_en TEXT
                );
                CREATE TABLE IF NOT EXISTS clientes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ejecucion_id INTEGER NOT NULL REFERENCES ejecuciones(id) ON DELETE CASCADE,
                    fila_excel INTEGER NOT NULL,
                    contrato TEXT NOT NULL,
                    telefono TEXT NOT NULL,
                    propietario TEXT NOT NULL DEFAULT '',
                    inquilino TEXT NOT NULL DEFAULT '',
                    estado TEXT NOT NULL DEFAULT 'pendiente',
                    ruta_pdf TEXT,
                    ruta_imagen TEXT,
                    hash_pdf TEXT,
                    error TEXT,
                    retrasos INTEGER NOT NULL DEFAULT 0,
                    precio TEXT,
                    precio_en_rojo INTEGER NOT NULL DEFAULT 0,
                    confirmado_manualmente INTEGER NOT NULL DEFAULT 0,
                    fecha_confirmacion TEXT,
                    fecha_actualizacion TEXT,
                    UNIQUE (ejecucion_id, contrato)
                );
                CREATE INDEX IF NOT EXISTS idx_clientes_ejecucion ON clientes(ejecucion_id);
                CREATE INDEX IF NOT EXISTS idx_clientes_estado ON clientes(estado);
                CREATE TABLE IF NOT EXISTS eventos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ejecucion_id INTEGER REFERENCES ejecuciones(id) ON DELETE CASCADE,
                    cliente_id INTEGER REFERENCES clientes(id) ON DELETE SET NULL,
                    tipo TEXT NOT NULL,
                    mensaje TEXT NOT NULL,
                    creado_en TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_eventos_ejecucion ON eventos(ejecucion_id);
                """
            )
            self._migrar_clientes(conexion)
            self._migrar_ejecuciones(conexion)

    def _columnas_existentes(self, conexion, tabla):
        filas = conexion.execute(f"PRAGMA table_info({tabla})").fetchall()
        return {fila["name"] for fila in filas}

    def _migrar_clientes(self, conexion):
        existentes = self._columnas_existentes(conexion, "clientes")
        for nombre, definicion in COLUMNAS_CLIENTE_110.items():
            if nombre not in existentes:
                conexion.execute(f"ALTER TABLE clientes ADD COLUMN {nombre} {definicion}")

    def _migrar_ejecuciones(self, conexion):
        existentes = self._columnas_existentes(conexion, "ejecuciones")
        for nombre in ("archivo_origen", "hoja", "columna_contrato", "columna_telefono"):
            if nombre not in existentes:
                conexion.execute(
                    f"ALTER TABLE ejecuciones ADD COLUMN {nombre} TEXT NOT NULL DEFAULT ''"
                )

    def crear_ejecucion(self, mensaje, filas):
        if not filas:
            raise ValueError("No hay clientes válidos para crear la ejecución")
        momento = ahora_iso()
        with self._conexion() as conexion:
            cursor = conexion.execute(
                """
                INSERT INTO ejecuciones
                (creada_en, archivo_origen, hoja, columna_contrato, columna_telefono, mensaje, estado)
                VALUES (?, '', '', '', '', ?, 'en_curso')
                """,
                (momento, mensaje),
            )
            ejecucion_id = cursor.lastrowid
            for fila in filas:
                contrato = fila.contrato if hasattr(fila, "contrato") else fila["contrato"]
                telefono = fila.telefono if hasattr(fila, "telefono") else fila["telefono"]
                numero_fila = fila.numero_fila if hasattr(fila, "numero_fila") else fila["numero_fila"]
                propietario = (
                    fila.propietario if hasattr(fila, "propietario") else fila.get("propietario", "")
                )
                inquilino = fila.inquilino if hasattr(fila, "inquilino") else fila.get("inquilino", "")
                conexion.execute(
                    """
                    INSERT INTO clientes
                    (ejecucion_id, fila_excel, contrato, telefono, propietario, inquilino, estado, fecha_actualizacion)
                    VALUES (?, ?, ?, ?, ?, ?, 'pendiente', ?)
                    """,
                    (ejecucion_id, int(numero_fila), contrato, telefono, str(propietario or ""), str(inquilino or ""), momento),
                )
            conexion.execute(
                "INSERT INTO eventos (ejecucion_id, tipo, mensaje, creado_en) VALUES (?, ?, ?, ?)",
                (ejecucion_id, "ejecucion_creada", f"Ejecución creada con {len(filas)} clientes", momento),
            )
        return self.obtener_ejecucion(ejecucion_id)

    def obtener_ejecucion(self, ejecucion_id):
        with self._conexion() as conexion:
            fila = conexion.execute("SELECT * FROM ejecuciones WHERE id = ?", (ejecucion_id,)).fetchone()
        return Ejecucion.desde_fila(fila) if fila else None

    def ultima_ejecucion(self):
        with self._conexion() as conexion:
            fila = conexion.execute("SELECT * FROM ejecuciones ORDER BY id DESC LIMIT 1").fetchone()
        return Ejecucion.desde_fila(fila) if fila else None

    def listar_ejecuciones(self, limite=100):
        with self._conexion() as conexion:
            filas = conexion.execute(
                "SELECT * FROM ejecuciones ORDER BY id DESC LIMIT ?", (int(limite),)
            ).fetchall()
        return [Ejecucion.desde_fila(fila) for fila in filas]

    def listar_ejecuciones_con_resumen(self, limite=100):
        with self._conexion() as conexion:
            filas = conexion.execute(
                """
                SELECT e.*,
                    (SELECT COUNT(*) FROM clientes c WHERE c.ejecucion_id = e.id) AS total,
                    (SELECT COUNT(*) FROM clientes c WHERE c.ejecucion_id = e.id
                        AND c.estado = 'confirmado_manualmente') AS confirmados,
                    (SELECT COUNT(*) FROM clientes c WHERE c.ejecucion_id = e.id
                        AND c.estado = 'fallido') AS errores,
                    (SELECT COUNT(*) FROM clientes c WHERE c.ejecucion_id = e.id
                        AND c.estado = 'omitido') AS omitidos,
                    (SELECT COUNT(*) FROM clientes c WHERE c.ejecucion_id = e.id
                        AND c.estado = 'factura_pagada') AS pagadas
                FROM ejecuciones e ORDER BY e.id DESC LIMIT ?
                """,
                (int(limite),),
            ).fetchall()
        return [dict(fila) for fila in filas]

    def listar_clientes(self, ejecucion_id, estado=None):
        consulta = "SELECT * FROM clientes WHERE ejecucion_id = ?"
        parametros = [ejecucion_id]
        if estado:
            consulta += " AND estado = ?"
            parametros.append(estado.value if isinstance(estado, EstadoProcesamiento) else str(estado))
        consulta += " ORDER BY fila_excel ASC, id ASC"
        with self._conexion() as conexion:
            filas = conexion.execute(consulta, parametros).fetchall()
        return [Cliente.desde_fila(fila) for fila in filas]

    def obtener_cliente(self, cliente_id):
        with self._conexion() as conexion:
            fila = conexion.execute("SELECT * FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
        return Cliente.desde_fila(fila) if fila else None

    def actualizar_cliente(self, cliente_id, **campos):
        datos = {}
        for clave, valor in campos.items():
            if clave not in COLUMNAS_ACTUALIZABLES:
                raise ValueError("Campo no permitido: " + str(clave))
            if isinstance(valor, EstadoProcesamiento):
                valor = valor.value
            if clave == "confirmado_manualmente":
                valor = 1 if valor else 0
            if clave == "precio_en_rojo":
                valor = 1 if valor else 0
            if clave == "retrasos":
                valor = int(valor)
            datos[clave] = valor
        datos["fecha_actualizacion"] = ahora_iso()
        asignaciones = ", ".join(f"{clave} = ?" for clave in datos)
        parametros = [*datos.values(), cliente_id]
        with self._conexion() as conexion:
            conexion.execute(f"UPDATE clientes SET {asignaciones} WHERE id = ?", parametros)
        return self.obtener_cliente(cliente_id)

    def registrar_evento(self, ejecucion_id, tipo, mensaje, cliente_id=None):
        with self._conexion() as conexion:
            conexion.execute(
                "INSERT INTO eventos (ejecucion_id, cliente_id, tipo, mensaje, creado_en) VALUES (?, ?, ?, ?, ?)",
                (ejecucion_id, cliente_id, str(tipo), str(mensaje)[:1000], ahora_iso()),
            )

    def listar_eventos(self, ejecucion_id, limite=300):
        with self._conexion() as conexion:
            filas = conexion.execute(
                """
                SELECT * FROM (
                    SELECT * FROM eventos WHERE ejecucion_id = ? ORDER BY id DESC LIMIT ?
                ) ORDER BY id ASC
                """,
                (ejecucion_id, int(limite)),
            ).fetchall()
        return [dict(fila) for fila in filas]

    def estadisticas(self, ejecucion_id):
        with self._conexion() as conexion:
            filas = conexion.execute(
                "SELECT estado, COUNT(*) AS cantidad FROM clientes WHERE ejecucion_id = ? GROUP BY estado",
                (ejecucion_id,),
            ).fetchall()
            descargadas = conexion.execute(
                "SELECT COUNT(*) FROM clientes WHERE ejecucion_id = ? AND ruta_pdf IS NOT NULL AND ruta_pdf != ''",
                (ejecucion_id,),
            ).fetchone()[0]
            imagenes = conexion.execute(
                "SELECT COUNT(*) FROM clientes WHERE ejecucion_id = ? AND ruta_imagen IS NOT NULL AND ruta_imagen != ''",
                (ejecucion_id,),
            ).fetchone()[0]
            confirmados = conexion.execute(
                "SELECT COUNT(*) FROM clientes WHERE ejecucion_id = ? AND confirmado_manualmente = 1",
                (ejecucion_id,),
            ).fetchone()[0]
        por_estado = {fila["estado"]: fila["cantidad"] for fila in filas}
        total = sum(por_estado.values())
        pendientes = por_estado.get(EstadoProcesamiento.PENDIENTE.value, 0)
        en_curso = sum(por_estado.get(estado.value, 0) for estado in ESTADOS_EN_CURSO)
        omitidos = por_estado.get(EstadoProcesamiento.OMITIDO.value, 0)
        errores = por_estado.get(EstadoProcesamiento.FALLIDO.value, 0)
        pagadas = por_estado.get(EstadoProcesamiento.FACTURA_PAGADA.value, 0)
        procesados = (
            por_estado.get(EstadoProcesamiento.CONFIRMADO_MANUALMENTE.value, 0)
            + omitidos
            + pagadas
        )
        finalizados = procesados + errores
        progreso = (finalizados / total) if total else 0.0
        return {
            "total": total,
            "pendientes": pendientes,
            "en_curso": en_curso,
            "procesados": procesados,
            "descargadas": descargadas,
            "imagenes": imagenes,
            "confirmados": confirmados,
            "pagadas": pagadas,
            "errores": errores,
            "omitidos": omitidos,
            "finalizados": finalizados,
            "progreso": progreso,
            "por_estado": por_estado,
        }

    def reiniciar_fallidos(self, ejecucion_id):
        with self._conexion() as conexion:
            cursor = conexion.execute(
                """
                UPDATE clientes SET estado = 'pendiente', error = NULL, fecha_actualizacion = ?
                WHERE ejecucion_id = ? AND estado = 'fallido'
                """,
                (ahora_iso(), ejecucion_id),
            )
            cantidad = cursor.rowcount
            if cantidad:
                conexion.execute(
                    "UPDATE ejecuciones SET estado = 'en_curso', finalizada_en = NULL WHERE id = ?",
                    (ejecucion_id,),
                )
                conexion.execute(
                    "INSERT INTO eventos (ejecucion_id, tipo, mensaje, creado_en) VALUES (?, ?, ?, ?)",
                    (ejecucion_id, "reintento", f"{cantidad} clientes fallidos devueltos a pendiente", ahora_iso()),
                )
        return cantidad

    def recuperar_interrumpidas(self):
        estados = tuple(estado.value for estado in ESTADOS_EN_CURSO)
        marcadores = ", ".join("?" for _ in estados)
        momento = ahora_iso()
        with self._conexion() as conexion:
            afectadas = conexion.execute(
                f"SELECT DISTINCT ejecucion_id FROM clientes WHERE estado IN ({marcadores})", estados
            ).fetchall()
            cursor = conexion.execute(
                f"""
                UPDATE clientes SET estado = 'pendiente',
                    error = 'Recuperado tras cierre interrumpido; vuelva a preparar la confirmación',
                    fecha_actualizacion = ?
                WHERE estado IN ({marcadores})
                """,
                (momento, *estados),
            )
            cantidad = cursor.rowcount
            ids = [fila[0] for fila in afectadas]
            for ejecucion_id in ids:
                conexion.execute(
                    "UPDATE ejecuciones SET estado = 'recuperada', finalizada_en = NULL WHERE id = ?",
                    (ejecucion_id,),
                )
                conexion.execute(
                    "INSERT INTO eventos (ejecucion_id, tipo, mensaje, creado_en) VALUES (?, ?, ?, ?)",
                    (
                        ejecucion_id,
                        "recuperacion",
                        "Ejecución recuperada: los clientes en curso volvieron a pendiente",
                        momento,
                    ),
                )
        return cantidad, (max(ids) if ids else None)

    def marcar_ejecucion(self, ejecucion_id, estado, finalizada=False):
        with self._conexion() as conexion:
            if finalizada:
                conexion.execute(
                    "UPDATE ejecuciones SET estado = ?, finalizada_en = ? WHERE id = ?",
                    (estado, ahora_iso(), ejecucion_id),
                )
            else:
                conexion.execute(
                    "UPDATE ejecuciones SET estado = ?, finalizada_en = NULL WHERE id = ?",
                    (estado, ejecucion_id),
                )

    def limpiar_rutas_archivos(self):
        with self._conexion() as conexion:
            cursor = conexion.execute(
                """
                UPDATE clientes SET ruta_pdf = NULL, ruta_imagen = NULL, hash_pdf = NULL,
                    fecha_actualizacion = ?
                WHERE ruta_pdf IS NOT NULL OR ruta_imagen IS NOT NULL
                """,
                (ahora_iso(),),
            )
            cantidad = cursor.rowcount
        return cantidad