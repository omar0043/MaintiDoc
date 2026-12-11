import json
import hashlib
import pymupdf

from pathlib import Path


BASE = Path(__file__).resolve().parent
DATA = BASE / "data" / "maintenance"
OUTPUT = BASE / "dataset"

OUTPUT.mkdir(exist_ok=True)

passages = []
empreintes = set()

nb_documents = 0
nb_pages = 0


def decouper_texte(texte, taille=180, overlap=30):

    mots = texte.split()
    fragments = []

    for debut in range(0, len(mots), taille - overlap):

        fragment = " ".join(mots[debut:debut + taille])

        if len(fragment.split()) >= 30:
            fragments.append(fragment)

    return fragments


for fichier in sorted(DATA.rglob("*.pdf")):

    print(f"Extraction : {fichier.name}")

    try:

        with pymupdf.open(fichier) as pdf:

            nb_documents += 1
            nb_pages += len(pdf)

            for numero, page in enumerate(pdf, start=1):

                texte = page.get_text()

                for fragment in decouper_texte(texte):

                    identifiant = hashlib.sha256(
                        fragment.encode("utf-8")
                    ).hexdigest()

                    # Élimination des doublons exacts

                    if identifiant in empreintes:
                        continue

                    empreintes.add(identifiant)

                    passages.append({
                        "id": identifiant,
                        "famille": fichier.parent.name,
                        "source": fichier.name,
                        "page": numero,
                        "passage": fragment,
                        "statut_droits": "a_verifier"
                    })

    except Exception as e:

        print(f"Erreur : {fichier.name} - {e}")


# Enregistrement des passages candidats

with (OUTPUT / "corpus.jsonl").open(
    "w",
    encoding="utf-8"
) as f:

    for passage in passages:

        f.write(
            json.dumps(passage, ensure_ascii=False) + "\n"
        )


print("\nExtraction terminée !")
print("Documents lus :", nb_documents)
print("Nombre de pages :", nb_pages)
print("Nombre de passages uniques :", len(passages))
print("Fichier créé : dataset/corpus.jsonl")