import os
import re
import time
import requests
from bs4 import BeautifulSoup

URL_TOP = "https://www.gutenberg.org/browse/scores/top"
CARPETA_LIBROS = "libros_txt"


def descargar_top_libros(n: int, carpeta_destino: str = CARPETA_LIBROS):
    os.makedirs(carpeta_destino, exist_ok=True)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

    resp = requests.get(URL_TOP, headers=headers, timeout=15)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    candidatos = []
    vistos = set()

    for enlace in soup.find_all("a", href=True):
        href = enlace["href"].strip()
        match = re.match(r"^/ebooks/(\d+)$", href)
        if not match:
            continue

        book_id = match.group(1)
        titulo = enlace.get_text(" ", strip=True)
        if book_id not in vistos and titulo and not titulo.lower().startswith("top "):
            vistos.add(book_id)
            candidatos.append((book_id, titulo))

    descargados = []

    for book_id, titulo in candidatos:
        if len(descargados) >= n:
            break

        print("Probando:", book_id, titulo)

        urls_posibles = [
            f"https://www.gutenberg.org/cache/epub/{book_id}/pg{book_id}.txt",
            f"https://www.gutenberg.org/files/{book_id}/{book_id}-0.txt",
            f"https://www.gutenberg.org/files/{book_id}/{book_id}.txt",
            f"https://www.gutenberg.org/ebooks/{book_id}.txt.utf-8",
        ]

        contenido_txt = None
        for url_txt in urls_posibles:
            try:
                r_txt = requests.get(url_txt, headers=headers, timeout=8)
                if r_txt.status_code == 200 and len(r_txt.text) > 500:
                    if "<html" not in r_txt.text[:300].lower():
                        contenido_txt = r_txt.text
                        break
            except requests.RequestException:
                continue

        if contenido_txt:
            nombre_limpio = re.sub(r'[\\/*?:"<>|]', "", titulo)[:60].strip()
            nombre_archivo = f"{book_id}_{nombre_limpio}.txt"
            ruta_archivo = os.path.join(carpeta_destino, nombre_archivo)

            with open(ruta_archivo, "w", encoding="utf-8", errors="ignore") as f:
                f.write(contenido_txt)

            print("Guardado:", nombre_archivo)
            descargados.append({
                "id": book_id,
                "titulo": titulo,
                "archivo": nombre_archivo,
            })
            time.sleep(0.2)

    return descargados