"""Modelos de datos de GameScout.

Define las tablas ``ProductType`` y ``Product`` usando SQLModel, junto con
la función de utilidad para crear el esquema en SQLite. Ambos modelos
combinan la capa de tabla (SQLModel con ``table=True``) con validaciones
de Pydantic sobre los campos que lo requieren.

Nota importante: como ambos modelos usan table=True, las validaciones de
Pydantic (@field_validator) NO se ejecutan si se instancian con el
constructor directo (ej. Product(product_id=0, ...)). Es una limitación
conocida de SQLModel: table=True modelos usan el __init__ de SQLAlchemy
por debajo. Para que las validaciones se disparen, siempre se debe
instanciar con Product.model_validate({...}) en vez de Product(**datos).
"""

from datetime import datetime
from typing import List, Optional

from pydantic import field_validator
from sqlmodel import Field, Relationship, SQLModel, create_engine


class ProductType(SQLModel, table=True):
    """Categoría o tipo de un producto (ej. "Action", "RPG", "Nintendo Switch").

    Attributes:
        id: Identificador autoincremental de la tabla.
        name: Nombre único del tipo/categoría.
        products: Lista de productos asociados a este tipo.
    """

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(unique=True)

    products: List["Product"] = Relationship(back_populates="type")

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, value: str) -> str:
        """Valida que el nombre del tipo no esté vacío.

        Args:
            value: Valor propuesto para el campo name.

        Returns:
            El valor validado, sin espacios en los extremos.

        Raises:
            ValueError: Si el valor está vacío.
        """
        if not value or not value.strip():
            raise ValueError("El nombre de ProductType no puede estar vacío.")
        return value.strip()


class Product(SQLModel, table=True):
    """Producto individual extraído del catálogo de videojuegos.

    Attributes:
        id: Identificador autoincremental de la tabla.
        product_id: Identificador del producto según la URL de origen.
        title: Título del producto.
        price_eur: Precio en euros, almacenado como número.
        scraped_at: Marca de tiempo de cuándo fue extraído el producto.
        type_id: Llave foránea hacia ProductType.id.
        type: Instancia de ProductType asociada (relación navegable).
    """

    id: int | None = Field(default=None, primary_key=True)
    product_id: int
    title: str
    price_eur: float
    scraped_at: datetime = Field(default_factory=datetime.utcnow)
    type_id: int | None = Field(default=None, foreign_key="producttype.id")

    type: Optional[ProductType] = Relationship(back_populates="products")

    @field_validator("product_id")
    @classmethod
    def product_id_positive(cls, value: int) -> int:
        """Valida que product_id sea mayor o igual a 1.

        Args:
            value: Valor propuesto para product_id.

        Returns:
            El valor validado.

        Raises:
            ValueError: Si el valor es menor a 1.
        """
        if value < 1:
            raise ValueError("product_id debe ser mayor o igual a 1.")
        return value

    @field_validator("price_eur")
    @classmethod
    def price_non_negative(cls, value: float) -> float:
        """Valida que price_eur no sea negativo.

        Args:
            value: Valor propuesto para price_eur.

        Returns:
            El valor validado.

        Raises:
            ValueError: Si el valor es negativo.
        """
        if value < 0:
            raise ValueError("price_eur debe ser mayor o igual a 0.")
        return value

    @field_validator("title")
    @classmethod
    def title_not_empty(cls, value: str) -> str:
        """Valida que el título no esté vacío.

        Args:
            value: Valor propuesto para title.

        Returns:
            El valor validado, sin espacios en los extremos.

        Raises:
            ValueError: Si el valor está vacío.
        """
        if not value or not value.strip():
            raise ValueError("El título del producto no puede estar vacío.")
        return value.strip()


def get_engine(database_url: str = "sqlite:///data/gamescout.db"):
    """Crea el engine de SQLModel para SQLite.

    Args:
        database_url: URL de conexión a la base de datos.

    Returns:
        Instancia de Engine configurada.
    """
    return create_engine(database_url, echo=False)


def create_db_and_tables(engine=None) -> None:
    """Crea las tablas ProductType y Product en SQLite.

    Args:
        engine: Engine a usar. Si no se entrega, se crea uno con get_engine().

    Returns:
        None.
    """
    if engine is None:
        engine = get_engine()
    SQLModel.metadata.create_all(engine)
