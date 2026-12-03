import json
import ollama
from pathlib import Path

BASE = Path(__file__).parent

descriptions = []

for fichier in (BASE / "extracted/images").iterdir():

    print("Analyse :", fichier.name)

    response = ollama.chat(
        model="qwen2.5vl:3b",
        messages=[
            {
                "role": "user",
                "content": (
                    "Décris précisément cette image technique "
                    "en français, sans inventer d'informations."
                ),
                "images": [str(fichier)]
            }
        ]
    )

    description = response.message.content

    descriptions.append({
        "image": fichier.name,
        "page": int(fichier.stem.split("_")[1]),
        "description": description
    })

    print(description)

with open(BASE / "extracted/descriptions_images.json",
          "w", encoding="utf-8") as f:
    json.dump(descriptions, f, ensure_ascii=False, indent=4)

print("Nombre d'images décrites :", len(descriptions))