"""Baja las dos capas de cada zona: la oficial (UAECD) y Overture, a datos/<zona>/.

    python -m auditoria.bajar            # todas las zonas (con caché: no repite lo que ya está)
    python -m auditoria.bajar torres     # una

Oficial: capas Construcción y Lote de la UAECD por su servicio ArcGIS (paginado de a 2.000). Overture: tema buildings del
release fijado en zonas.yaml, leído por DuckDB directo del bucket público, con la fuente de cada huella
(OpenStreetMap, Microsoft ML Buildings, Google Open Buildings, Esri Community Maps).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import duckdb
import geopandas as gpd
import requests
import yaml
from pyproj import Transformer
from shapely.geometry import box

RAIZ = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((Path(__file__).parent / "zonas.yaml").read_text(encoding="utf-8"))
CRS_M = 9377


def caja(zona: dict) -> tuple[tuple, tuple]:
    """(caja en EPSG:9377, caja en WGS84) de una zona."""
    a_m = Transformer.from_crs(4326, CRS_M, always_xy=True)
    x, y = a_m.transform(*zona["centro"])
    m = CONFIG["lado_m"] / 2
    w, s, e, n = x - m, y - m, x + m, y + m
    a_84 = Transformer.from_crs(CRS_M, 4326, always_xy=True)
    xs, ys = a_84.transform([w, e, w, e], [s, s, n, n])
    return (w, s, e, n), (min(xs), min(ys), max(xs), max(ys))


def oficial(bbox84) -> gpd.GeoDataFrame:
    return _arcgis(CONFIG["oficial"]["url"], "CONCODIGO,LOTECODIGO,CONNPISOS,CONMEJORA,CONALTURA", bbox84)


def lotes(bbox84) -> gpd.GeoDataFrame:
    return _arcgis(CONFIG["oficial"]["url_lotes"], "LOTCODIGO,MANZCODIGO", bbox84)


def _arcgis(capa: str, campos: str, bbox84) -> gpd.GeoDataFrame:
    url = capa + "/query"
    feats, offset = [], 0
    while True:
        p = {"where": "1=1", "geometry": ",".join(map(str, bbox84)), "geometryType": "esriGeometryEnvelope", "inSR": 4326,
             "spatialRel": "esriSpatialRelIntersects", "outFields": campos,
             "outSR": 4326, "resultOffset": offset, "resultRecordCount": 2000, "f": "geojson"}
        for intento in range(6):
            try:
                r = requests.get(url, params=p, timeout=(10, 120))
                r.raise_for_status()
                lote = r.json()["features"]
                break
            except Exception as e:  # el servicio a veces corta: reintenta con espera creciente
                print(f"  reintento {intento + 1}: {e}")
                time.sleep(3 * (intento + 1))
        else:
            raise RuntimeError("el servicio de la UAECD no respondió")
        feats += lote
        if len(lote) < 2000:
            break
        offset += 2000
    return gpd.GeoDataFrame.from_features(feats, crs=4326)


def overture(bbox84) -> gpd.GeoDataFrame:
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
    w, s, e, n = bbox84
    q = f"""SELECT id, sources[1].dataset AS fuente, height, num_floors, ST_AsWKB(geometry) AS g
            FROM read_parquet('s3://overturemaps-us-west-2/release/{CONFIG["overture"]}/theme=buildings/type=building/*', hive_partitioning=1)
            WHERE bbox.xmin < {e} AND bbox.xmax > {w} AND bbox.ymin < {n} AND bbox.ymax > {s}"""
    df = con.execute(q).fetch_df()
    geo = gpd.GeoSeries.from_wkb(df.pop("g").map(bytes), crs=4326)
    return gpd.GeoDataFrame(df, geometry=geo)


def recortar(gdf: gpd.GeoDataFrame, caja_m) -> gpd.GeoDataFrame:
    gdf = gdf.to_crs(CRS_M)
    gdf["geometry"] = gdf.geometry.make_valid().intersection(box(*caja_m))
    gdf = gdf[~gdf.geometry.is_empty & gdf.geometry.geom_type.isin(["Polygon", "MultiPolygon"])]
    return gdf[gdf.area > 1.0].reset_index(drop=True)


def main(nombres: list[str]):
    for nombre in nombres or CONFIG["zonas"]:
        zona = CONFIG["zonas"][nombre]
        d = RAIZ / "datos" / nombre
        d.mkdir(parents=True, exist_ok=True)
        caja_m, caja84 = caja(zona)
        for capa, fn in (("oficial", oficial), ("lotes", lotes), ("overture", overture)):
            f = d / f"{capa}.gpkg"
            if f.exists():
                continue
            print(f"{nombre}: {capa}…")
            recortar(fn(caja84), caja_m).to_file(f, driver="GPKG")
        (d / "zona.json").write_text(json.dumps({"caja_9377": caja_m, "caja_4326": caja84, **zona}, ensure_ascii=False), encoding="utf-8")
        print(nombre, {c: len(gpd.read_file(d / f"{c}.gpkg")) for c in ("oficial", "overture")})


if __name__ == "__main__":
    main(sys.argv[1:])
