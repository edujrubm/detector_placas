# detector de placas con YOLO

## Version con control de parqueo

Esta version agrega una capa de talanquera inteligente con:

- Base de datos SQLite local: `talanquera_accesos.sqlite3`.
- 5 placas guatemaltecas autorizadas de ejemplo.
- 5 movimientos de parqueo de demostracion sembrados automaticamente.
- Registro automatico de entrada y salida por placa.
- Calculo de tiempo dentro del estacionamiento.
- Reporte PDF operativo por rango de fecha/hora.
- Interfaz Tkinter para ver placas, movimientos y generar el reporte.
- Integracion con `camara_yolo_easyocr.py` para registrar placas detectadas.

La primera lectura de una placa autorizada registra la entrada. Si la misma
placa vuelve a pasar y tiene una entrada abierta, el sistema registra la salida
y calcula la duracion.

Para abrir la interfaz:

```bash
python app_control_accesos.py
```

Placas autorizadas de demostracion:

- `P123ABC`
- `P456DEF`
- `P789GHI`
- `P321JKL`
- `P654MNO`

Nota: este repositorio usa YOLO para detectar placas. Sirve como prototipo
funcional, pero la consigna del proyecto indica que YOLO no esta permitido.
