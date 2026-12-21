
import os
import sys
import time
import subprocess

import httpx


PORT = 8001

URL = f"http://127.0.0.1:{PORT}"

os.environ["MAINTIDOC_API_URL"] = URL

serveur = subprocess.Popen([
    sys.executable,
    "-m",
    "uvicorn",
    "backend:app",
    "--host",
    "127.0.0.1",
    "--port",
    str(PORT)
])

try:

    pret = False

    for _ in range(30):

        if serveur.poll() is not None:

            raise RuntimeError(
                "FastAPI n'a pas démarré."
            )

        try:

            resultat = httpx.get(
                URL + "/openapi.json",
                timeout=2
            )

            routes = resultat.json()["paths"]

            if "/ask" in routes and "/analyze" in routes:

                pret = True
                break

        except httpx.HTTPError:

            pass

        time.sleep(1)

    if not pret:

        raise RuntimeError(
            "Backend indisponible ou incomplet."
        )

    print("FastAPI prêt : /ask et /analyze disponibles.")

    subprocess.run([
        sys.executable,
        "bot_telegram.py"
    ])

except KeyboardInterrupt:

    print("Arrêt de MaintiDoc.")

finally:

    if serveur.poll() is None:

        serveur.terminate()
        serveur.wait()
