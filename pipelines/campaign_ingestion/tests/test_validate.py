"""Tests unitarios para las validaciones.

Los tests protegen la lógica de calidad para que no se rompa con cambios futuros.
"""

from __future__ import annotations

import pandas as pd

from pipelines.campaign_ingestion.config import Campaign
from pipelines.campaign_ingestion.validate import (
    validate_dates_in_range,
    validate_no_duplicates,
    validate_no_null_required_fields,
    validate_not_empty,
    validate_positive_prices,
)


def _valid_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "venta_id": [1, 2, 3],
            "cliente_id": [100, None, 200],
            "producto_id": [2001, 2002, 2003],
            "fecha_compra": pd.to_datetime(["2024-07-01", "2024-07-15", "2024-08-01"]),
            "cantidad": [1, 2, 3],
            "precio": [2.45, 8.99, 1.2],
            "descuento_pct": [0.0, 10.0, 5.0],
            "tienda_id": [1, 2, 1],
            "campana": ["verano", "verano", "verano"],
            "es_anonimo": [False, True, False],
        }
    )


def test_validate_not_empty_passes_with_data() -> None:
    assert validate_not_empty(_valid_df()).passed


def test_validate_not_empty_fails_with_empty_dataframe() -> None:
    empty = pd.DataFrame(columns=["venta_id"])
    assert not validate_not_empty(empty).passed


def test_validate_no_null_required_fields_passes_on_valid_data() -> None:
    assert validate_no_null_required_fields(_valid_df()).passed


def test_validate_positive_prices_detects_invalid_values() -> None:
    df = _valid_df()
    df.loc[0, "precio"] = -1
    assert not validate_positive_prices(df).passed


def test_validate_dates_in_range_passes_for_verano_window() -> None:
    assert validate_dates_in_range(_valid_df(), Campaign.VERANO).passed


def test_validate_no_duplicates_fails_for_duplicate_rows() -> None:
    df = pd.concat([_valid_df(), _valid_df().iloc[[0]]], ignore_index=True)
    assert not validate_no_duplicates(df).passed
