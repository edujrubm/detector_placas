import cv2
import re
import easyocr
from ultralytics import YOLO
from pathlib import Path

MODELO = "runs/detect/placas_yolo11n/weights/best.pt"
FUENTE = "dataset_final/test/images"

SALIDA = Path("yolo_easyocr_resultados")
SALIDA.mkdir(exist_ok=True)

model = YOLO(MODELO)
reader = easyocr.Reader(["en"], gpu=False)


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

    numeros = sum(c.isdigit() for c in texto)
    letras = sum(c.isalpha() for c in texto)

    if numeros >= 2:
        score += 2

    if letras >= 2:
        score += 2

    return score


def preprocesar(crop):
    gris = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gris = cv2.resize(gris, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    return gris


def leer_easyocr(crop):
    versiones = []

    gris = preprocesar(crop)

    versiones.append(("gris", gris))

    _, otsu = cv2.threshold(
        gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )
    versiones.append(("otsu", otsu))

    inv = cv2.bitwise_not(otsu)
    versiones.append(("invertido", inv))

    mejor_texto = ""
    mejor_score = -1

    for nombre, img_proc in versiones:
        resultados = reader.readtext(
            img_proc,
            detail=0,
            allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        )

        texto = limpiar_texto("".join(resultados))
        score = puntuar_texto(texto)

        if score > mejor_score:
            mejor_score = score
            mejor_texto = texto

    return mejor_texto, mejor_score


imagenes = list(Path(FUENTE).glob("*.jpg"))

for img_path in imagenes[:50]:
    img = cv2.imread(str(img_path))

    resultados = model(img, conf=0.25, verbose=False)

    for r in resultados:
        for box in r.boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])

            crop = img[y1:y2, x1:x2]

            if crop.size == 0:
                continue

            texto, score = leer_easyocr(crop)

            cv2.rectangle(img, (x1, y1), (x2, y2), (0, 255, 0), 3)

            cv2.putText(
                img,
                texto,
                (x1, max(30, y1 - 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                1,
                (0, 255, 0),
                2
            )

            cv2.imwrite(str(SALIDA / f"crop_{img_path.name}"), crop)

            print(img_path.name, "=>", texto, "score:", score)

    cv2.imwrite(str(SALIDA / f"res_{img_path.name}"), img)

print("Listo. Revisa yolo_easyocr_resultados")