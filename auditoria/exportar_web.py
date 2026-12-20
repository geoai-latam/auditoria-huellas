"""Exporta lo que pinta el visor a web/datos/: capas por zona en WGS84 y meta.json con las cifras.

    python -m auditoria.exportar_web
"""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict

import geopandas as gpd

from auditoria.bajar import CONFIG, RAIZ

SAL = RAIZ / "web" / "datos"


def revision() -> dict:
    """Resumen de la revisión a ojo: veredictos por zona y por fuente."""
    muestra = {r["clave"]: r for r in csv.DictReader(open(RAIZ / "resultados" / "muestra" / "muestra.csv", encoding="utf-8"))}
    filas = [r for r in csv.DictReader(l for l in open(RAIZ / "resultados" / "revision_visual.csv", encoding="utf-8") if not l.startswith("#"))]
    por_fuente, por_zona = defaultdict(Counter), defaultdict(Counter)
    for r in filas:
        m = muestra[r["clave"]]
        por_fuente[m["fuente"]][r["veredicto"]] += 1
        por_zona[m["zona"]][r["veredicto"]] += 1
    return {"total": dict(Counter(r["veredicto"] for r in filas)), "n": len(filas),
            "por_fuente": {k: dict(v) for k, v in por_fuente.items()}, "por_zona": {k: dict(v) for k, v in por_zona.items()}}


def main():
    SAL.mkdir(parents=True, exist_ok=True)
    met = json.loads((RAIZ / "resultados" / "metricas.json").read_text(encoding="utf-8"))
    for z in met["zonas"]:
        nombre = z["zona"]
        meta = json.loads((RAIZ / "datos" / nombre / "zona.json").read_text(encoding="utf-8"))
        z["caja_4326"] = [round(v, 6) for v in meta["caja_4326"]]
        z["centro"] = meta["centro"]
        for capa, campos in (("oficial", ["CONNPISOS", "estado"]), ("overture", ["fuente", "num_floors", "estado"])):
            g = gpd.read_file(RAIZ / "resultados" / "capas" / f"{nombre}_{capa}.gpkg")[campos + ["geometry"]]
            g["geometry"] = g.geometry.simplify(0.15)
            g = g.to_crs(4326)
            (SAL / f"{nombre}_{capa}.geojson").write_text(g.to_json(drop_id=True, to_wgs84=False), encoding="utf-8")
    met["revision"] = revision()
    (SAL / "meta.json").write_text(json.dumps(met, ensure_ascii=False), encoding="utf-8")
    print("listo:", sorted(p.name for p in SAL.iterdir()))


if __name__ == "__main__":
    main()
