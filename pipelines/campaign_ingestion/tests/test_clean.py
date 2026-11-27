"""Tests unitarios para la limpieza de datos.

Estos tests cubren las funciones puras más importantes del pipeline.
"""

from __future__ import annotations

import pandas as pd

from pipelines.campaign_ingestion.clean import (
    apply_column_mapping,
    clean_dates,
    clean_prices,
    filter_invalid_rows,
    mark_anonymous,
    remove_duplicates,
    run_cleaning,
)
from pipelines.campaign_ingestion.config import Campaign


def _sample_verano_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "venta_id": [1, 1, 2],
            "cliente_id": [100.0, 100.0, None],
            "producto_id": [2001, 2001, 2002],
            "fecha_compra": ["14/07/2024", "14/07/2024", "18/07/2024"],
            "cantidad": [1, 1, 0],
            "precio": ["9,89€", "9,89€", "0,8€"],
            "descuento_pct": [20.0, 20.0, 0.0],
            "tienda_id": [2, 2, 2],
            "campana": ["verano_2024", "verano_2024", "verano_2024"],
        }
    )


def test_apply_column_mapping_keeps_standard_schema_for_verano() -> None:
    df = _sample_verano_df()
    result = apply_column_mapping(df, Campaign.VERANO)
    assert set(result.columns) == {
        "venta_id",
        "cliente_id",
        "producto_id",
        "fecha_compra",
        "cantidad",
        "precio",
        "descuento_pct",
        "tienda_id",
        "campana",
    }


def test_remove_duplicates_drops_exact_repeated_rows() -> None:
    df = _sample_verano_df()
    result = remove_duplicates(df)
    assert len(result) == 2


def test_clean_dates_parses_mixed_dates() -> None:
    df = _sample_verano_df().drop(index=1).reset_index(drop=True)
    result = clean_dates(df, Campaign.VERANO)
    assert pd.api.types.is_datetime64_any_dtype(result["fecha_compra"])


def test_clean_prices_converts_currency_strings_to_float() -> None:
    df = _sample_verano_df().drop(index=1).reset_index(drop=True)
    result = clean_prices(df, Campaign.VERANO)
    assert result["precio"].tolist() == [9.89, 0.8]


def test_mark_anonymous_sets_boolean_flag() -> None:
    df = _sample_verano_df().iloc[[2]].reset_index(drop=True)
    result = mark_anonymous(df, Campaign.VERANO)
    assert bool(result.loc[0, "es_anonimo"]) is True


def test_filter_invalid_rows_removes_zero_quantity() -> None:
    df = _sample_verano_df()
    result = filter_invalid_rows(df)
    assert (result["cantidad"] > 0).all()


def test_run_cleaning_returns_clean_frame() -> None:
    df = _sample_verano_df().drop(index=1).reset_index(drop=True)
    result = run_cleaning(df, Campaign.VERANO)
    assert len(result) == 1
    assert bool(result.loc[0, "es_anonimo"]) is False
