import cv2
import re
import pytesseract
from ultralytics import YOLO
from pathlib import Path

MODELO = "runs/detect/placas_yolo11n/weights/best.pt"
FUENTE = "dataset_final/test/images"

SALIDA = Path("yolo_ocr_resultados")
SALIDA.mkdir(exist_ok=True)

model = YOLO(MODELO)


def limpiar_texto(texto):
    texto = texto.upper()
    return re.sub(r"[^A-Z0-9]", "", texto)


def preprocesar_placa(crop):
    gris = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)

    gris = cv2.resize(
        gris,
        None,
        fx=4,
        fy=4,
        interpolation=cv2.INTER_CUBIC
    )

    gris = cv2.GaussianBlur(gris, (3, 3), 0)

    _, th = cv2.threshold(
        gris,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )

    return th


def leer_placa(crop):
    procesada = preprocesar_placa(crop)

    config = "--psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

    texto = pytesseract.image_to_string(procesada, config=config)

    return limpiar_texto(texto), procesada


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

            texto, procesada = leer_placa(crop)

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
            cv2.imwrite(str(SALIDA / f"proc_{img_path.name}"), procesada)

            print(img_path.name, "=>", texto)

    cv2.imwrite(str(SALIDA / f"res_{img_path.name}"), img)

print("Listo. Revisa la carpeta yolo_ocr_resultados")