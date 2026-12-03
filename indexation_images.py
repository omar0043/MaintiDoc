import os
import json
import psycopg2

from pathlib import Path
from dotenv import load_dotenv

BASE = Path(__file__).parent
load_dotenv(BASE / ".env")

with open(BASE / "extracted/images_embeddings.json",
          encoding="utf-8") as f:
    images = json.load(f)

conn = psycopg2.connect(
    host=os.environ["DB_HOST"],
    port=os.environ["DB_PORT"],
    dbname=os.environ["DB_NAME"],
    user=os.environ["DB_USER"],
    password=os.environ["DB_PASSWORD"]
)

cur = conn.cursor()

cur.execute("""
    CREATE TABLE IF NOT EXISTS maintidoc_images (
        id SERIAL PRIMARY KEY,
        image TEXT UNIQUE NOT NULL,
        page INTEGER,
        embedding VECTOR(512)
    )
""")

for item in images:
    cur.execute("""
        INSERT INTO maintidoc_images (image, page, embedding)
        VALUES (%s, %s, %s::vector)
        ON CONFLICT (image) DO UPDATE SET
            page = EXCLUDED.page,
            embedding = EXCLUDED.embedding
    """, (
        item["image"],
        item["page"],
        str(item["embedding"])
    ))

conn.commit()

cur.execute("SELECT COUNT(*) FROM maintidoc_images")

print("Nombre d'images stockées :", cur.fetchone()[0])

cur.close()
conn.close()