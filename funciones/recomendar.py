import json
import os

RUTA_MATRIZ = os.path.join("salida_pyspark", "matriz_similitud.json")


def recomendar_libros(libro_base: str, cantidad: int, ruta_json: str = RUTA_MATRIZ):
    if not os.path.exists(ruta_json):
        raise FileNotFoundError("Aún no se ha calculado la matriz de similitudes en disco (paso 2).")

    with open(ruta_json, "r", encoding="utf-8") as f:
        matriz = json.load(f)

    fila_sim = matriz.get(libro_base, {})
    similares = [
        {"libro": otro_libro, "similitud": puntaje}
        for otro_libro, puntaje in fila_sim.items()
        if otro_libro != libro_base
    ]

    similares.sort(key=lambda item: item["similitud"], reverse=True)
    return similares[:max(1, int(cantidad))]