import os
import re
from flask import Flask, render_template, request

from funciones.borrar_libros import borrar_libros
from funciones.descargar_libros import CARPETA_LIBROS, descargar_top_libros
from funciones.palabras_clave import obtener_palabras_representativas
from funciones.procesar_pyspark import generar_vectores_y_similitud
from funciones.recomendar import recomendar_libros

app = Flask(__name__)


def listar_libros_descargados() -> list[str]:
    if not os.path.exists(CARPETA_LIBROS):
        return []
    return sorted([
        f for f in os.listdir(CARPETA_LIBROS)
        if os.path.isfile(os.path.join(CARPETA_LIBROS, f)) and f.lower().endswith(".txt")
    ])


def formatear_titulo_libro(nombre_archivo: str) -> str:
    if not nombre_archivo:
        return ""
    base = os.path.basename(str(nombre_archivo))
    sin_ext = re.sub(r"\.txt$", "", base, flags=re.IGNORECASE)
    sin_id = re.sub(r"^\d+_", "", sin_ext)

    # Quita paréntesis completos al final (ej. "(103863)") y paréntesis cortados (ej. "(443")
    sin_parentesis = re.sub(r"\s*\([^)]*\)?\s*$", "", sin_id).strip()

    partes = re.split(r"\s+by\s+", sin_parentesis, maxsplit=1, flags=re.IGNORECASE)
    if len(partes) == 2:
        titulo, autor = partes[0].strip(), partes[1].strip()
        return f"{titulo} — {autor}"

    return sin_parentesis


def enriquecer_recomendaciones(resultados) -> list[dict]:
    if not resultados:
        return []

    enriquecidos = []
    for item in resultados:
        if isinstance(item, dict):
            nuevo = dict(item)
            raw_sim = nuevo.get("similitud", nuevo.get("score", 0.0))
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            nuevo = {"libro": item[0], "similitud": item[1]}
            raw_sim = item[1]
        else:
            nuevo = {"libro": item, "similitud": None}
            raw_sim = None

        if raw_sim is not None:
            sim_float = float(raw_sim)
            pct = sim_float * 100.0
            ancho = min(max(pct * 4.0, 4.0), 100.0)
            nuevo.update({
                "sim_float": sim_float,
                "pct_fmt": f"{pct:.2f}%",
                "sim_fmt": f"{sim_float:.4f}",
                "sim_exacto": f"{sim_float:.6f}",
                "ancho": f"{ancho:.1f}",
            })
        else:
            nuevo["sim_float"] = None
            nuevo["ancho"] = "0.0"

        enriquecidos.append(nuevo)

    return enriquecidos


@app.context_processor
def inject_helpers():
    return {"formatear_titulo": formatear_titulo_libro}


def manejar_accion(accion: str, form) -> tuple[str | None, list | None, str | None, list[dict] | None, str | None]:
    mensaje = None
    palabras_resultado = None
    libro_descrito = None
    recomendaciones_resultado = None
    libro_base_rec = None

    if accion == "descargar":
        n = int(form.get("cantidad_descarga", 5))
        descargados = descargar_top_libros(n)
        mensaje = f"Se descargaron {len(descargados)} libros en formato .txt."

    elif accion == "similitud":
        res = generar_vectores_y_similitud()
        mensaje = f"Matriz y vectores generados para {res['total_libros']} libros."

    elif accion == "palabras":
        libro_descrito = form.get("libro_palabras")
        k = int(form.get("cantidad_palabras", 10))
        palabras_resultado = obtener_palabras_representativas(libro_descrito, k)

    elif accion == "recomendar":
        libro_base_rec = form.get("libro_recomendar")
        m = int(form.get("cantidad_recomendaciones", 3))
        raw_recs = recomendar_libros(libro_base_rec, m)
        recomendaciones_resultado = enriquecer_recomendaciones(raw_recs)

    elif accion == "borrar":
        borrar_todo = form.get("borrar_todo") == "1"
        archivo_seleccionado = form.get("libro_borrar")
        archivos = [archivo_seleccionado] if archivo_seleccionado and not borrar_todo else []

        res = borrar_libros(
            archivos=archivos,
            borrar_todos=borrar_todo,
            limpiar_salida=True,
        )

        if not res["eliminados"]:
            raise ValueError("No se eliminó ningún archivo (verifica la selección).")

        extra = (
            " Se limpiaron los resultados previos de PySpark para evitar datos desactualizados."
            if res["salida_limpiada"]
            else ""
        )
        mensaje = f"Se eliminaron {len(res['eliminados'])} libro(s).{extra}"

    return mensaje, palabras_resultado, libro_descrito, recomendaciones_resultado, libro_base_rec


@app.route("/", methods=["GET", "POST"])
def index():
    libros = listar_libros_descargados()
    mensaje = None
    error = None
    palabras_resultado = None
    libro_descrito = None
    recomendaciones_resultado = None
    libro_base_rec = None

    if request.method == "POST":
        accion = request.form.get("accion", "")
        try:
            (
                mensaje,
                palabras_resultado,
                libro_descrito,
                recomendaciones_resultado,
                libro_base_rec,
            ) = manejar_accion(accion, request.form)
            libros = listar_libros_descargados()
        except Exception as e:
            error = str(e)

    return render_template(
        "index.html",
        libros=libros,
        mensaje=mensaje,
        error=error,
        palabras_resultado=palabras_resultado,
        libro_descrito=libro_descrito,
        recomendaciones_resultado=recomendaciones_resultado,
        libro_base_rec=libro_base_rec,
    )


if __name__ == "__main__":
    app.run(debug=True)