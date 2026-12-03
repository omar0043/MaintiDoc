import json
from pathlib import Path
from PIL import Image
from sentence_transformers import SentenceTransformer

BASE = Path(__file__).parent

model = SentenceTransformer(
    "sentence-transformers/clip-ViT-B-32"
)

resultats = []

for fichier in (BASE / "extracted/images").iterdir():

    with Image.open(fichier) as image:
        embedding = model.encode(
            image.convert("RGB"),
            normalize_embeddings=True
        )

    resultats.append({
        "image": fichier.name,
        "page": int(fichier.stem.split("_")[1]),
        "embedding": embedding.tolist()
    })

    print(fichier.name, "| Dimension :", len(embedding))

with open(BASE / "extracted/images_embeddings.json",
          "w", encoding="utf-8") as f:
    json.dump(resultats, f, indent=4)

print("Nombre d'images vectorisées :", len(resultats))