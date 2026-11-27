"""Tests de integración ligeros para la capa gold.

Validan que los KPIs principales coincidan con el caso FreshMart.
"""

from __future__ import annotations

from pipelines.campaign_ingestion.gold import build_campaign_performance, build_customer_acquisition


def test_customer_acquisition_matches_case_numbers() -> None:
    acq = build_customer_acquisition()
    verano = acq.loc[acq["campana"] == "verano"].iloc[0]

    assert int(verano["clientes_receptores"]) == 14946
    assert int(verano["clientes_nuevos"]) == 4769


def test_campaign_performance_returns_two_campaigns() -> None:
    perf = build_campaign_performance()

    assert set(perf["campana"].unique()) == {"primavera_2024", "verano_2024"}
    assert not perf.empty
