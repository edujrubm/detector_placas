import cv2
import re
import easyocr
from ultralytics import YOLO
from collections import Counter

MODELO = "runs/detect/placas_yolo11n/weights/best.pt"
CAMARA = 0  # cámara integrada normalmente es 0

model = YOLO(MODELO)
reader = easyocr.Reader(["en"], gpu=False)

lecturas = []
texto_actual = ""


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

    resultados = model(frame, conf=0.35, verbose=False)

    for r in resultados:
        for box in r.boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            conf = float(box.conf[0])

            crop = frame[y1:y2, x1:x2]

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

    cv2.putText(
        frame,
        f"Estable: {estable}",
        (20, 40),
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