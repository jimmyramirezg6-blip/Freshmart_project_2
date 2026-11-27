"""Orquestación del pipeline raw -> silver.

Este archivo solo coordina pasos: cargar, limpiar, validar y escribir.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import pandas as pd

if __package__ is None or __package__ == "":
    # Permite ejecutar el archivo directamente sin romper imports relativos.
    sys.path.append(str(Path(__file__).resolve().parents[2]))

from pipelines.campaign_ingestion.clean import run_cleaning
from pipelines.campaign_ingestion.config import Campaign, RAW_DIR, SILVER_DIR
from pipelines.campaign_ingestion.validate import run_validations

logger = logging.getLogger(__name__)


def run_pipeline(campaign: Campaign, raw_dir: Path = RAW_DIR, silver_dir: Path = SILVER_DIR) -> pd.DataFrame:
    """Procesa una campaña de principio a fin."""

    input_path = raw_dir / f"campana_{campaign.value}_ventas.csv"
    logger.info("Leyendo %s", input_path)
    df = pd.read_csv(input_path)

    # La limpieza no debe depender de detalles del origen, solo del esquema ya normalizado.
    df = run_cleaning(df, campaign)
    results = run_validations(df, campaign)

    failed = [result for result in results if not result.passed]
    if failed:
        # Si las validaciones fallan, preferimos no escribir nada en silver.
        raise SystemExit(f"Validaciones fallidas: {[result.name for result in failed]}")

    silver_dir.mkdir(parents=True, exist_ok=True)
    output_path = silver_dir / f"ventas_{campaign.value}.parquet"
    df.to_parquet(output_path, index=False)
    logger.info("Silver escrito en %s (%s filas)", output_path, len(df))
    return df


def main() -> None:
    """CLI de ejecución para el pipeline."""

    parser = argparse.ArgumentParser(description="Pipeline FreshMart raw -> silver")
    parser.add_argument("--campaign", required=True, choices=[campaign.value for campaign in Campaign])
    parser.add_argument("--raw-dir", default=str(RAW_DIR), help="Directorio raw")
    parser.add_argument("--silver-dir", default=str(SILVER_DIR), help="Directorio silver")
    args = parser.parse_args()

    run_pipeline(Campaign(args.campaign), Path(args.raw_dir), Path(args.silver_dir))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    main()
