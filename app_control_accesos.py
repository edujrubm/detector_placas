from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from access_control import (
    generar_reporte_pdf,
    init_db,
    listar_placas_autorizadas,
    normalizar_placa,
    obtener_eventos,
    registrar_evento,
)


class ControlAccesosApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Talanquera inteligente - Control de accesos")
        self.geometry("1050x680")
        self.minsize(950, 620)

        init_db()

        self.placa_var = tk.StringVar()
        self.tipo_var = tk.StringVar(value="ENTRADA")
        self.vehiculo_var = tk.BooleanVar(value=True)
        self.inicio_var = tk.StringVar()
        self.fin_var = tk.StringVar()
        self.estado_var = tk.StringVar(value="Base de datos lista.")

        self._crear_widgets()
        self.refrescar()

    def _crear_widgets(self) -> None:
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)

        titulo = ttk.Label(root, text="Control de accesos", font=("Segoe UI", 16, "bold"))
        titulo.pack(anchor="w")

        cuerpo = ttk.Frame(root)
        cuerpo.pack(fill="both", expand=True, pady=(12, 0))

        panel = ttk.LabelFrame(cuerpo, text="Registro", padding=12)
        panel.pack(side="left", fill="y", padx=(0, 12))

        ttk.Label(panel, text="Placa").pack(anchor="w")
        placa_entry = ttk.Entry(panel, textvariable=self.placa_var, width=24)
        placa_entry.pack(fill="x", pady=(0, 8))
        placa_entry.focus()

        ttk.Label(panel, text="Tipo").pack(anchor="w")
        tipo = ttk.Combobox(
            panel,
            textvariable=self.tipo_var,
            values=("ENTRADA", "SALIDA"),
            state="readonly",
            width=22,
        )
        tipo.pack(fill="x", pady=(0, 8))

        ttk.Checkbutton(
            panel,
            text="Vehiculo detectado por camara",
            variable=self.vehiculo_var,
        ).pack(anchor="w", pady=(0, 12))

        ttk.Button(panel, text="Registrar evento", command=self.registrar_manual).pack(
            fill="x", pady=(0, 8)
        )
        ttk.Button(panel, text="Refrescar tablas", command=self.refrescar).pack(
            fill="x", pady=(0, 16)
        )

        ttk.Separator(panel).pack(fill="x", pady=8)

        ttk.Label(panel, text="Reporte PDF").pack(anchor="w", pady=(4, 6))
        ttk.Label(panel, text="Fecha inicio (YYYY-MM-DD)").pack(anchor="w")
        ttk.Entry(panel, textvariable=self.inicio_var, width=24).pack(fill="x", pady=(0, 8))
        ttk.Label(panel, text="Fecha fin (YYYY-MM-DD)").pack(anchor="w")
        ttk.Entry(panel, textvariable=self.fin_var, width=24).pack(fill="x", pady=(0, 8))
        ttk.Button(panel, text="Generar PDF", command=self.generar_pdf).pack(fill="x")

        ttk.Label(panel, textvariable=self.estado_var, wraplength=240).pack(
            fill="x", pady=(18, 0)
        )

        tablas = ttk.Frame(cuerpo)
        tablas.pack(side="left", fill="both", expand=True)

        placas_box = ttk.LabelFrame(tablas, text="Placas autorizadas", padding=8)
        placas_box.pack(fill="x", pady=(0, 12))

        self.placas_tree = ttk.Treeview(
            placas_box,
            columns=("placa", "propietario", "activo"),
            show="headings",
            height=6,
        )
        self.placas_tree.heading("placa", text="Placa")
        self.placas_tree.heading("propietario", text="Propietario")
        self.placas_tree.heading("activo", text="Activo")
        self.placas_tree.column("placa", width=120, anchor="center")
        self.placas_tree.column("propietario", width=260)
        self.placas_tree.column("activo", width=80, anchor="center")
        self.placas_tree.pack(fill="x")

        eventos_box = ttk.LabelFrame(tablas, text="Entradas y salidas recientes", padding=8)
        eventos_box.pack(fill="both", expand=True)

        columnas = (
            "id",
            "fecha_hora",
            "tipo",
            "placa",
            "autorizado",
            "vehiculo",
            "accion",
            "origen",
        )
        self.eventos_tree = ttk.Treeview(eventos_box, columns=columnas, show="headings")
        encabezados = {
            "id": "ID",
            "fecha_hora": "Fecha y hora",
            "tipo": "Tipo",
            "placa": "Placa",
            "autorizado": "Aut.",
            "vehiculo": "Veh.",
            "accion": "Accion",
            "origen": "Origen",
        }
        anchos = {
            "id": 55,
            "fecha_hora": 150,
            "tipo": 85,
            "placa": 95,
            "autorizado": 60,
            "vehiculo": 60,
            "accion": 80,
            "origen": 160,
        }
        for col in columnas:
            self.eventos_tree.heading(col, text=encabezados[col])
            self.eventos_tree.column(col, width=anchos[col], anchor="center")

        yscroll = ttk.Scrollbar(eventos_box, orient="vertical", command=self.eventos_tree.yview)
        self.eventos_tree.configure(yscrollcommand=yscroll.set)
        self.eventos_tree.pack(side="left", fill="both", expand=True)
        yscroll.pack(side="right", fill="y")

    def registrar_manual(self) -> None:
        placa = normalizar_placa(self.placa_var.get())
        if not placa:
            messagebox.showwarning("Placa requerida", "Ingresa una placa antes de registrar.")
            return

        evento = registrar_evento(
            placa=placa,
            tipo_evento=self.tipo_var.get(),
            vehiculo_detectado=self.vehiculo_var.get(),
            origen="interfaz",
            detalle="Registro manual desde Tkinter",
        )

        resultado = "AUTORIZADO" if evento["autorizado"] else "RECHAZADO"
        self.estado_var.set(
            f"{evento['tipo_evento']} {evento['placa']} -> {resultado}. "
            f"Accion: {evento['accion']}."
        )
        self.placa_var.set("")
        self.refrescar()

    def refrescar(self) -> None:
        for item in self.placas_tree.get_children():
            self.placas_tree.delete(item)
        for placa in listar_placas_autorizadas():
            self.placas_tree.insert(
                "",
                "end",
                values=(
                    placa["placa"],
                    placa["propietario"],
                    "SI" if placa["activo"] else "NO",
                ),
            )

        for item in self.eventos_tree.get_children():
            self.eventos_tree.delete(item)
        for evento in obtener_eventos(limite=100):
            self.eventos_tree.insert(
                "",
                "end",
                values=(
                    evento["id"],
                    evento["fecha_hora"],
                    evento["tipo_evento"],
                    evento["placa"],
                    "SI" if evento["autorizado"] else "NO",
                    "SI" if evento["vehiculo_detectado"] else "NO",
                    evento["accion"],
                    evento["origen"],
                ),
            )

    def generar_pdf(self) -> None:
        ruta = filedialog.asksaveasfilename(
            title="Guardar reporte PDF",
            defaultextension=".pdf",
            filetypes=(("PDF", "*.pdf"),),
            initialfile="reporte_accesos.pdf",
        )
        if not ruta:
            return

        salida = generar_reporte_pdf(
            fecha_inicio=self.inicio_var.get().strip() or None,
            fecha_fin=self.fin_var.get().strip() or None,
            salida=Path(ruta),
        )
        self.estado_var.set(f"Reporte generado: {salida}")
        messagebox.showinfo("Reporte generado", f"Se genero el reporte:\n{salida}")


def main() -> None:
    app = ControlAccesosApp()
    app.mainloop()


if __name__ == "__main__":
    main()

