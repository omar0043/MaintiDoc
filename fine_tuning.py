import csv
import torch

from pathlib import Path
from tqdm import tqdm
from torch.utils.data import DataLoader
from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification
)

BASE = Path(__file__).resolve().parent

MODEL_NAME = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"

DATASET = BASE / "dataset" / "MaintiDoc_dataset_controle_documentaire.csv"

OUTPUT = BASE / "models" / "reranker_maintidoc"

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

BATCH_SIZE = 8
EPOCHS = 1
MAX_LENGTH = 320

torch.manual_seed(42)

print("Appareil utilisé :", DEVICE)

# Chargement du dataset
with DATASET.open(encoding="utf-8-sig", newline="") as f:
    donnees = list(csv.DictReader(f, delimiter=";"))

print("Nombre d'exemples :", len(donnees))

# Chargement du modèle initial
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

model = AutoModelForSequenceClassification.from_pretrained(
    MODEL_NAME
).to(DEVICE)

# Gel du modèle de base
for param in model.base_model.parameters():
    param.requires_grad = False

# Entraînement du dernier bloc Transformer
for param in model.base_model.encoder.layer[-1].parameters():
    param.requires_grad = True

loader = DataLoader(
    donnees,
    batch_size=BATCH_SIZE,
    shuffle=True
)

optimizer = torch.optim.AdamW(
    filter(lambda p: p.requires_grad, model.parameters()),
    lr=2e-5
)

positifs = sum(int(r["label"]) == 1 for r in donnees)
negatifs = len(donnees) - positifs

loss_fn = torch.nn.BCEWithLogitsLoss(
    pos_weight=torch.tensor(
        [negatifs / positifs],
        device=DEVICE
    )
)

# Entraînement
model.train()

for epoch in range(EPOCHS):

    total_loss = 0

    progress = tqdm(
        loader,
        desc=f"Epoch {epoch + 1}/{EPOCHS}"
    )

    for batch in progress:

        inputs = tokenizer(
            list(batch["question"]),
            list(batch["passage"]),
            padding=True,
            truncation=True,
            max_length=MAX_LENGTH,
            return_tensors="pt"
        ).to(DEVICE)

        labels = torch.tensor(
            [float(x) for x in batch["label"]],
            dtype=torch.float32,
            device=DEVICE
        )

        optimizer.zero_grad()

        logits = model(**inputs).logits.view(-1)

        loss = loss_fn(logits, labels)

        loss.backward()
        optimizer.step()

        total_loss += loss.item()

        progress.set_postfix(loss=loss.item())

    print("Loss moyenne :", total_loss / len(loader))

# Sauvegarde du modèle adapté
OUTPUT.mkdir(parents=True, exist_ok=True)

model.save_pretrained(OUTPUT)
tokenizer.save_pretrained(OUTPUT)

print("\nFine-tuning terminé !")
print("Modèle sauvegardé dans :", OUTPUT)