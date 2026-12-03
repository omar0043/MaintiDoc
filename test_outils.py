from outils import (
    rechercher_texte,
    rechercher_tableaux,
    rechercher_images
)

print("\n--- TEST TEXTE ---")

print(rechercher_texte.invoke({
    "question": "Multi-head attention"
}))

print("\n--- TEST TABLEAUX ---")

print(rechercher_tableaux.invoke({
    "question": "Transformer base and big BLEU scores"
}))

print("\n--- TEST IMAGES ---")

print(rechercher_images.invoke({
    "question": "Transformer encoder decoder architecture diagram"
}))