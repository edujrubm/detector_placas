from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from access_control import (
    generar_reporte_pdf,
    init_db,
    listar_placas_autorizadas,
    normalizar_placa,
    obtener_registros,
    registrar_lectura,
)


class ControlAccesosApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Talanquera inteligente - Parqueo")
        self.geometry("1120x700")
        self.minsize(1000, 640)

        init_db()

        self.placa_var = tk.StringVar()
        self.vehiculo_var = tk.BooleanVar(value=True)
        self.inicio_var = tk.StringVar()
        self.fin_var = tk.StringVar()
        self.estado_var = tk.StringVar(
            value="Primera lectura registra entrada; segunda lectura registra salida."
        )

        self._crear_widgets()
        self.refrescar()

    def _crear_widgets(self) -> None:
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)

        titulo = ttk.Label(root, text="Control de parqueo", font=("Segoe UI", 16, "bold"))
        titulo.pack(anchor="w")

        cuerpo = ttk.Frame(root)
        cuerpo.pack(fill="both", expand=True, pady=(12, 0))

        panel = ttk.LabelFrame(cuerpo, text="Lectura de placa", padding=12)
        panel.pack(side="left", fill="y", padx=(0, 12))

        ttk.Label(panel, text="Placa detectada").pack(anchor="w")
        placa_entry = ttk.Entry(panel, textvariable=self.placa_var, width=24)
        placa_entry.pack(fill="x", pady=(0, 8))
        placa_entry.focus()

        ttk.Checkbutton(
            panel,
            text="Vehiculo detectado por camara",
            variable=self.vehiculo_var,
        ).pack(anchor="w", pady=(0, 12))

        ttk.Button(panel, text="Registrar lectura", command=self.registrar_manual).pack(
            fill="x", pady=(0, 8)
        )
        ttk.Button(panel, text="Refrescar", command=self.refrescar).pack(
            fill="x", pady=(0, 16)
        )

        ttk.Separator(panel).pack(fill="x", pady=8)

        ttk.Label(panel, text="Reporte de parqueo").pack(anchor="w", pady=(4, 6))
        ttk.Label(panel, text="Inicio (YYYY-MM-DD o YYYY-MM-DD HH:MM:SS)").pack(anchor="w")
        ttk.Entry(panel, textvariable=self.inicio_var, width=28).pack(fill="x", pady=(0, 8))
        ttk.Label(panel, text="Fin (YYYY-MM-DD o YYYY-MM-DD HH:MM:SS)").pack(anchor="w")
        ttk.Entry(panel, textvariable=self.fin_var, width=28).pack(fill="x", pady=(0, 8))
        ttk.Button(panel, text="Generar PDF", command=self.generar_pdf).pack(fill="x")

        ttk.Label(panel, textvariable=self.estado_var, wraplength=260).pack(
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

        movimientos_box = ttk.LabelFrame(tablas, text="Movimientos de parqueo", padding=8)
        movimientos_box.pack(fill="both", expand=True)

        columnas = (
            "id",
            "placa",
            "entrada",
            "salida",
            "duracion",
            "estado",
            "autorizado",
            "vehiculo",
            "origen",
        )
        self.movimientos_tree = ttk.Treeview(
            movimientos_box,
            columns=columnas,
            show="headings",
        )
        encabezados = {
            "id": "ID",
            "placa": "Placa",
            "entrada": "Entrada",
            "salida": "Salida",
            "duracion": "Tiempo",
            "estado": "Estado",
            "autorizado": "Aut.",
            "vehiculo": "Veh.",
            "origen": "Origen",
        }
        anchos = {
            "id": 50,
            "placa": 90,
            "entrada": 150,
            "salida": 150,
            "duracion": 130,
            "estado": 105,
            "autorizado": 55,
            "vehiculo": 55,
            "origen": 150,
        }
        for col in columnas:
            self.movimientos_tree.heading(col, text=encabezados[col])
            self.movimientos_tree.column(col, width=anchos[col], anchor="center")

        yscroll = ttk.Scrollbar(
            movimientos_box,
            orient="vertical",
            command=self.movimientos_tree.yview,
        )
        self.movimientos_tree.configure(yscrollcommand=yscroll.set)
        self.movimientos_tree.pack(side="left", fill="both", expand=True)
        yscroll.pack(side="right", fill="y")

    def registrar_manual(self) -> None:
        placa = normalizar_placa(self.placa_var.get())
        if not placa:
            messagebox.showwarning("Placa requerida", "Ingresa una placa antes de registrar.")
            return

        evento = registrar_lectura(
            placa=placa,
            vehiculo_detectado=self.vehiculo_var.get(),
            origen="interfaz",
            detalle="Lectura manual desde Tkinter",
        )

        if evento["tipo_evento"] == "ENTRADA":
            mensaje = f"Entrada registrada para {evento['placa']}."
        elif evento["tipo_evento"] == "SALIDA":
            mensaje = (
                f"Salida registrada para {evento['placa']}. "
                f"Tiempo: {evento['duracion_texto']}."
            )
        else:
            mensaje = f"Lectura rechazada para {evento['placa']}."

        self.estado_var.set(mensaje)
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

        for item in self.movimientos_tree.get_children():
            self.movimientos_tree.delete(item)
        for registro in obtener_registros(limite=100):
            origen = registro["origen_entrada"]
            if registro["origen_salida"]:
                origen = f"{origen}/{registro['origen_salida']}"
            self.movimientos_tree.insert(
                "",
                "end",
                values=(
                    registro["id"],
                    registro["placa"],
                    registro["hora_entrada"],
                    registro["hora_salida"] or "--",
                    registro["duracion_texto"],
                    registro["estado"],
                    "SI" if registro["autorizado"] else "NO",
                    "SI" if registro["vehiculo_detectado_entrada"] else "NO",
                    origen,
                ),
            )

    def generar_pdf(self) -> None:
        ruta = filedialog.asksaveasfilename(
            title="Guardar reporte PDF",
            defaultextension=".pdf",
            filetypes=(("PDF", "*.pdf"),),
            initialfile="reporte_parqueo.pdf",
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

