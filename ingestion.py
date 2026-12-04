import os
import uuid
import ollama
import pymupdf

from io import BytesIO
from PIL import Image
from pathlib import Path
from tempfile import TemporaryDirectory

from llama_index.core.schema import TextNode
from llama_index.readers.file import PDFReader
from llama_index.core import Document, VectorStoreIndex, StorageContext
from llama_index.vector_stores.postgres import PGVectorStore

from outils import charger_clip
from rag import embed_model


def indexer_pdf(contenu: bytes, nom: str):

    documents = []
    images_clip = []
    nb_images = 0
    nb_tables = 0

    if len(contenu) > 20 * 1024 * 1024:
        raise ValueError("Le PDF dépasse 20 Mo.")

    with TemporaryDirectory() as dossier:

        chemin = Path(dossier) / "document.pdf"
        chemin.write_bytes(contenu)

        with pymupdf.open(chemin) as pdf:

            if len(pdf) > 50:
                raise ValueError("Maximum 50 pages par document.")

            pages = PDFReader().load_data(file=chemin)

            # Extraction du texte
            for numero, page in enumerate(pages, start=1):

                documents.append(Document(
                    text=page.text,
                    metadata={
                        "source": nom,
                        "page": numero,
                        "type": "text"
                    }
                ))

            for numero, page in enumerate(pdf, start=1):

                # Extraction des tableaux
                for table in page.find_tables().tables:

                    documents.append(Document(
                        text=table.to_markdown(),
                        metadata={
                            "source": nom,
                            "page": numero,
                            "type": "table"
                        }
                    ))

                    nb_tables += 1

                # Extraction des images
                for info in page.get_image_info():

                    rect = pymupdf.Rect(info["bbox"])

                    image = page.get_pixmap(
                        clip=rect,
                        dpi=96
                    ).tobytes("png")

                    print(
                        f"Analyse image {nb_images + 1} - Page {numero}",
                        flush=True
                    )

                    response = ollama.Client(timeout=120).chat(
                        model="qwen2.5vl:3b",
                        messages=[{
                            "role": "user",
                            "content": "Décris cette image en français en 50 mots maximum.",
                            "images": [image]
                        }],
                        options={
                            "num_predict": 100,
                            "temperature": 0
                        }
                    )

                    description = response.message.content

                    documents.append(Document(
                        text=description,
                        metadata={
                            "source": nom,
                            "page": numero,
                            "type": "image"
                        }
                    ))

                    # Génération de l'embedding CLIP
                    with Image.open(BytesIO(image)) as img:

                        vecteur = charger_clip().encode(
                            img.convert("RGB"),
                            normalize_embeddings=True
                        ).tolist()

                    images_clip.append(
                        TextNode(
                            text=description,
                            embedding=vecteur,
                            metadata={
                                "source": nom,
                                "page": numero,
                                "type": "image"
                            }
                        )
                    )

                    nb_images += 1

    # Stockage des embeddings textuels
    vector_store = PGVectorStore.from_params(
        database=os.environ["DB_NAME"],
        host=os.environ["DB_HOST"],
        password=os.environ["DB_PASSWORD"],
        port=int(os.environ["DB_PORT"]),
        user=os.environ["DB_USER"],
        table_name="pdf_" + uuid.uuid4().hex,
        embed_dim=384
    )

    index = VectorStoreIndex.from_documents(
        documents,
        storage_context=StorageContext.from_defaults(
            vector_store=vector_store
        ),
        embed_model=embed_model
    )

    # Stockage des embeddings CLIP
    image_store = PGVectorStore.from_params(
        database=os.environ["DB_NAME"],
        host=os.environ["DB_HOST"],
        password=os.environ["DB_PASSWORD"],
        port=int(os.environ["DB_PORT"]),
        user=os.environ["DB_USER"],
        table_name="images_" + uuid.uuid4().hex,
        embed_dim=512
    )

    if images_clip:
        image_store.add(images_clip)

    print("Indexation terminée !")
    print("Images CLIP :", len(images_clip))

    return index, {
        "pages": len(pages),
        "images": nb_images,
        "tables": nb_tables,
        "image_store": image_store if images_clip else None
    }