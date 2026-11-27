"""Construcción de tablas gold para FreshMart.

La idea es transformar silver en métricas listas para negocio y dashboard.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd

from .config import GOLD_DIR, RAW_DIR, SILVER_DIR

logger = logging.getLogger(__name__)


def _parse_mixed_dates(series: pd.Series) -> pd.Series:
    """Parsea fechas mezcladas en varios formatos sin perder registros.

    El caso FreshMart mezcla `dd/mm/yyyy`, `yyyy-mm-dd` y textos tipo `Jun 30, 2024`.
    Separarlas por patrón evita que pandas aplique una inferencia única y coerce demasiados valores.
    """

    values = series.astype("string")
    parsed = pd.Series(index=series.index, dtype="datetime64[us]")
    slash_mask = values.str.contains("/", na=False)
    iso_mask = values.str.match(r"^\d{4}-\d{2}-\d{2}", na=False)
    human_mask = ~(slash_mask | iso_mask)

    parsed.loc[slash_mask] = pd.to_datetime(values.loc[slash_mask], dayfirst=True, errors="coerce")
    parsed.loc[iso_mask] = pd.to_datetime(values.loc[iso_mask], errors="coerce")
    parsed.loc[human_mask] = pd.to_datetime(values.loc[human_mask], errors="coerce")
    return parsed


def _load_sales_silver(silver_dir: Path) -> pd.DataFrame:
    """Carga todas las campañas limpias desde silver.

    El patrón por archivo permite escalar sin tocar la lógica de agregación.
    """

    files = sorted(silver_dir.glob("ventas_*.parquet"))
    if not files:
        raise FileNotFoundError(f"No hay archivos silver en {silver_dir}")

    frames = [pd.read_parquet(file) for file in files]
    return pd.concat(frames, ignore_index=True)


def build_campaign_performance(
    silver_dir: Path = SILVER_DIR,
    output_path: Path | None = None,
) -> pd.DataFrame:
    """Construye la tabla gold diaria por campaña.

    Cada fila representa una campaña en un día concreto, que es la granularidad
    adecuada para analizar evolución y comparar campañas.
    """

    df = _load_sales_silver(silver_dir).copy()
    df["fecha"] = pd.to_datetime(df["fecha_compra"]).dt.date
    df["revenue_bruto"] = df["precio"] * df["cantidad"]
    df["revenue_neto"] = df["revenue_bruto"] * (1 - df["descuento_pct"].fillna(0) / 100.0)

    gold = (
        df.groupby(["campana", "fecha"], as_index=False)
        .agg(
            revenue_bruto=("revenue_bruto", "sum"),
            revenue_neto=("revenue_neto", "sum"),
            num_transacciones=("venta_id", "count"),
            unidades_vendidas=("cantidad", "sum"),
            clientes_unicos=("cliente_id", "nunique"),
            ventas_anonimas=("es_anonimo", "sum"),
            productos_distintos=("producto_id", "nunique"),
            descuento_medio_pct=("descuento_pct", "mean"),
        )
        .sort_values(["campana", "fecha"])
        .reset_index(drop=True)
    )

    # El ticket medio se calcula después de agrupar para mantener una definición clara.
    gold["ticket_medio"] = gold["revenue_neto"] / gold["num_transacciones"]
    gold["revenue_neto_acumulado"] = gold.groupby("campana")["revenue_neto"].cumsum()
    gold["transacciones_acumuladas"] = gold.groupby("campana")["num_transacciones"].cumsum()

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        gold.to_parquet(output_path, index=False)
        logger.info("Gold guardado en %s", output_path)

    return gold


def build_top_products(
    silver_dir: Path = SILVER_DIR,
    raw_dir: Path = RAW_DIR,
    top_n: int = 50,
    output_path: Path | None = None,
) -> pd.DataFrame:
    """Construye el ranking de productos por campaña.

    Se enriquece con el catálogo para que negocio vea nombres y categorías legibles.
    """

    ventas = _load_sales_silver(silver_dir).copy()
    productos = pd.read_csv(raw_dir / "productos.csv")
    categorias = pd.read_csv(raw_dir / "categorias.csv")

    ventas["revenue_bruto"] = ventas["precio"] * ventas["cantidad"]
    ventas["revenue_neto"] = ventas["revenue_bruto"] * (1 - ventas["descuento_pct"].fillna(0) / 100.0)

    stats = (
        ventas.groupby(["campana", "producto_id"], as_index=False)
        .agg(
            revenue_bruto=("revenue_bruto", "sum"),
            revenue_neto=("revenue_neto", "sum"),
            unidades_vendidas=("cantidad", "sum"),
            compradores_unicos=("cliente_id", "nunique"),
            num_transacciones=("venta_id", "count"),
        )
        .merge(productos[["producto_id", "nombre", "marca", "categoria_id"]], on="producto_id", how="left")
        .merge(categorias[["categoria_id", "nombre"]], on="categoria_id", how="left", suffixes=("", "_categoria"))
    )

    stats = stats.rename(columns={"nombre": "producto_nombre", "nombre_categoria": "categoria_nombre"})
    stats["ranking"] = stats.groupby("campana")["revenue_bruto"].rank(ascending=False, method="first").astype(int)
    stats = stats[stats["ranking"] <= top_n].sort_values(["campana", "ranking"]).reset_index(drop=True)

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        stats.to_parquet(output_path, index=False)
        logger.info("Top products guardado en %s", output_path)

    return stats


def build_customer_acquisition(raw_dir: Path = RAW_DIR, output_path: Path | None = None) -> pd.DataFrame:
    """Calcula los clientes que hicieron su primera compra dentro de cada campaña.

    Esta métrica se usa en la demo ejecutiva para responder a la pregunta de negocio
    sobre adquisición real, no solo sobre apertura del email.
    """

    pedidos = pd.read_csv(raw_dir / "pedidos.csv")
    # Forzamos datetime con un parser explícito porque pandas 3 puede dejar la columna como string Arrow.
    pedidos["fecha_pedido"] = _parse_mixed_dates(pedidos["fecha_pedido"])
    results = []

    campaign_windows = [
        ("verano", pd.Timestamp("2024-06-15"), pd.Timestamp("2024-09-15")),
        ("primavera", pd.Timestamp("2024-03-01"), pd.Timestamp("2024-05-31")),
    ]

    customer_first_purchase = (
        pedidos.dropna(subset=["cliente_id"])
        .groupby("cliente_id", as_index=False)["fecha_pedido"]
        .min()
        .rename(columns={"fecha_pedido": "fecha_primera_compra"})
    )

    verano_audience = pd.read_csv(raw_dir / "campana_verano_clientes.csv")
    verano_audience_ids = verano_audience["cliente_id"].drop_duplicates()
    verano_first_purchase = customer_first_purchase[customer_first_purchase["cliente_id"].isin(verano_audience_ids)]
    verano_new = verano_first_purchase[
        (verano_first_purchase["fecha_primera_compra"] >= campaign_windows[0][1])
        & (verano_first_purchase["fecha_primera_compra"] <= campaign_windows[0][2])
    ]
    results.append(
        {
            "campana": "verano",
            "clientes_receptores": int(len(verano_audience_ids)),
            "clientes_nuevos": int(len(verano_new)),
            "tasa_conversion": float(len(verano_new) / len(verano_audience_ids)),
        }
    )

    _, start, end = campaign_windows[1]
    primavera_new = customer_first_purchase[
        (customer_first_purchase["fecha_primera_compra"] >= start)
        & (customer_first_purchase["fecha_primera_compra"] <= end)
    ]
    results.append(
        {
            "campana": "primavera",
            "clientes_receptores": pd.NA,
            "clientes_nuevos": int(len(primavera_new)),
            "tasa_conversion": pd.NA,
        }
    )

    summary = pd.DataFrame(results)

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        summary.to_parquet(output_path, index=False)
        logger.info("Acquisition summary guardado en %s", output_path)

    return summary


def build_gold_outputs(
    silver_dir: Path = SILVER_DIR,
    gold_dir: Path = GOLD_DIR,
    raw_dir: Path = RAW_DIR,
) -> dict[str, pd.DataFrame]:
    """Construye todas las salidas gold del caso."""

    gold_dir.mkdir(parents=True, exist_ok=True)
    outputs = {
        "campaign_performance": build_campaign_performance(
            silver_dir=silver_dir, output_path=gold_dir / "campaign_performance.parquet"
        ),
        "campaign_top_products": build_top_products(
            silver_dir=silver_dir,
            raw_dir=raw_dir,
            output_path=gold_dir / "campaign_top_products.parquet",
        ),
        "customer_acquisition": build_customer_acquisition(
            raw_dir=raw_dir, output_path=gold_dir / "customer_acquisition.parquet"
        ),
    }
    return outputs


def main() -> None:
    """CLI mínimo para regenerar gold desde los datos limpios."""

    parser = argparse.ArgumentParser(description="Construir tablas gold de FreshMart")
    parser.add_argument("--silver-dir", default=str(SILVER_DIR), help="Directorio silver")
    parser.add_argument("--gold-dir", default=str(GOLD_DIR), help="Directorio gold")
    parser.add_argument("--raw-dir", default=str(RAW_DIR), help="Directorio raw")
    args = parser.parse_args()

    build_gold_outputs(Path(args.silver_dir), Path(args.gold_dir), Path(args.raw_dir))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    main()
