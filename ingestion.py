import os
import uuid
import ollama
import pymupdf

from pathlib import Path
from tempfile import TemporaryDirectory
from llama_index.readers.file import PDFReader
from llama_index.core import Document, VectorStoreIndex, StorageContext
from llama_index.vector_stores.postgres import PGVectorStore

from rag import embed_model


def indexer_pdf(contenu: bytes, nom: str):

    documents = []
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

                    print(f"Analyse image {nb_images + 1} - Page {numero}", flush=True)

                    response = ollama.Client(timeout=120).chat(
                        model="qwen2.5vl:3b",
                        messages=[{
                            "role": "user",
                        "content": "Décris le contenu de cette image.",
                        "images": [image],
                    }],
                   )

                    documents.append(Document(
                        text=response.message.content,
                        metadata={
                            "source": nom,
                            "page": numero,
                            "type": "image"
                        }
                    ))

                    nb_images += 1

    # Index indépendant pour chaque PDF importé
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

    return index, {
        "pages": len(pages),
        "images": nb_images,
        "tables": nb_tables
    }