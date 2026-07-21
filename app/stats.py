"""Cálculos numéricos acelerados con Numba sobre los precios del catálogo.

Contiene funciones puras que reciben arreglos NumPy (nunca DataFrames ni
listas de Python) y recorren los datos "a mano" con loops explícitos,
decoradas con @numba.njit para acelerar su ejecución.
"""

from typing import Tuple

import numpy as np
from numba import njit


@njit
def category_stats(
    prices: np.ndarray, type_ids: np.ndarray
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Calcula estadísticas descriptivas por categoría.

    Recorre los arreglos `prices` y `type_ids` en paralelo (misma
    posición = mismo producto) y, para cada categoría distinta presente,
    acumula cantidad, precio mínimo, máximo, promedio y desviación
    estándar, sin usar pandas.groupby ni vectorización NumPy de alto
    nivel para el cálculo en sí.

    Args:
        prices: Arreglo de precios (float64), uno por producto.
        type_ids: Arreglo de ids de categoría (int64), uno por producto,
            en el mismo orden que `prices`.

    Returns:
        Tupla de 6 arreglos paralelos (mismo índice = misma categoría):
        (ids_unicos, cantidades, minimos, maximos, promedios,
        desviaciones_estandar).
    """
    ids_unicos = np.unique(type_ids)
    n_categorias = len(ids_unicos)

    cantidades = np.zeros(n_categorias, dtype=np.int64)
    minimos = np.full(n_categorias, np.inf, dtype=np.float64)
    maximos = np.full(n_categorias, -np.inf, dtype=np.float64)
    sumas = np.zeros(n_categorias, dtype=np.float64)
    sumas_cuadrado = np.zeros(n_categorias, dtype=np.float64)

    for i in range(len(prices)):
        precio = prices[i]
        tid = type_ids[i]
        for j in range(n_categorias):
            if ids_unicos[j] == tid:
                cantidades[j] += 1
                sumas[j] += precio
                sumas_cuadrado[j] += precio * precio
                if precio < minimos[j]:
                    minimos[j] = precio
                if precio > maximos[j]:
                    maximos[j] = precio
                break

    promedios = np.zeros(n_categorias, dtype=np.float64)
    desviaciones = np.zeros(n_categorias, dtype=np.float64)
    for j in range(n_categorias):
        if cantidades[j] > 0:
            promedios[j] = sumas[j] / cantidades[j]
            varianza = (sumas_cuadrado[j] / cantidades[j]) - (promedios[j] ** 2)
            desviaciones[j] = np.sqrt(varianza) if varianza > 0 else 0.0

    return ids_unicos, cantidades, minimos, maximos, promedios, desviaciones


@njit
def price_zscores(prices: np.ndarray, type_ids: np.ndarray) -> np.ndarray:
    """Calcula el z-score de cada producto respecto a su propia categoría.

    Obtiene promedio y desviación estándar por categoría con
    `category_stats` y luego recorre cada producto calculando su
    z-score usando las estadísticas de su propia categoría, no las
    del catálogo completo.

    Args:
        prices: Arreglo de precios (float64), uno por producto.
        type_ids: Arreglo de ids de categoría (int64), uno por producto,
            en el mismo orden que `prices`.

    Returns:
        Arreglo de z-scores (float64), mismo orden y longitud que
        `prices`.
    """
    ids_unicos, _, _, _, promedios, desviaciones = category_stats(prices, type_ids)

    zscores = np.zeros(len(prices), dtype=np.float64)
    for i in range(len(prices)):
        tid = type_ids[i]
        for j in range(len(ids_unicos)):
            if ids_unicos[j] == tid:
                if desviaciones[j] > 0:
                    zscores[i] = (prices[i] - promedios[j]) / desviaciones[j]
                else:
                    zscores[i] = 0.0
                break

    return zscores


def price_zscores_python(prices: np.ndarray, type_ids: np.ndarray) -> np.ndarray:
    """Versión en Python puro (sin @njit) de price_zscores, para benchmark.

    Misma lógica que `price_zscores` pero sin el decorador de Numba,
    usada únicamente para comparar tiempos de ejecución en el dashboard.

    Args:
        prices: Arreglo de precios (float64), uno por producto.
        type_ids: Arreglo de ids de categoría (int64), uno por producto.

    Returns:
        Arreglo de z-scores (float64), mismo orden y longitud que
        `prices`.
    """
    ids_unicos = list(set(type_ids.tolist()))
    promedios = {}
    desviaciones = {}

    for tid in ids_unicos:
        precios_categoria = [
            prices[i] for i in range(len(prices)) if type_ids[i] == tid
        ]
        promedio = sum(precios_categoria) / len(precios_categoria)
        varianza = sum((p - promedio) ** 2 for p in precios_categoria) / len(
            precios_categoria
        )
        promedios[tid] = promedio
        desviaciones[tid] = varianza ** 0.5

    zscores = np.zeros(len(prices), dtype=np.float64)
    for i in range(len(prices)):
        tid = type_ids[i]
        if desviaciones[tid] > 0:
            zscores[i] = (prices[i] - promedios[tid]) / desviaciones[tid]
        else:
            zscores[i] = 0.0

    return zscores
