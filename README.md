# FreshMart Project

Proyecto didáctico de data engineering basado en el caso FreshMart.

## Qué resuelve

- Lee los CSVs crudos de `data/raw/` sin tocarlos.
- Normaliza y limpia las campañas de verano y primavera.
- Valida la calidad antes de escribir resultados.
- Construye tablas gold para negocio.
- Expone una demo visual simple para la presentación.

## Estructura

```text
data/raw/                # inputs originales, no se modifican
data/silver/             # salida limpia por campaña
data/gold/               # agregados de negocio
pipelines/campaign_ingestion/
dashboard/app.py
```

## Flujo

1. Ingesta del CSV crudo.
2. Mapping de columnas al esquema estándar.
3. Limpieza de fechas, precios, duplicados y anónimos.
4. Validaciones de calidad.
5. Escritura en silver como Parquet.
6. Construcción de gold con métricas de negocio.

## Ejecución

### 1. Limpiar una campaña

```bash
python -m pipelines.campaign_ingestion.run --campaign verano
python -m pipelines.campaign_ingestion.run --campaign primavera
```

### 2. Construir gold

```bash
python -m pipelines.campaign_ingestion.gold
```

### 3. Ejecutar tests

```bash
pytest -q
```

### 4. Abrir el dashboard

```bash
streamlit run dashboard/app.py --server.enableCORS false --server.enableXsrfProtection false
```

## Decisiones de diseño

- `raw` es inmutable para conservar la trazabilidad.
- `silver` usa Parquet para mantener tipos y acelerar lecturas.
- El mapping de columnas vive en `config.py` para absorber cambios de formato.
- Las validaciones fallan antes de escribir si hay errores críticos.
- La tabla gold se construye a partir de datos ya limpios.

## Salidas esperadas

- `data/silver/ventas_verano.parquet`
- `data/silver/ventas_primavera.parquet`
- `data/gold/campaign_performance.parquet`
- `data/gold/campaign_top_products.parquet`
