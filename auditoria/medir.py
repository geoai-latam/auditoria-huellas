"""Mide Overture contra la capa oficial en cada zona y escribe resultados/metricas.json.

    python -m auditoria.medir

Tres lecturas, de la más gruesa a la más fina:

1. Área: qué parte del área construida oficial cubre Overture (exhaustividad) y qué parte del área de Overture cae
   sobre construcción oficial (exactitud), con su IoU.
2. Objetos: la UAECD parte un edificio en unidades de construcción por lote; Overture suele dibujar el bloque. Por eso
   se compara contra la construcción oficial disuelta por lote: una construcción se da por **encontrada** si Overture
   cubre al menos la mitad de su área, y una huella de Overture **sin respaldo** si menos de la mitad cae sobre
   construcción oficial.
3. Desplazamiento: el corrimiento (dx, dy) que maximiza la coincidencia de las dos capas rasterizadas a 0,25 m, en una
   ventana de ±5 m. Es el error de posición sistemático de las huellas de cada fuente.

Todo en EPSG:9377 (metros). Las cifras por fuente de Overture usan el primer dataset de `sources`.
"""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely import union_all

from auditoria.bajar import CONFIG, RAIZ

RES = 0.25
VENTANA_M = 5.0
UMBRAL = 0.5
FUENTES = {"OpenStreetMap": "OpenStreetMap", "Microsoft ML Buildings": "Microsoft", "Google Open Buildings": "Google",
           "Esri Community Maps": "Esri"}


def _fuente(d: str | None) -> str:
    return FUENTES.get(d or "", d or "sin fuente")


def mascara(geoms, caja) -> np.ndarray:
    w, s, e, n = caja
    forma = (int(round((n - s) / RES)), int(round((e - w) / RES)))
    geoms = [g for g in geoms if g is not None and not g.is_empty]
    if not geoms:
        return np.zeros(forma, bool)
    return rasterize([(g, 1) for g in geoms], out_shape=forma, transform=from_origin(w, n, RES, RES), dtype="uint8").astype(bool)


def desplazamiento(oficial: np.ndarray, otra: np.ndarray) -> dict:
    """Corrimiento (en metros, este y norte) que hay que aplicarle a `otra` para que coincida mejor con la oficial."""
    k = int(VENTANA_M / RES)
    o = oficial[k:-k, k:-k]
    mejor = (-1.0, 0, 0)
    base = None
    for dy in range(-k, k + 1, 2):  # paso de 0,5 m y luego afina
        for dx in range(-k, k + 1, 2):
            v = otra[k - dy:otra.shape[0] - k - dy, k + dx:otra.shape[1] - k + dx]
            iou = (o & v).sum() / max((o | v).sum(), 1)
            if dx == 0 and dy == 0:
                base = iou
            if iou > mejor[0]:
                mejor = (iou, dx, dy)
    _, bx, by = mejor
    for dy in range(by - 1, by + 2):
        for dx in range(bx - 1, bx + 2):
            if abs(dx) > k or abs(dy) > k:
                continue
            v = otra[k - dy:otra.shape[0] - k - dy, k + dx:otra.shape[1] - k + dx]
            iou = (o & v).sum() / max((o | v).sum(), 1)
            if iou > mejor[0]:
                mejor = (iou, dx, dy)
    iou, dx, dy = mejor
    # devuelve cuánto hay que mover la capa para que encaje: este_m > 0, hacia el oriente; norte_m > 0, hacia el norte
    # (lo comprueba tests/test_medir.py con un corrimiento conocido)
    return {"este_m": round(-dx * RES, 2), "norte_m": round(-dy * RES, 2), "metros": round(float(np.hypot(dx, dy) * RES), 2),
            "iou_sin_mover": round(float(base), 3), "iou_movida": round(float(iou), 3)}


def leer(zona: str):
    d = RAIZ / "datos" / zona
    ofi = gpd.read_file(d / "oficial.gpkg").to_crs(9377)
    lot = gpd.read_file(d / "lotes.gpkg").to_crs(9377)
    ove = gpd.read_file(d / "overture.gpkg").to_crs(9377)
    ove["fuente"] = ove["fuente"].map(_fuente)
    meta = json.loads((d / "zona.json").read_text(encoding="utf-8"))
    return ofi, lot, ove, meta


def por_lote(ofi: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    g = ofi.dissolve(by="LOTECODIGO", aggfunc={"CONNPISOS": "max", "CONMEJORA": "max"}).reset_index()
    return g[g.area > 4.0].reset_index(drop=True)


def medir_zona(zona: str) -> tuple[dict, gpd.GeoDataFrame, gpd.GeoDataFrame]:
    ofi, lot, ove, meta = leer(zona)
    U_l = union_all(lot.geometry.values)
    caja = tuple(meta["caja_9377"])
    U_o, U_v = union_all(ofi.geometry.values), union_all(ove.geometry.values)
    inter = U_o.intersection(U_v).area
    area = {"oficial_m2": round(U_o.area), "overture_m2": round(U_v.area),
            "exhaustividad": round(inter / U_o.area, 3), "exactitud": round(inter / U_v.area, 3),
            "iou": round(inter / U_o.union(U_v).area, 3)}

    lotes = por_lote(ofi)
    lotes["cubierto"] = [g.intersection(U_v).area / g.area for g in lotes.geometry]
    lotes["estado"] = np.where(lotes["cubierto"] >= UMBRAL, "encontrada", "faltante")
    ove["sobre_oficial"] = [g.intersection(U_o).area / g.area for g in ove.geometry]
    ove["estado"] = np.where(ove["sobre_oficial"] >= UMBRAL, "con respaldo", "sin respaldo")
    # sin respaldo no es lo mismo que error: si la huella cae en un lote catastral, el catastro tiene el predio pero
    # no esa construcción (o la tiene de otro tamaño); si cae fuera de todo lote, es zona que el catastro no cubre
    # (un asentamiento sin legalizar, un predio sin incorporar) o un falso positivo en la calle
    en_lote = np.array([g.intersection(U_l).area / g.area >= UMBRAL for g in ove.geometry])
    ove.loc[(ove["estado"] == "sin respaldo") & en_lote, "estado"] = "sin respaldo, en lote"
    ove.loc[ove["estado"] == "sin respaldo", "estado"] = "sin respaldo, fuera de lote"

    def tasas(sub_lotes, nombre=None):
        return {"construcciones": int(len(sub_lotes)), "encontradas": round(float((sub_lotes["estado"] == "encontrada").mean()), 3)}

    # exhaustividad por tamaño: lo pequeño es lo que más se pierde
    tamanos = {}
    for et, (a, b) in {"menos de 50 m²": (0, 50), "50 a 200 m²": (50, 200), "más de 200 m²": (200, 1e12)}.items():
        sub = lotes[(lotes.area >= a) & (lotes.area < b)]
        if len(sub):
            tamanos[et] = tasas(sub)

    m_o = mascara(ofi.geometry, caja)
    fuentes = {}
    for f, sub in ove.groupby("fuente"):
        U_f = union_all(sub.geometry.values)
        fuentes[f] = {"huellas": int(len(sub)), "area_m2": round(U_f.area),
                      "exactitud": round(U_f.intersection(U_o).area / U_f.area, 3),
                      "sin_respaldo": round(float(sub["estado"].str.startswith("sin").mean()), 3),
                      "fuera_de_lote": round(float((sub["estado"] == "sin respaldo, fuera de lote").mean()), 3)}
        if U_f.area > 0.25 * U_o.area:  # el corrimiento solo se lee con una fuente que cubra buena parte de la zona
            fuentes[f]["desplazamiento"] = desplazamiento(m_o, mascara(sub.geometry, caja))

    # pisos: Overture contra la UAECD donde Overture trae el dato
    pisos = None
    con = ove[ove["num_floors"].notna() & (ove["estado"] == "con respaldo")]
    if len(con) >= 10:
        j = gpd.sjoin(con[["num_floors", "geometry"]], ofi[["CONNPISOS", "geometry"]], predicate="intersects")
        j = j.groupby(level=0).agg({"num_floors": "first", "CONNPISOS": "max"})
        dif = (j["num_floors"] - j["CONNPISOS"]).abs()
        pisos = {"huellas_con_pisos": int(len(con)), "iguales": round(float((dif == 0).mean()), 3),
                 "a_un_piso": round(float((dif <= 1).mean()), 3)}

    res = {"zona": zona, "nombre": meta["nombre"], "tejido": meta["tejido"], "area": area,
           "objetos": {"oficiales_por_lote": int(len(lotes)), "encontradas": round(float((lotes["estado"] == "encontrada").mean()), 3),
                       "overture": int(len(ove)), "sin_respaldo": round(float(ove["estado"].str.startswith("sin").mean()), 3),
                       "sin_respaldo_en_lote": round(float((ove["estado"] == "sin respaldo, en lote").mean()), 3),
                       "sin_respaldo_fuera_de_lote": round(float((ove["estado"] == "sin respaldo, fuera de lote").mean()), 3),
                       "por_tamano": tamanos},
           "fuentes": fuentes, "desplazamiento": desplazamiento(m_o, mascara(ove.geometry, caja)), "pisos": pisos,
           "oficial_con_mejora": round(float((ofi["CONMEJORA"] == 1).mean()), 3)}
    return res, lotes, ove


def main():
    salida = RAIZ / "resultados"
    (salida / "capas").mkdir(parents=True, exist_ok=True)
    todas = []
    for zona in CONFIG["zonas"]:
        if not (RAIZ / "datos" / zona / "overture.gpkg").exists():
            print("falta", zona, "(corre primero python -m auditoria.bajar)")
            continue
        r, lotes, ove = medir_zona(zona)
        todas.append(r)
        lotes[["LOTECODIGO", "CONNPISOS", "cubierto", "estado", "geometry"]].to_file(salida / "capas" / f"{zona}_oficial.gpkg", driver="GPKG")
        ove[["id", "fuente", "num_floors", "sobre_oficial", "estado", "geometry"]].to_file(salida / "capas" / f"{zona}_overture.gpkg", driver="GPKG")
        a, o = r["area"], r["objetos"]
        print(f"{zona:22s} área: exh {a['exhaustividad']:.2f} exa {a['exactitud']:.2f} | encontradas {o['encontradas']:.2f}"
              f" sin respaldo {o['sin_respaldo']:.2f} | corrimiento {r['desplazamiento']['metros']} m")
    (salida / "metricas.json").write_text(json.dumps({"release_overture": CONFIG["overture"], "oficial": CONFIG["oficial"],
                                                     "umbral": UMBRAL, "zonas": todas}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
