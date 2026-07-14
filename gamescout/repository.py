"""Capa de persistencia de GameScout.

Contiene ProductRepository, encargado de todas las operaciones de lectura
y escritura sobre las tablas ProductType y Product, evitando duplicados y
manejando las sesiones/transacciones de SQLModel.

Nota: las instancias de Product y ProductType se crean con model_validate()
en vez del constructor directo, porque en SQLModel los modelos con
table=True no ejecutan las validaciones de Pydantic (@field_validator) si
se instancian con el constructor normal (ver models.py).
"""

from typing import List, Sequence

from sqlalchemy import Engine
from sqlmodel import Session, select

from gamescout.models import Product, ProductType, get_engine


class ProductRepository:
    """Repositorio de acceso a datos para Product y ProductType.

    Attributes:
        engine: Engine de SQLAlchemy/SQLModel usado para abrir sesiones.
    """

    def __init__(self, engine: Engine | None = None) -> None:
        """Inicializa el repositorio.

        Args:
            engine: Engine ya configurado. Si no se entrega, se obtiene
                uno mediante gamescout.models.get_engine().

        Returns:
            None.
        """
        self.engine: Engine = engine if engine is not None else get_engine()

    def get_or_create_type(
        self, name: str, session: Session | None = None
    ) -> ProductType:
        """Busca un ProductType por nombre o lo crea si no existe.

        Args:
            name: Nombre del tipo/categoría a buscar o crear.
            session: Sesión existente a reutilizar. Si no se entrega, se
                abre y cierra una sesión nueva internamente.

        Returns:
            La instancia (existente o recién creada) de ProductType, ya
            persistida y con su id asignado.
        """
        if session is not None:
            return self._get_or_create_type(name, session)

        with Session(self.engine) as new_session:
            return self._get_or_create_type(name, new_session)

    def _get_or_create_type(self, name: str, session: Session) -> ProductType:
        """Lógica interna de get_or_create_type, usando una sesión dada.

        Args:
            name: Nombre del tipo/categoría a buscar o crear.
            session: Sesión activa a usar para la consulta/creación.

        Returns:
            La instancia de ProductType, persistida y con su id asignado.
        """
        statement = select(ProductType).where(ProductType.name == name)
        existing = session.exec(statement).first()
        if existing is not None:
            return existing

        product_type = ProductType.model_validate({"name": name})
        session.add(product_type)
        session.commit()
        session.refresh(product_type)
        return product_type

    def upsert_products(self, products: Sequence[dict]) -> int:
        """Inserta o actualiza productos evitando duplicados por product_id.

        Para cada elemento de products se resuelve (o crea) su ProductType
        mediante get_or_create_type(), y luego se inserta el Product si no
        existe uno con el mismo product_id, o se actualiza si ya existía.

        Args:
            products: Secuencia de diccionarios con llaves product_id,
                title, price_eur y type_name.

        Returns:
            La cantidad de productos procesados (insertados o
            actualizados).
        """
        processed = 0
        with Session(self.engine) as session:
            for item in products:
                product_type = self.get_or_create_type(
                    item["type_name"], session=session
                )

                statement = select(Product).where(
                    Product.product_id == item["product_id"]
                )
                existing = session.exec(statement).first()

                if existing is not None:
                    existing.title = item["title"]
                    existing.price_eur = item["price_eur"]
                    existing.type_id = product_type.id
                    session.add(existing)
                else:
                    new_product = Product.model_validate(
                        {
                            "product_id": item["product_id"],
                            "title": item["title"],
                            "price_eur": item["price_eur"],
                            "type_id": product_type.id,
                        }
                    )
                    session.add(new_product)

                processed += 1

            session.commit()
        return processed

    def get_top_n(self, n: int) -> List[Product]:
        """Obtiene los n productos más caros, con su tipo cargado.

        Args:
            n: Cantidad de productos a retornar.

        Returns:
            Lista de instancias Product ordenadas por price_eur
            descendente. El nombre del tipo se accede vía la relación
            product.type.name.
        """
        with Session(self.engine) as session:
            statement = select(Product).order_by(Product.price_eur.desc()).limit(n)
            results = session.exec(statement).all()
            for product in results:
                _ = product.type.name if product.type else None
            return list(results)

    def get_products_by_type(self, type_name: str) -> List[Product]:
        """Obtiene todos los productos que pertenecen a un tipo dado.

        Args:
            type_name: Nombre del ProductType a filtrar.

        Returns:
            Lista de instancias Product asociadas a ese tipo. Lista vacía
            si el tipo no existe o no tiene productos.
        """
        with Session(self.engine) as session:
            statement = select(ProductType).where(ProductType.name == type_name)
            product_type = session.exec(statement).first()
            if product_type is None:
                return []

            statement = select(Product).where(Product.type_id == product_type.id)
            return list(session.exec(statement).all())
