"""Punto de entrada de GameScout.

Orquesta el pipeline completo: crea las tablas de la base de datos,
scrapea el catálogo de videojuegos, persiste los productos y muestra
algunas consultas de ejemplo sobre los datos guardados.
"""

import logging

from gamescout.models import create_db_and_tables, get_engine
from gamescout.repository import ProductRepository
from gamescout.scraper import build_driver, scrape_pages

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

NUM_PAGES: int = 5
TOP_N: int = 5


def main() -> None:
    """Ejecuta el pipeline completo de GameScout.

    Returns:
        None.
    """
    engine = get_engine()
    create_db_and_tables(engine)
    logger.info("Base de datos y tablas listas.")

    driver = build_driver()
    try:
        productos = scrape_pages(driver, num_pages=NUM_PAGES)
    finally:
        driver.quit()
    logger.info("Scraping completo: %d productos extraidos.", len(productos))

    repo = ProductRepository(engine)
    procesados = repo.upsert_products(productos)
    logger.info("Persistencia completa: %d productos procesados.", procesados)

    top_productos = repo.get_top_n(TOP_N)
    logger.info("Top %d productos mas caros:", TOP_N)
    for producto in top_productos:
        type_name = producto.type.name if producto.type else "Sin tipo"
        logger.info(
            "  %s - %.2f EUR (%s)",
            producto.title,
            producto.price_eur,
            type_name,
        )


if __name__ == "__main__":
    main()
