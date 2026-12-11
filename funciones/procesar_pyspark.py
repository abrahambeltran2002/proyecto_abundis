import json
import math
import os
import re
import string
from collections import Counter

import nltk
from nltk.corpus import stopwords
from pyspark.ml.feature import HashingTF, IDF
from pyspark.sql import SparkSession

CARPETA_LIBROS = "libros_txt"
CARPETA_SALIDA = "salida_pyspark"

_SPARK_SESSION = None
_STOP_SET = None
_PATRON_PALABRAS = re.compile(r"[a-z]{2,}")
_TABLA_PUNTUACION = str.maketrans("", "", string.punctuation)


def _obtener_spark() -> SparkSession:
    global _SPARK_SESSION
    if _SPARK_SESSION is None:
        _SPARK_SESSION = (
            SparkSession.builder
            .appName("SimilitudLibrosGutenberg")
            .master("local[*]")
            .config("spark.ui.showConsoleProgress", "false")
            .config("spark.sql.shuffle.partitions", "4")
            .getOrCreate()
        )
    return _SPARK_SESSION


def _obtener_stopwords() -> set[str]:
    global _STOP_SET
    if _STOP_SET is None:
        try:
            _STOP_SET = set(stopwords.words("english"))
        except LookupError:
            nltk.download("stopwords", quiet=True)
            _STOP_SET = set(stopwords.words("english"))
    return _STOP_SET


def _tokenizar_texto(texto_crudo: str, stop_set: set[str]) -> list[str]:
    if not texto_crudo:
        return []
    limpio = texto_crudo.lower().translate(_TABLA_PUNTUACION)
    return [tok for tok in _PATRON_PALABRAS.findall(limpio) if tok not in stop_set]


def _vector_a_dict_disperso(vec) -> dict[int, float]:
    """Convierte un vector Dense o Sparse de Spark a {indice: valor} no nulo."""
    if vec is None:
        return {}
    if hasattr(vec, "indices") and hasattr(vec, "values"):
        return {
            int(idx): float(val)
            for idx, val in zip(vec.indices, vec.values)
            if float(val) != 0.0
        }
    return {
        i: float(val)
        for i, val in enumerate(vec)
        if float(val) != 0.0
    }


def generar_vectores_y_similitud(
    carpeta_libros: str = CARPETA_LIBROS,
    carpeta_salida: str = CARPETA_SALIDA,
):
    os.makedirs(carpeta_salida, exist_ok=True)
    stop_set = _obtener_stopwords()

    archivos = sorted([
        f for f in os.listdir(carpeta_libros)
        if os.path.isfile(os.path.join(carpeta_libros, f)) and f.lower().endswith(".txt")
    ])

    if len(archivos) < 2:
        raise ValueError("Necesitas al menos 2 libros descargados para calcular similitudes.")

    conteos_por_libro: dict[str, Counter] = {}
    filas_spark = []

    for nombre in archivos:
        ruta = os.path.join(carpeta_libros, nombre)
        with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
            texto = f.read()
        tokens = _tokenizar_texto(texto, stop_set)
        conteos_por_libro[nombre] = Counter(tokens)
        filas_spark.append((nombre, tokens))

    spark = _obtener_spark()
    df = spark.createDataFrame(filas_spark, ["libro", "tokens"])

    num_features = 2048
    hashing_tf = HashingTF(inputCol="tokens", outputCol="tf", numFeatures=num_features)
    df_tf = hashing_tf.transform(df)

    idf = IDF(inputCol="tf", outputCol="tfidf")
    modelo_idf = idf.fit(df_tf)
    df_tfidf = modelo_idf.transform(df_tf)

    filas_tfidf = df_tfidf.select("libro", "tfidf").collect()

    vectores_disco: dict[str, list[dict]] = {}
    pesos_sparse: dict[str, dict[int, float]] = {}
    normas: dict[str, float] = {}

    for fila in filas_tfidf:
        libro = fila["libro"]
        sparse_map = _vector_a_dict_disperso(fila["tfidf"])
        pesos_sparse[libro] = sparse_map
        normas[libro] = math.sqrt(sum(v * v for v in sparse_map.values()))

        frecuencias = conteos_por_libro.get(libro, Counter())
        pesos_palabras: dict[str, float] = {}

        for palabra in frecuencias:
            idx = int(hashing_tf.indexOf(palabra))
            peso = sparse_map.get(idx, 0.0)
            if peso > 0.0:
                pesos_palabras[palabra] = round(peso, 6)

        palabras_ordenadas = sorted(
            pesos_palabras.items(),
            key=lambda item: item[1],
            reverse=True,
        )
        vectores_disco[libro] = [
            {"palabra": p, "peso": w} for p, w in palabras_ordenadas[:300]
        ]

    # Cálculo simétrico de matriz de similitud coseno (solo pares j > i)
    libros_ordenados = [f["libro"] for f in filas_tfidf]
    matriz_similitud: dict[str, dict[str, float]] = {
        lib: {lib: 1.0} for lib in libros_ordenados
    }

    total = len(libros_ordenados)
    for i in range(total):
        lib_a = libros_ordenados[i]
        vec_a = pesos_sparse[lib_a]
        norm_a = normas[lib_a]

        for j in range(i + 1, total):
            lib_b = libros_ordenados[j]
            vec_b = pesos_sparse[lib_b]
            norm_b = normas[lib_b]

            if norm_a == 0.0 or norm_b == 0.0 or not vec_a or not vec_b:
                sim = 0.0
            else:
                if len(vec_a) < len(vec_b):
                    dot = sum(val * vec_b.get(k, 0.0) for k, val in vec_a.items())
                else:
                    dot = sum(val * vec_a.get(k, 0.0) for k, val in vec_b.items())
                sim = round(float(dot / (norm_a * norm_b)), 6)

            matriz_similitud[lib_a][lib_b] = sim
            matriz_similitud[lib_b][lib_a] = sim

    with open(os.path.join(carpeta_salida, "vectores_pesos.json"), "w", encoding="utf-8") as f:
        json.dump(vectores_disco, f, ensure_ascii=False, indent=2)

    with open(os.path.join(carpeta_salida, "matriz_similitud.json"), "w", encoding="utf-8") as f:
        json.dump(matriz_similitud, f, ensure_ascii=False, indent=2)

    return {
        "total_libros": len(libros_ordenados),
        "archivos_generados": ["vectores_pesos.json", "matriz_similitud.json"],
    }