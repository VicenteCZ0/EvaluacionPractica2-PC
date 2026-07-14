"""Scraper de GameScout.

Recorre el catálogo de videojuegos de https://sandbox.oxylabs.io/products
usando Selenium en modo headless, extrayendo product_id, título, tipo y
precio de cada tarjeta de producto a través de varias páginas de
resultados.
"""

import logging

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

BASE_URL: str = "https://sandbox.oxylabs.io/products"

logger = logging.getLogger(__name__)


def build_driver() -> webdriver.Chrome:
    """Crea una instancia de Chrome WebDriver en modo headless.

    Returns:
        Instancia de webdriver.Chrome configurada en modo headless, con
        un tamaño de ventana fijo para evitar layouts responsivos
        inesperados.
    """
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    return webdriver.Chrome(options=options)


def parse_price(raw_price: str) -> float:
    """Limpia y convierte un precio en formato string a float.

    Args:
        raw_price: Precio tal como aparece en la tarjeta, ej. "91,99 €".

    Returns:
        El precio como número float, ej. 91.99.
    """
    cleaned = raw_price.replace("€", "").strip()
    cleaned = cleaned.replace(",", ".")
    return float(cleaned)


def extract_card_data(card: WebElement) -> dict:
    """Extrae los datos de una tarjeta de producto individual.

    Args:
        card: Elemento WebElement correspondiente a un .product-card.

    Returns:
        Diccionario con las llaves product_id, title, type_name y
        price_eur, listo para pasar a ProductRepository.upsert_products().
    """
    link = card.find_element(By.CSS_SELECTOR, ".card-header")
    href = link.get_attribute("href")
    product_id = int(href.rstrip("/").split("/")[-1])

    title = card.find_element(By.CSS_SELECTOR, ".title").text
    type_name = " ".join(card.find_element(By.CSS_SELECTOR, ".category").text.split())
    raw_price = card.find_element(By.CSS_SELECTOR, ".price-wrapper").text
    price_eur = parse_price(raw_price)

    return {
        "product_id": product_id,
        "title": title,
        "type_name": type_name,
        "price_eur": price_eur,
    }


def scrape_pages(driver: webdriver.Chrome, num_pages: int = 5) -> list[dict]:
    """Recorre varias páginas del catálogo y extrae todos sus productos.

    Args:
        driver: Instancia de Chrome WebDriver ya creada (ver
            build_driver()).
        num_pages: Cantidad de páginas de resultados a recorrer,
            siguiendo el parámetro ?page=N de la paginación real del
            sitio.

    Returns:
        Lista de diccionarios, uno por producto extraído exitosamente.
        Las tarjetas que fallan durante la extracción se omiten (no se
        incluyen en el resultado) y quedan registradas como advertencia.
    """
    all_products: list[dict] = []

    for page in range(1, num_pages + 1):
        driver.get(f"{BASE_URL}?page={page}")

        WebDriverWait(driver, 10).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".product-card"))
        )

        cards = driver.find_elements(By.CSS_SELECTOR, ".product-card")
        for card in cards:
            try:
                data = extract_card_data(card)
                all_products.append(data)
            except Exception as exc:  # noqa: BLE001
                logger.warning("No se pudo extraer una tarjeta: %s", exc)
                continue

    return all_products
