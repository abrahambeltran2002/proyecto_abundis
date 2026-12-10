import os
import shutil

CARPETA_LIBROS = "libros_txt"
CARPETA_SALIDA = "salida_pyspark"


def borrar_libros(
    archivos: list[str] | None = None,
    borrar_todos: bool = False,
    carpeta_destino: str = CARPETA_LIBROS,
    limpiar_salida: bool = True,
) -> dict:
    if not os.path.exists(carpeta_destino):
        return {"eliminados": [], "restantes": 0, "salida_limpiada": False}

    eliminados = []

    if borrar_todos:
        for nombre in os.listdir(carpeta_destino):
            ruta = os.path.join(carpeta_destino, nombre)
            if os.path.isfile(ruta) and nombre.lower().endswith(".txt"):
                os.remove(ruta)
                eliminados.append(nombre)
    elif archivos:
        for nombre in archivos:
            nombre_seguro = os.path.basename(nombre)
            ruta = os.path.join(carpeta_destino, nombre_seguro)
            if os.path.isfile(ruta) and nombre_seguro.lower().endswith(".txt"):
                os.remove(ruta)
                eliminados.append(nombre_seguro)

    restantes = len([
        f for f in os.listdir(carpeta_destino)
        if os.path.isfile(os.path.join(carpeta_destino, f)) and f.lower().endswith(".txt")
    ])

    salida_limpiada = False
    if limpiar_salida and eliminados and os.path.exists(CARPETA_SALIDA):
        for nombre in os.listdir(CARPETA_SALIDA):
            ruta = os.path.join(CARPETA_SALIDA, nombre)
            if os.path.isfile(ruta):
                os.remove(ruta)
            elif os.path.isdir(ruta):
                shutil.rmtree(ruta)
        salida_limpiada = True

    return {
        "eliminados": eliminados,
        "restantes": restantes,
        "salida_limpiada": salida_limpiada,
    }