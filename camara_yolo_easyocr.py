import cv2
import re
import easyocr
from ultralytics import YOLO
from collections import Counter
from datetime import datetime

from access_control import registrar_evento

MODELO = "runs/detect/placas_yolo11n/weights/best.pt"
CAMARA = 0  # cámara integrada normalmente es 0

model = YOLO(MODELO)
reader = easyocr.Reader(["en"], gpu=False)

lecturas = []
texto_actual = ""
ultimo_registro_placa = ""
ultimo_registro_tiempo = datetime.min
ultimo_estado = "SIN EVENTO"
COOLDOWN_SEGUNDOS = 12


def limpiar_texto(texto):
    texto = texto.upper()
    return re.sub(r"[^A-Z0-9]", "", texto)


def puntuar_texto(texto):
    if len(texto) < 5:
        return 0

    score = 0

    if texto.startswith("P"):
        score += 3

    if 5 <= len(texto) <= 8:
        score += 3

    if sum(c.isdigit() for c in texto) >= 2:
        score += 2

    if sum(c.isalpha() for c in texto) >= 2:
        score += 2

    return score


def leer_easyocr(crop):
    if crop is None or crop.size == 0:
        return "", 0

    gris = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gris = cv2.resize(gris, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)

    versiones = []

    versiones.append(gris)

    _, otsu = cv2.threshold(
        gris,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )
    versiones.append(otsu)
    versiones.append(cv2.bitwise_not(otsu))

    mejor_texto = ""
    mejor_score = 0

    for img_proc in versiones:
        resultados = reader.readtext(
            img_proc,
            detail=0,
            allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        )

        texto = limpiar_texto("".join(resultados))
        score = puntuar_texto(texto)

        if score > mejor_score:
            mejor_texto = texto
            mejor_score = score

    return mejor_texto, mejor_score


def validar_vehiculo_por_contexto(frame, caja):
    x1, y1, x2, y2 = caja
    h, w = frame.shape[:2]
    placa_w = max(1, x2 - x1)
    placa_h = max(1, y2 - y1)

    rx1 = max(0, x1 - int(placa_w * 2.0))
    ry1 = max(0, y1 - int(placa_h * 2.5))
    rx2 = min(w, x2 + int(placa_w * 2.0))
    ry2 = min(h, y2 + int(placa_h * 3.0))

    roi = frame[ry1:ry2, rx1:rx2]

    if roi.size == 0:
        return False

    gris = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    gris = cv2.GaussianBlur(gris, (5, 5), 0)
    bordes = cv2.Canny(gris, 60, 160)

    densidad_bordes = cv2.countNonZero(bordes) / float(bordes.size)
    proporcion_area = (roi.shape[0] * roi.shape[1]) / float(h * w)

    return densidad_bordes > 0.015 and proporcion_area > 0.04


cam = cv2.VideoCapture(CAMARA)

cam.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

if not cam.isOpened():
    print("No se pudo abrir la cámara integrada")
    exit()

contador = 0

while True:
    ok, frame = cam.read()

    if not ok:
        print("No se pudo leer frame")
        break

    contador += 1
    vehiculo_actual = False
    deteccion_actual = False

    resultados = model(frame, conf=0.35, verbose=False)

    for r in resultados:
        for box in r.boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            conf = float(box.conf[0])
            deteccion_actual = True

            crop = frame[y1:y2, x1:x2]
            vehiculo_actual = vehiculo_actual or validar_vehiculo_por_contexto(
                frame,
                (x1, y1, x2, y2)
            )

            # OCR solo cada 10 frames para que no vaya tan lento
            if contador % 10 == 0:
                texto, score = leer_easyocr(crop)

                if score >= 7:
                    texto_actual = texto
                    lecturas.append(texto)

                    if len(lecturas) > 15:
                        lecturas.pop(0)

            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)

            cv2.putText(
                frame,
                f"{texto_actual} {conf:.2f}",
                (x1, max(30, y1 - 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 0),
                2
            )

    estable = ""

    if lecturas:
        estable = Counter(lecturas).most_common(1)[0][0]

    if estable and deteccion_actual:
        ahora = datetime.now()
        debe_registrar = (
            estable != ultimo_registro_placa
            or (ahora - ultimo_registro_tiempo).total_seconds() >= COOLDOWN_SEGUNDOS
        )

        if debe_registrar:
            evento = registrar_evento(
                placa=estable,
                tipo_evento="ENTRADA",
                vehiculo_detectado=vehiculo_actual,
                origen="camara_yolo_easyocr",
                detalle="Lectura estable con YOLO + EasyOCR",
            )
            ultimo_registro_placa = estable
            ultimo_registro_tiempo = ahora
            ultimo_estado = (
                "AUTORIZADO" if evento["autorizado"] else "RECHAZADO"
            )

    cv2.putText(
        frame,
        f"Estable: {estable}",
        (20, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        (0, 255, 255),
        2
    )

    cv2.putText(
        frame,
        f"Acceso: {ultimo_estado}",
        (20, 80),
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        (0, 255, 0) if ultimo_estado == "AUTORIZADO" else (0, 0, 255),
        2
    )

    cv2.putText(
        frame,
        f"Vehiculo: {'SI' if vehiculo_actual else 'NO'}",
        (20, 120),
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        (0, 255, 255),
        2
    )

    cv2.imshow("Camara integrada - YOLO + EasyOCR", frame)

    if cv2.waitKey(1) == 27:
        break

cam.release()
cv2.destroyAllWindows()
