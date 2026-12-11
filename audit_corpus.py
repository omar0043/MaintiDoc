import csv
import re
import pymupdf

from pathlib import Path


BASE = Path(__file__).resolve().parent
DATA = BASE / "data" / "maintenance"
OUTPUT = BASE / "dataset"

OUTPUT.mkdir(exist_ok=True)

motif = re.compile(
    r"copyright|all rights reserved|public domain|"
    r"permission|©|creative commons",
    re.IGNORECASE
)

resultats = []

for fichier in sorted(DATA.rglob("*.pdf")):

    mentions = []

    with pymupdf.open(fichier) as pdf:

        for numero, page in enumerate(pdf, start=1):

            for ligne in page.get_text().splitlines():

                if motif.search(ligne):

                    mentions.append(
                        f"Page {numero}: {ligne.strip()}"
                    )

        resultats.append({
            "document": fichier.name,
            "famille": fichier.parent.name,
            "pages": len(pdf),
            "editeur_presume": "DOE",
            "mentions_droits": " | ".join(
                dict.fromkeys(mentions)
            ),
            "statut": "a_verifier",
            "commentaire": ""
        })


chemin = OUTPUT / "audit_corpus.csv"

with chemin.open(
    "x",
    newline="",
    encoding="utf-8-sig"
) as f:

    writer = csv.DictWriter(
        f,
        fieldnames=[
            "document",
            "famille",
            "pages",
            "editeur_presume",
            "mentions_droits",
            "statut",
            "commentaire"
        ],
        delimiter=";"
    )

    writer.writeheader()
    writer.writerows(resultats)


print("Documents analysés :", len(resultats))
print(
    "Documents avec mentions de droits :",
    sum(bool(r["mentions_droits"]) for r in resultats)
)
print("Rapport créé : dataset/audit_corpus.csv")