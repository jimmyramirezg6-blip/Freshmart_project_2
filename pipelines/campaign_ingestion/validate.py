"""Validaciones de calidad para FreshMart.

Las validaciones se ejecutan antes de escribir silver para detectar fallos temprano.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import pandas as pd

from .config import Campaign, DATE_RANGES

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class ValidationResult:
    """Resultado estructurado de una validación."""

    name: str
    passed: bool
    details: str


def validate_not_empty(df: pd.DataFrame) -> ValidationResult:
    """Evita escribir tablas vacías por un fallo silencioso en el origen."""

    passed = len(df) > 0
    return ValidationResult("no_vacio", passed, f"{len(df)} filas" if passed else "DataFrame vacío")


def validate_no_null_required_fields(df: pd.DataFrame) -> ValidationResult:
    """Comprueba que los campos críticos no se hayan perdido en la limpieza."""

    required = ["venta_id", "producto_id", "fecha_compra", "precio", "cantidad"]
    nulls = {col: int(df[col].isna().sum()) for col in required}
    problems = {col: count for col, count in nulls.items() if count > 0}
    passed = len(problems) == 0
    return ValidationResult(
        "campos_obligatorios_no_nulos",
        passed,
        "OK" if passed else f"NULLs: {problems}",
    )


def validate_positive_prices(df: pd.DataFrame) -> ValidationResult:
    """Comprueba que no existan precios cero o negativos."""

    invalid = int((df["precio"] <= 0).sum())
    passed = invalid == 0
    return ValidationResult("precios_positivos", passed, "OK" if passed else f"{invalid} precios <= 0")


def validate_dates_in_range(df: pd.DataFrame, campaign: Campaign) -> ValidationResult:
    """Valida que la campaña solo contenga fechas de su ventana real."""

    date_min, date_max = DATE_RANGES[campaign]
    lower = pd.Timestamp(date_min)
    upper = pd.Timestamp(date_max)
    out_of_range = int(((df["fecha_compra"] < lower) | (df["fecha_compra"] > upper)).sum())
    passed = out_of_range == 0
    return ValidationResult(
        "fechas_en_rango",
        passed,
        "OK" if passed else f"{out_of_range} fuera de [{date_min}, {date_max}]",
    )


def validate_no_duplicates(df: pd.DataFrame) -> ValidationResult:
    """Comprueba que la limpieza haya eliminado filas duplicadas exactas."""

    duplicates = int(df.duplicated().sum())
    passed = duplicates == 0
    return ValidationResult("sin_duplicados", passed, "OK" if passed else f"{duplicates} filas duplicadas")


def run_validations(df: pd.DataFrame, campaign: Campaign) -> list[ValidationResult]:
    """Ejecuta todas las validaciones y deja trazabilidad por log.

    Si algo falla, el caller decide si escribe o no en silver.
    """

    results = [
        validate_not_empty(df),
        validate_no_null_required_fields(df),
        validate_positive_prices(df),
        validate_dates_in_range(df, campaign),
        validate_no_duplicates(df),
    ]

    passed = sum(1 for result in results if result.passed)
    logger.info("Validaciones pasadas: %s/%s", passed, len(results))
    for result in results:
        icon = "OK" if result.passed else "FAIL"
        logger.info("%s %s: %s", icon, result.name, result.details)
    return results
