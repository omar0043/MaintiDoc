import pymupdf
import json
import csv

from pathlib import Path
from llama_index.readers.file import PDFReader

BASE = Path(__file__).parent
PDF_PATH = BASE / "data" / "attention.pdf"
OUTPUT = BASE / "extracted"

(OUTPUT / "images").mkdir(parents=True, exist_ok=True)
(OUTPUT / "tables").mkdir(parents=True, exist_ok=True)

# 1. Extraction du texte avec LlamaIndex

reader = PDFReader()
documents = reader.load_data(file=PDF_PATH)

textes = []

for i, doc in enumerate(documents, start=1):
    textes.append({
        "page": i,
        "type": "text",
        "content": doc.text
    })

with open(OUTPUT / "textes.json", "w", encoding="utf-8") as f:
    json.dump(textes, f, ensure_ascii=False, indent=4)

# 2. Extraction des images et des tableaux

nb_images = 0
nb_tables = 0

with pymupdf.open(PDF_PATH) as pdf:

    for numero, page in enumerate(pdf, start=1):

        # Images intégrées
        for i, image in enumerate(page.get_images(full=True)):
            xref = image[0]
            data = pdf.extract_image(xref)

            nom = f"page_{numero}_image_{i}.{data['ext']}"

            (OUTPUT / "images" / nom).write_bytes(
                data["image"]
            )

            nb_images += 1

        # Schémas vectoriels
        for i, rect in enumerate(page.cluster_drawings()):

            if rect.width > 50 and rect.height > 50:
                pix = page.get_pixmap(clip=rect, dpi=150)

                pix.save(
                    OUTPUT / "images" /
                    f"page_{numero}_schema_{i}.png"
                )

                nb_images += 1

        # Tableaux
        tables = page.find_tables()

        for i, table in enumerate(tables.tables):

            chemin = OUTPUT / "tables" / f"page_{numero}_table_{i}.csv"

            with chemin.open("w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerows(table.extract())

            nb_tables += 1

print("Extraction terminée !")
print("Nombre de pages :", len(documents))
print("Nombre d'images :", nb_images)
print("Nombre de tableaux :", nb_tables)