"""Muestra al azar de huellas de Overture sin respaldo oficial, para revisarlas a ojo sobre la imagen.

    python -m auditoria.muestra          # resultados/muestra/hoja_*.png + muestra.csv (sin la columna veredicto)

Cada recorte es de 40 m con la huella en magenta y la construcción oficial en amarillo. El veredicto (edificio real que
el catastro no tiene / no es un edificio / no se puede decir) se escribe a mano en resultados/revision_visual.csv.
Semilla fija: la muestra es la misma en cada corrida.
"""
from __future__ import annotations

import json

import geopandas as gpd
import matplotlib
import pandas as pd
from shapely.geometry import box

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from auditoria.bajar import CONFIG, RAIZ  # noqa: E402
from auditoria.lamina import fondo  # noqa: E402

POR_ZONA = 10
SEMILLA = 20261220
LADO = 20.0


def main():
    sal = RAIZ / "resultados" / "muestra"
    sal.mkdir(parents=True, exist_ok=True)
    filas = []
    for zona in CONFIG["zonas"]:
        ove = gpd.read_file(RAIZ / "resultados" / "capas" / f"{zona}_overture.gpkg")
        ofi = gpd.read_file(RAIZ / "datos" / zona / "oficial.gpkg").to_crs(9377)
        sin = ove[ove["estado"].str.startswith("sin")]
        if not len(sin):
            continue
        m = sin.sample(min(POR_ZONA, len(sin)), random_state=SEMILLA)
        for i, (_, f) in enumerate(m.iterrows()):
            filas.append({"clave": f"{zona}-{i:02d}", "zona": zona, "id": f["id"], "fuente": f["fuente"], "estado": f["estado"],
                          "area_m2": round(f.geometry.area, 1), "geom": f.geometry, "ofi": ofi})
    for h in range(0, len(filas), 20):
        lote = filas[h:h + 20]
        fig, axs = plt.subplots(4, 5, figsize=(15, 12.6))
        for a in axs.flat:
            a.set_axis_off()
        for a, f in zip(axs.flat, lote):
            c = f["geom"].centroid
            caja = box(c.x - LADO, c.y - LADO, c.x + LADO, c.y + LADO)
            g3857 = gpd.GeoSeries([caja, f["geom"]], crs=9377).to_crs(3857)
            W, S, E, N = g3857.iloc[0].bounds
            a.imshow(fondo((W, S, E, N)), extent=(W, E, S, N))
            o = f["ofi"][f["ofi"].intersects(caja)].to_crs(3857)
            if len(o):
                o.plot(ax=a, facecolor="none", edgecolor="#ffd400", linewidth=1)
            gpd.GeoSeries([g3857.iloc[1]]).plot(ax=a, facecolor="none", edgecolor="#ff2fd0", linewidth=1.6)
            a.set_xlim(W, E); a.set_ylim(S, N)
            a.set_title(f"{f['clave']} · {f['fuente']}", fontsize=9)
        fig.tight_layout()
        fig.savefig(sal / f"hoja_{h // 20 + 1}.png", dpi=72)
        plt.close(fig)
    pd.DataFrame([{k: v for k, v in f.items() if k not in ("geom", "ofi")} for f in filas]).to_csv(sal / "muestra.csv", index=False)
    print(len(filas), "huellas en", (len(filas) + 19) // 20, "hojas")


if __name__ == "__main__":
    main()
