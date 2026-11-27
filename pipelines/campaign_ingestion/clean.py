"""Funciones de limpieza para FreshMart.

Cada función resuelve un problema concreto para poder testearla y reutilizarla.
"""

from __future__ import annotations

import logging

import pandas as pd

from .config import CAMPAIGN_CONFIG, COLUMN_MAPPINGS, Campaign, REQUIRED_COLUMNS

logger = logging.getLogger(__name__)


def apply_column_mapping(df: pd.DataFrame, campaign: Campaign) -> pd.DataFrame:
    """Renombra columnas al esquema estándar antes de limpiar datos.

    Esto absorbe las diferencias de formato entre campañas sin duplicar lógica.
    """

    mapping = COLUMN_MAPPINGS[campaign]
    if mapping:
        df = df.rename(columns=mapping).copy()
        logger.info("Mapping aplicado: %s columnas renombradas", len(mapping))

    missing = set(REQUIRED_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"Faltan columnas obligatorias tras el mapping: {sorted(missing)}")

    return df


def remove_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """Elimina filas 100% duplicadas.

    Es una limpieza segura porque no cambia el significado del dato, solo evita doble conteo.
    """

    before = len(df)
    df = df.drop_duplicates().copy()
    removed = before - len(df)
    if removed:
        logger.info("Duplicados eliminados: %s", removed)
    return df


def clean_dates(df: pd.DataFrame, campaign: Campaign) -> pd.DataFrame:
    """Normaliza fecha_compra a datetime.

    Usamos parsing flexible para verano porque mezcla formatos, y un fallback
    con errors='coerce' para no tumbar el pipeline por una fecha rota.
    """

    before_nulls = df["fecha_compra"].isna().sum()

    # Parseamos por patrón porque el dataset mezcla fechas con `/` y con `-`.
    # Hacerlo por bloque evita que pandas aplique una única inferencia global y falle en masa.
    fechas = df["fecha_compra"].astype("string")
    parsed = pd.Series(index=df.index, dtype="datetime64[us]")
    slash_mask = fechas.str.contains("/", na=False)
    iso_mask = fechas.str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)
    human_mask = ~(slash_mask | iso_mask)

    parsed.loc[slash_mask] = pd.to_datetime(fechas.loc[slash_mask], dayfirst=True, errors="coerce")
    parsed.loc[iso_mask] = pd.to_datetime(fechas.loc[iso_mask], errors="coerce")
    parsed.loc[human_mask] = pd.to_datetime(fechas.loc[human_mask], errors="coerce")
    df["fecha_compra"] = parsed

    after_nulls = df["fecha_compra"].isna().sum()
    new_nulls = after_nulls - before_nulls
    if new_nulls > 0:
        logger.warning("%s fechas no pudieron parsearse", new_nulls)
    return df


def clean_prices(df: pd.DataFrame, campaign: Campaign) -> pd.DataFrame:
    """Convierte precio a float.

    El formato cambia entre campañas, así que el tratamiento depende de la configuración.
    """

    config = CAMPAIGN_CONFIG[campaign]
    if config["precio_es_string"]:
        # Limpiamos símbolos, espacios raros y coma decimal antes de castear.
        cleaned = (
            df["precio"]
            .astype(str)
            .str.replace(r"[^0-9,.-]", "", regex=True)
            .str.replace(",", ".", regex=False)
        )
        df["precio"] = pd.to_numeric(cleaned, errors="coerce")
    else:
        df["precio"] = pd.to_numeric(df["precio"], errors="coerce")

    if df["precio"].isna().any():
        raise ValueError("La limpieza de precio generó valores nulos inesperados")

    return df


def mark_anonymous(df: pd.DataFrame, campaign: Campaign) -> pd.DataFrame:
    """Unifica la representación de ventas anónimas.

    El objetivo es tener una sola semántica: cliente_id nulo + bandera booleana.
    """

    anon_value = CAMPAIGN_CONFIG[campaign]["anonimo_valor"]
    if anon_value is not None:
        # Primavera usa -1 como marcador de anónimo; lo convertimos a nulo para estandarizar.
        df.loc[df["cliente_id"] == anon_value, "cliente_id"] = pd.NA

    df["es_anonimo"] = df["cliente_id"].isna()
    logger.info("Ventas anónimas marcadas: %s", int(df["es_anonimo"].sum()))
    return df


def filter_invalid_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Filtra ventas con cantidad <= 0.

    Estas filas suelen ser errores de origen y no deben pasar a silver.
    """

    before = len(df)
    df = df[df["cantidad"] > 0].copy()
    removed = before - len(df)
    if removed:
        logger.info("Filas con cantidad <= 0 eliminadas: %s", removed)
    return df


def run_cleaning(df: pd.DataFrame, campaign: Campaign) -> pd.DataFrame:
    """Ejecuta la secuencia completa de limpieza.

    El orden importa: primero normalizamos el esquema y luego transformamos valores.
    """

    logger.info("Limpieza iniciada para %s (%s filas)", campaign.value, len(df))
    df = df.copy()
    df = apply_column_mapping(df, campaign)
    df = remove_duplicates(df)
    df = clean_dates(df, campaign)
    df = clean_prices(df, campaign)
    df = mark_anonymous(df, campaign)
    df = filter_invalid_rows(df)
    logger.info("Limpieza terminada para %s (%s filas)", campaign.value, len(df))
    return df
