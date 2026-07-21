"""Dashboard interactivo de GameScout con filtros, visualizaciones y estadísticas."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import time  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import plotly.express as px  # noqa: E402
import streamlit as st  # noqa: E402
from sqlmodel import Session, select  # noqa: E402

from app.stats import category_stats, price_zscores, price_zscores_python  # noqa: E402
from gamescout.models import Product, get_engine  # noqa: E402


@st.cache_data
def load_products() -> pd.DataFrame:
    """Carga todos los productos junto con el nombre de su tipo desde la BD.

    Abre una sesión, consulta todos los ``Product`` existentes y arma un
    DataFrame plano combinando los datos propios del producto con el
    nombre de su ``ProductType`` asociado (vía la relación navegable).

    Returns:
        DataFrame con columnas: product_id, title, price_eur, type_name.
    """
    engine = get_engine()
    with Session(engine) as session:
        products = session.exec(select(Product)).all()
        data = [
            {
                "product_id": p.product_id,
                "title": p.title,
                "price_eur": p.price_eur,
                "type_name": p.type.name if p.type else "Sin tipo",
            }
            for p in products
        ]
    return pd.DataFrame(data)


def render_sidebar(df: pd.DataFrame) -> pd.DataFrame:
    """Renderiza los filtros del sidebar y devuelve el DataFrame filtrado.

    Muestra en el sidebar un multiselect de tipos de producto, un slider
    de rango de precio y un campo de búsqueda por título, y aplica los
    tres filtros en cascada sobre el DataFrame recibido.

    Args:
        df: DataFrame completo de productos (columnas product_id, title,
            price_eur, type_name).

    Returns:
        DataFrame filtrado según las selecciones del usuario en el sidebar.
    """
    st.sidebar.header("Filtros")

    tipos_disponibles = sorted(df["type_name"].unique())
    tipos_seleccionados = st.sidebar.multiselect("Tipo de producto", tipos_disponibles)

    precio_min = float(df["price_eur"].min())
    precio_max = float(df["price_eur"].max())
    rango_precio = st.sidebar.slider(
        "Rango de precio (€)", precio_min, precio_max, (precio_min, precio_max)
    )

    busqueda = st.sidebar.text_input("Buscar por título")

    filtrado = df.copy()

    if tipos_seleccionados:
        filtrado = filtrado[filtrado["type_name"].isin(tipos_seleccionados)]

    filtrado = filtrado[
        (filtrado["price_eur"] >= rango_precio[0])
        & (filtrado["price_eur"] <= rango_precio[1])
    ]

    if busqueda:
        filtrado = filtrado[
            filtrado["title"].str.contains(busqueda, case=False, na=False)
        ]

    return filtrado


def render_charts(df: pd.DataFrame) -> None:
    """Renderiza los 3 gráficos Plotly obligatorios sobre los datos filtrados.

    Muestra barras horizontales con el top 10 de productos más caros,
    un histograma de distribución de precios, y un gráfico de precio
    promedio por ProductType.

    Args:
        df: DataFrame ya filtrado (columnas product_id, title, price_eur,
            type_name).

    Returns:
        None.
    """
    st.subheader("Top 10 productos más caros")
    top10 = df.nlargest(10, "price_eur").sort_values("price_eur")
    fig_top10 = px.bar(
        top10,
        x="price_eur",
        y="title",
        orientation="h",
        labels={"price_eur": "Precio (€)", "title": "Producto"},
    )
    st.plotly_chart(fig_top10, use_container_width=True)

    st.subheader("Distribución de precios")
    fig_hist = px.histogram(df, x="price_eur", labels={"price_eur": "Precio (€)"})
    st.plotly_chart(fig_hist, use_container_width=True)

    st.subheader("Precio promedio por tipo")
    promedio_por_tipo = df.groupby("type_name")["price_eur"].mean().reset_index()
    fig_promedio = px.bar(
        promedio_por_tipo,
        x="type_name",
        y="price_eur",
        labels={"type_name": "Tipo", "price_eur": "Precio promedio (€)"},
    )
    st.plotly_chart(fig_promedio, use_container_width=True)


def render_table(df: pd.DataFrame) -> None:
    """Renderiza la tabla interactiva de productos filtrados.

    Muestra product_id, título, tipo y precio formateado en euros.

    Args:
        df: DataFrame ya filtrado (columnas product_id, title, price_eur,
            type_name).

    Returns:
        None.
    """
    st.subheader("Productos filtrados")
    tabla = df[["product_id", "title", "type_name", "price_eur"]].copy()
    tabla["price_eur"] = tabla["price_eur"].apply(lambda p: f"€{p:,.2f}")
    tabla = tabla.rename(
        columns={
            "product_id": "ID",
            "title": "Título",
            "type_name": "Tipo",
            "price_eur": "Precio",
        }
    )
    st.dataframe(tabla, use_container_width=True, hide_index=True)


def render_stats_section(df: pd.DataFrame) -> None:
    """Renderiza el resumen por categoría, outliers y el benchmark Numba.

    Convierte las columnas relevantes del DataFrame filtrado a arreglos
    NumPy, calcula estadísticas por categoría y z-scores con las
    funciones de app/stats.py, y muestra la tabla resumen, la sección
    de outliers/ofertas y el benchmark de rendimiento Python vs Numba.

    Args:
        df: DataFrame ya filtrado (columnas product_id, title, price_eur,
            type_name).

    Returns:
        None.
    """
    st.subheader("Resumen estadístico por categoría")

    if df.empty:
        st.info("No hay productos en el filtro actual.")
        return

    prices = df["price_eur"].to_numpy(dtype=np.float64)
    codigos, categorias = pd.factorize(df["type_name"])
    type_ids = codigos.astype(np.int64)

    ids_unicos, cantidades, minimos, maximos, promedios, desviaciones = (
        category_stats(prices, type_ids)
    )

    resumen = pd.DataFrame(
        {
            "Tipo": [categorias[i] for i in ids_unicos],
            "Cantidad": cantidades,
            "Mínimo (€)": minimos,
            "Máximo (€)": maximos,
            "Promedio (€)": promedios.round(2),
            "Desv. estándar": desviaciones.round(2),
        }
    )
    st.dataframe(resumen, use_container_width=True, hide_index=True)

    st.subheader("Outliers / Ofertas")
    umbral = st.slider("Umbral de |z-score|", 0.5, 5.0, 2.0, step=0.1)

    zscores = price_zscores(prices, type_ids)
    df_outliers = df.copy()
    df_outliers["z_score"] = zscores
    outliers = df_outliers[df_outliers["z_score"].abs() > umbral].sort_values(
        "z_score"
    )

    if outliers.empty:
        st.info("No hay outliers con el umbral actual.")
    else:
        st.dataframe(
            outliers[["product_id", "title", "type_name", "price_eur", "z_score"]],
            use_container_width=True,
            hide_index=True,
        )

    st.subheader("Benchmark: Python puro vs Numba")

    inicio_python = time.perf_counter()
    price_zscores_python(prices, type_ids)
    tiempo_python = time.perf_counter() - inicio_python

    inicio_numba = time.perf_counter()
    price_zscores(prices, type_ids)
    tiempo_numba = time.perf_counter() - inicio_numba

    col1, col2 = st.columns(2)
    col1.metric("Python puro", f"{tiempo_python * 1000:.3f} ms")
    col2.metric("Numba (@njit)", f"{tiempo_numba * 1000:.3f} ms")


def main() -> None:
    """Punto de entrada del dashboard: carga, filtra y renderiza todo.

    Returns:
        None.
    """
    st.set_page_config(page_title="GameScout Dashboard", layout="wide")
    st.title("GameScout Dashboard")

    df = load_products()
    df_filtrado = render_sidebar(df)

    st.caption(f"{len(df_filtrado)} de {len(df)} productos")

    render_charts(df_filtrado)
    render_table(df_filtrado)
    render_stats_section(df_filtrado)


if __name__ == "__main__":
    main()
