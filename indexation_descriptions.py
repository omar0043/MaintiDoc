import os
import json

from pathlib import Path
from dotenv import load_dotenv
from llama_index.core import Document, VectorStoreIndex, StorageContext
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.vector_stores.postgres import PGVectorStore

BASE = Path(__file__).parent
load_dotenv(BASE / ".env")

with open(BASE / "extracted/descriptions_images.json",
          encoding="utf-8") as f:
    descriptions = json.load(f)

documents = [
    Document(
        text=item["description"],
        metadata={
            "page": item["page"],
            "type": "image",
            "source": item["image"]
        }
    )
    for item in descriptions
]

embed_model = HuggingFaceEmbedding(
    model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)

vector_store = PGVectorStore.from_params(
    database=os.environ["DB_NAME"],
    host=os.environ["DB_HOST"],
    password=os.environ["DB_PASSWORD"],
    port=int(os.environ["DB_PORT"]),
    user=os.environ["DB_USER"],
    table_name="maintidoc",
    embed_dim=384
)

storage_context = StorageContext.from_defaults(
    vector_store=vector_store
)

index = VectorStoreIndex.from_documents(
    documents,
    storage_context=storage_context,
    embed_model=embed_model,
    show_progress=True
)

print("Descriptions indexées :", len(documents))