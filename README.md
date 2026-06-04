# detector de placas con YOLO

## Version con control de accesos

Esta version agrega una capa de talanquera inteligente con:

- Base de datos SQLite local: `talanquera_accesos.sqlite3`.
- 5 placas guatemaltecas autorizadas de ejemplo.
- Registro de entradas y salidas autorizadas o rechazadas.
- Generacion de reporte PDF por rango de fecha.
- Interfaz Tkinter para operar el sistema manualmente.
- Integracion basica con `camara_yolo_easyocr.py` para registrar placas detectadas.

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
