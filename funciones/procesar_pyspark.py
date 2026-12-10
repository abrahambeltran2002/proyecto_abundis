import json
import os
import re
import string
import nltk
from nltk.corpus import stopwords
from pyspark.sql import SparkSession
from pyspark.sql.functions import udf
from pyspark.sql.types import ArrayType, StringType
from pyspark.ml.feature import HashingTF, IDF

CARPETA_LIBROS = "libros_txt"
CARPETA_SALIDA = "salida_pyspark"

def _asegurar_stopwords():
    try:
        stopwords.words("english")
    except LookupError:
        nltk.download("stopwords", quiet=True)

def generar_vectores_y_similitud(carpeta_libros: str = CARPETA_LIBROS, carpeta_salida: str = CARPETA_SALIDA):
    os.makedirs(carpeta_salida, exist_ok=True)
    _asegurar_stopwords()

    stop_set = set(stopwords.words("english"))
    tabla_puntuacion = str.maketrans("", "", string.punctuation)

    archivos = sorted([
        f for f in os.listdir(carpeta_libros)
        if f.lower().endswith(".txt")
    ])

    if len(archivos) < 2:
        raise ValueError("Necesitas al menos 2 libros descargados para calcular similitudes.")

    registros = []
    for nombre in archivos:
        ruta = os.path.join(carpeta_libros, nombre)
        with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
            texto = f.read()
        registros.append((nombre, texto))

    spark = (
        SparkSession.builder
        .appName("SimilitudLibrosGutenberg")
        .master("local[*]")
        .config("spark.ui.showConsoleProgress", "false")
        .getOrCreate()
    )

    try:
        df = spark.createDataFrame(registros, ["libro", "texto"])

        def limpiar_y_tokenizar(texto_crudo):
            if not texto_crudo:
                return []
            minuscula = texto_crudo.lower()
            sin_puntuacion = minuscula.translate(tabla_puntuacion)
            # Conservamos solo palabras de letras de longitud >= 2
            tokens = re.findall(r"[a-z]{2,}", sin_puntuacion)
            return [t for t in tokens if t not in stop_set]

        udf_limpiar = udf(limpiar_y_tokenizar, ArrayType(StringType()))
        df_tokens = df.withColumn("tokens", udf_limpiar("texto"))

        num_features = 2048
        hashing_tf = HashingTF(inputCol="tokens", outputCol="tf", numFeatures=num_features)
        df_tf = hashing_tf.transform(df_tokens)

        idf = IDF(inputCol="tf", outputCol="tfidf")
        modelo_idf = idf.fit(df_tf)
        df_tfidf = modelo_idf.transform(df_tf)

        filas = df_tfidf.select("libro", "tokens", "tfidf").collect()

        #Guarda vectores de pesos y términos frecuentes por libro
        vectores_disco = {}
        pesos_sparse = {}

        for fila in filas:
            libro = fila["libro"]
            tokens = fila["tokens"] or []
            vec = fila["tfidf"]

            #Conteo de frecuencia de términos limpios para asociar palabra con peso TF-IDF
            frecuencias = {}
            for tok in tokens:
                frecuencias[tok] = frecuencias.get(tok, 0) + 1

            pesos_palabras = {}
            for palabra, freq in frecuencias.items():
                idx = int(hashing_tf.indexOf(palabra))
                peso = float(vec[idx]) if idx < len(vec) else 0.0
                if peso > 0:
                    pesos_palabras[palabra] = round(peso, 6)

            #Ordena de mayor a menor peso
            palabras_ordenadas = sorted(
                pesos_palabras.items(),
                key=lambda item: item[1],
                reverse=True
            )

            vectores_disco[libro] = [
                {"palabra": p, "peso": w} for p, w in palabras_ordenadas[:300]
            ]

            #Guarda diccionario disperso {indice: valor} para similitud
            sparse_dict = {}
            for i in range(len(vec)):
                val = float(vec[i])
                if val != 0.0:
                    sparse_dict[str(i)] = val
            pesos_sparse[libro] = sparse_dict

        #Cálculo de matriz de similitud
        libros_ordenados = [f["libro"] for f in filas]
        matriz_similitud = {}

        for lib_a in libros_ordenados:
            matriz_similitud[lib_a] = {}
            vec_a = pesos_sparse[lib_a]
            norma_a = sum(v * v for v in vec_a.values()) ** 0.5

            for lib_b in libros_ordenados:
                if lib_a == lib_b:
                    matriz_similitud[lib_a][lib_b] = 1.0
                    continue

                vec_b = pesos_sparse[lib_b]
                norma_b = sum(v * v for v in vec_b.values()) ** 0.5

                if norma_a == 0 or norma_b == 0:
                    sim = 0.0
                else:
                    #Producto solo sobre índices compartidos
                    if len(vec_a) < len(vec_b):
                        dot = sum(val * vec_b.get(k, 0.0) for k, val in vec_a.items())
                    else:
                        dot = sum(val * vec_a.get(k, 0.0) for k, val in vec_b.items())
                    sim = dot / (norma_a * norma_b)

                matriz_similitud[lib_a][lib_b] = round(float(sim), 6)

        with open(os.path.join(carpeta_salida, "vectores_pesos.json"), "w", encoding="utf-8") as f:
            json.dump(vectores_disco, f, ensure_ascii=False, indent=2)

        with open(os.path.join(carpeta_salida, "matriz_similitud.json"), "w", encoding="utf-8") as f:
            json.dump(matriz_similitud, f, ensure_ascii=False, indent=2)

        return {
            "total_libros": len(libros_ordenados),
            "archivos_generados": ["vectores_pesos.json", "matriz_similitud.json"]
        }

    finally:
        spark.stop() 