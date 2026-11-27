"""Configuración centralizada del pipeline FreshMart.

La idea es mantener aquí todo lo que cambia entre campañas. Así la lógica
de limpieza y validación no se llena de valores mágicos ni de rutas fijas.
"""

from __future__ import annotations

from enum import Enum
from pathlib import Path


class Campaign(Enum):
    """Campañas soportadas por el pipeline.

    Usar un Enum evita errores silenciosos por typos en strings.
    """

    VERANO = "verano"
    PRIMAVERA = "primavera"


# Esquema estándar que debe existir después del mapping.
REQUIRED_COLUMNS = [
    "venta_id",
    "cliente_id",
    "producto_id",
    "fecha_compra",
    "cantidad",
    "precio",
    "descuento_pct",
    "tienda_id",
    "campana",
]


# Traducción de nombres de columnas desde el origen al esquema común.
COLUMN_MAPPINGS: dict[Campaign, dict[str, str]] = {
    Campaign.VERANO: {},
    Campaign.PRIMAVERA: {
        "id_transaccion": "venta_id",
        "id_cliente": "cliente_id",
        "id_producto": "producto_id",
        "fecha_venta": "fecha_compra",
        "unidades": "cantidad",
        "importe": "precio",
        "descuento": "descuento_pct",
        "almacen": "tienda_id",
        "promocion": "campana",
    },
}


# Particularidades de limpieza por campaña.
CAMPAIGN_CONFIG: dict[Campaign, dict[str, object]] = {
    Campaign.VERANO: {
        # Verano guarda el precio como string con símbolo monetario.
        "precio_es_string": True,
        # Verano mezcla formatos de fecha, por eso usamos parsing flexible.
        "fechas_mixtas": True,
        # En verano el anónimo viene como NULL.
        "anonimo_valor": None,
    },
    Campaign.PRIMAVERA: {
        # Primavera ya trae el precio numérico.
        "precio_es_string": False,
        # Primavera usa un formato consistente.
        "fechas_mixtas": False,
        # En primavera el anónimo viene como -1.
        "anonimo_valor": -1,
    },
}


# Rutas base. Mantenerlas aquí evita hardcodear paths en el código de negocio.
ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
SILVER_DIR = DATA_DIR / "silver"
GOLD_DIR = DATA_DIR / "gold"


# Rangos válidos de fecha para validar que cada campaña cae en su período real.
DATE_RANGES: dict[Campaign, tuple[str, str]] = {
    Campaign.VERANO: ("2024-06-15", "2024-09-15"),
    Campaign.PRIMAVERA: ("2024-03-01", "2024-05-31"),
}
