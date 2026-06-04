from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from textwrap import wrap


DB_PATH = Path("talanquera_accesos.sqlite3")

PLACAS_DEMO = [
    ("P123ABC", "Carlos Hernandez"),
    ("P456DEF", "Maria Lopez"),
    ("P789GHI", "Luis Ramirez"),
    ("P321JKL", "Ana Castillo"),
    ("P654MNO", "Jose Garcia"),
]


def normalizar_placa(placa: str) -> str:
    return "".join(c for c in placa.upper() if c.isalnum())


def _conectar(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    with _conectar(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS placas_autorizadas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                placa TEXT NOT NULL UNIQUE,
                propietario TEXT NOT NULL,
                activo INTEGER NOT NULL DEFAULT 1,
                creado_en TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS eventos_acceso (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                placa TEXT NOT NULL,
                tipo_evento TEXT NOT NULL,
                autorizado INTEGER NOT NULL,
                vehiculo_detectado INTEGER NOT NULL,
                accion TEXT NOT NULL,
                origen TEXT NOT NULL,
                confianza REAL,
                detalle TEXT,
                imagen_path TEXT,
                fecha_hora TEXT NOT NULL
            )
            """
        )
        conn.commit()
    sembrar_placas_demo(db_path)


def sembrar_placas_demo(db_path: Path = DB_PATH) -> None:
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _conectar(db_path) as conn:
        for placa, propietario in PLACAS_DEMO:
            conn.execute(
                """
                INSERT OR IGNORE INTO placas_autorizadas
                    (placa, propietario, activo, creado_en)
                VALUES (?, ?, 1, ?)
                """,
                (normalizar_placa(placa), propietario, ahora),
            )
        conn.commit()


def listar_placas_autorizadas(db_path: Path = DB_PATH) -> list[dict]:
    init_db(db_path)
    with _conectar(db_path) as conn:
        rows = conn.execute(
            """
            SELECT placa, propietario, activo, creado_en
            FROM placas_autorizadas
            ORDER BY placa
            """
        ).fetchall()
    return [dict(row) for row in rows]


def placa_esta_autorizada(placa: str, db_path: Path = DB_PATH) -> bool:
    init_db(db_path)
    placa = normalizar_placa(placa)
    if not placa:
        return False

    with _conectar(db_path) as conn:
        row = conn.execute(
            """
            SELECT 1
            FROM placas_autorizadas
            WHERE placa = ? AND activo = 1
            """,
            (placa,),
        ).fetchone()
    return row is not None


def registrar_evento(
    placa: str,
    tipo_evento: str = "ENTRADA",
    vehiculo_detectado: bool = True,
    origen: str = "manual",
    confianza: float | None = None,
    detalle: str = "",
    imagen_path: str | None = None,
    db_path: Path = DB_PATH,
) -> dict:
    init_db(db_path)
    placa = normalizar_placa(placa)
    tipo_evento = tipo_evento.upper().strip() or "ENTRADA"
    vehiculo_ok = bool(vehiculo_detectado)
    autorizada = bool(placa and vehiculo_ok and placa_esta_autorizada(placa, db_path))
    accion = "ABRIR" if autorizada else "BLOQUEAR"
    fecha_hora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with _conectar(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO eventos_acceso (
                placa, tipo_evento, autorizado, vehiculo_detectado, accion,
                origen, confianza, detalle, imagen_path, fecha_hora
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                placa or "SIN_LECTURA",
                tipo_evento,
                int(autorizada),
                int(vehiculo_ok),
                accion,
                origen,
                confianza,
                detalle,
                imagen_path,
                fecha_hora,
            ),
        )
        conn.commit()
        evento_id = cursor.lastrowid

    return {
        "id": evento_id,
        "placa": placa or "SIN_LECTURA",
        "tipo_evento": tipo_evento,
        "autorizado": autorizada,
        "vehiculo_detectado": vehiculo_ok,
        "accion": accion,
        "fecha_hora": fecha_hora,
    }


def obtener_eventos(
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None,
    limite: int | None = None,
    db_path: Path = DB_PATH,
) -> list[dict]:
    init_db(db_path)
    filtros = []
    params: list[object] = []

    if fecha_inicio:
        filtros.append("fecha_hora >= ?")
        params.append(f"{fecha_inicio.strip()} 00:00:00")
    if fecha_fin:
        filtros.append("fecha_hora <= ?")
        params.append(f"{fecha_fin.strip()} 23:59:59")

    where = f"WHERE {' AND '.join(filtros)}" if filtros else ""
    limit_sql = "LIMIT ?" if limite else ""
    if limite:
        params.append(limite)

    with _conectar(db_path) as conn:
        rows = conn.execute(
            f"""
            SELECT id, placa, tipo_evento, autorizado, vehiculo_detectado,
                   accion, origen, confianza, detalle, imagen_path, fecha_hora
            FROM eventos_acceso
            {where}
            ORDER BY fecha_hora DESC, id DESC
            {limit_sql}
            """,
            params,
        ).fetchall()

    eventos = [dict(row) for row in rows]
    for evento in eventos:
        evento["autorizado"] = bool(evento["autorizado"])
        evento["vehiculo_detectado"] = bool(evento["vehiculo_detectado"])
    return eventos


def resumen_eventos(eventos: list[dict]) -> dict:
    total = len(eventos)
    autorizados = sum(1 for e in eventos if e["autorizado"])
    vehiculo_detectado = sum(1 for e in eventos if e["vehiculo_detectado"])
    entradas = sum(1 for e in eventos if e["tipo_evento"] == "ENTRADA")
    salidas = sum(1 for e in eventos if e["tipo_evento"] == "SALIDA")
    return {
        "total": total,
        "autorizados": autorizados,
        "rechazados": total - autorizados,
        "vehiculo_detectado": vehiculo_detectado,
        "entradas": entradas,
        "salidas": salidas,
    }


def _pdf_escape(texto: object) -> str:
    valor = str(texto)
    return valor.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _partir_lineas(lineas: list[str], ancho: int = 96) -> list[str]:
    resultado: list[str] = []
    for linea in lineas:
        if len(linea) <= ancho:
            resultado.append(linea)
            continue
        resultado.extend(wrap(linea, width=ancho, replace_whitespace=False))
    return resultado


def _escribir_pdf_simple(path: Path, titulo: str, lineas: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lineas = _partir_lineas(lineas)
    lineas_por_pagina = 44
    paginas = [
        lineas[i : i + lineas_por_pagina]
        for i in range(0, max(len(lineas), 1), lineas_por_pagina)
    ]

    objetos: dict[int, bytes] = {}
    objetos[3] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"

    kids = []
    siguiente_id = 4
    for indice, pagina_lineas in enumerate(paginas, start=1):
        contenido_id = siguiente_id
        pagina_id = siguiente_id + 1
        siguiente_id += 2
        kids.append(f"{pagina_id} 0 R")

        comandos = [
            "BT",
            "/F1 15 Tf",
            "50 760 Td",
            f"({_pdf_escape(titulo)}) Tj",
            "/F1 9 Tf",
            "0 -20 Td",
            f"(Pagina {indice} de {len(paginas)}) Tj",
            "0 -18 Td",
        ]
        for linea in pagina_lineas:
            comandos.append(f"({_pdf_escape(linea)}) Tj")
            comandos.append("0 -14 Td")
        comandos.append("ET")

        stream = "\n".join(comandos).encode("latin-1", errors="replace")
        objetos[contenido_id] = (
            f"<< /Length {len(stream)} >>\nstream\n".encode("latin-1")
            + stream
            + b"\nendstream"
        )
        objetos[pagina_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> "
            f"/Contents {contenido_id} 0 R >>"
        ).encode("latin-1")

    objetos[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objetos[2] = (
        f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    ).encode("latin-1")

    max_id = max(objetos)
    salida = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj_id in range(1, max_id + 1):
        offsets.append(len(salida))
        salida.extend(f"{obj_id} 0 obj\n".encode("latin-1"))
        salida.extend(objetos[obj_id])
        salida.extend(b"\nendobj\n")

    xref_inicio = len(salida)
    salida.extend(f"xref\n0 {max_id + 1}\n".encode("latin-1"))
    salida.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        salida.extend(f"{offset:010d} 00000 n \n".encode("latin-1"))
    salida.extend(
        f"trailer\n<< /Size {max_id + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_inicio}\n%%EOF\n".encode("latin-1")
    )
    path.write_bytes(salida)


def generar_reporte_pdf(
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None,
    salida: Path | str = "reporte_accesos.pdf",
    db_path: Path = DB_PATH,
) -> Path:
    eventos = obtener_eventos(fecha_inicio, fecha_fin, db_path=db_path)
    resumen = resumen_eventos(eventos)
    salida = Path(salida)

    lineas = [
        f"Generado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Rango: {fecha_inicio or 'inicio'} a {fecha_fin or 'fin'}",
        "",
        "Resumen",
        f"Total eventos: {resumen['total']}",
        f"Autorizados: {resumen['autorizados']}",
        f"Rechazados: {resumen['rechazados']}",
        f"Entradas: {resumen['entradas']}",
        f"Salidas: {resumen['salidas']}",
        f"Eventos con vehiculo detectado: {resumen['vehiculo_detectado']}",
        "",
        "Detalle",
        "ID | Fecha y hora | Tipo | Placa | Autorizado | Vehiculo | Accion | Origen",
        "-" * 96,
    ]

    if not eventos:
        lineas.append("No hay eventos para el rango seleccionado.")
    else:
        for evento in eventos:
            lineas.append(
                f"{evento['id']} | {evento['fecha_hora']} | "
                f"{evento['tipo_evento']} | {evento['placa']} | "
                f"{'SI' if evento['autorizado'] else 'NO'} | "
                f"{'SI' if evento['vehiculo_detectado'] else 'NO'} | "
                f"{evento['accion']} | {evento['origen']}"
            )

    _escribir_pdf_simple(salida, "Reporte de accesos - Talanquera inteligente", lineas)
    return salida

