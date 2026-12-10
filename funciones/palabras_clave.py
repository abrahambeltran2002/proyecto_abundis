import json
import os

RUTA_VECTORES = os.path.join("salida_pyspark", "vectores_pesos.json")

def obtener_palabras_representativas(nombre_limpio: str, cantidad: int, ruta_json: str = RUTA_VECTORES):
    if not os.path.exists(ruta_json):
        raise FiledNotFoundError("Aun no se han calculado los vectores en disco.")
    
    with open(ruta_json, "r", encoding="utf-8") as f:
        datos = json.load(f)
    
    lista_palabras = datos.get(nombre_limpio, [])
    return lista_palabras[:max(1, int(cantidad))]