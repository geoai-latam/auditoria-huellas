"""Lámina de revisión de una zona: imagen de fondo, construcción oficial y Overture por estado.

    python -m auditoria.lamina popular-consolidado [--recorte 150]

El fondo son teselas de World Imagery de Esri, solo para mirar: no entra en ninguna métrica.
"""
from __future__ import annotations

import io
import sys

import geopandas as gpd
import matplotlib
import requests
from PIL import Image
from shapely.geometry import box

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from auditoria.bajar import RAIZ  # noqa: E402

TESELAS = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile"


def fondo(caja, z=19):
    """Mosaico de teselas de World Imagery (el servicio no exporta) recortado a la caja en 3857."""
    import math
    w, s, e, n = caja
    R = 6378137.0
    lado = 2 * math.pi * R / 2 ** z
    x0, x1 = int((w + math.pi * R) // lado), int((e + math.pi * R) // lado)
    y0, y1 = int((math.pi * R - n) // lado), int((math.pi * R - s) // lado)
    mosaico = Image.new("RGB", ((x1 - x0 + 1) * 256, (y1 - y0 + 1) * 256))
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            r = requests.get(f"{TESELAS}/{z}/{y}/{x}", timeout=60)
            r.raise_for_status()
            mosaico.paste(Image.open(io.BytesIO(r.content)).convert("RGB"), ((x - x0) * 256, (y - y0) * 256))
    px = 256 / lado
    ox, oy = x0 * lado - math.pi * R, math.pi * R - y0 * lado
    return mosaico.crop((round((w - ox) * px), round((oy - n) * px), round((e - ox) * px), round((oy - s) * px)))


def main(zona: str, recorte: float | None = None, salida=None):
    import json
    meta = json.loads((RAIZ / "datos" / zona / "zona.json").read_text(encoding="utf-8"))
    w, s, e, n = meta["caja_9377"]
    if recorte:
        cx, cy = (w + e) / 2, (s + n) / 2
        w, s, e, n = cx - recorte, cy - recorte, cx + recorte, cy + recorte
    ofi = gpd.read_file(RAIZ / "resultados" / "capas" / f"{zona}_oficial.gpkg").cx[w:e, s:n].to_crs(3857)
    ove = gpd.read_file(RAIZ / "resultados" / "capas" / f"{zona}_overture.gpkg").cx[w:e, s:n].to_crs(3857)
    w, s, e, n = gpd.GeoSeries([box(w, s, e, n)], crs=9377).to_crs(3857).total_bounds
    fig, ax = plt.subplots(1, 2, figsize=(16, 8.4))
    img = fondo((w, s, e, n))
    for a, titulo in zip(ax, ("Construcción oficial (UAECD)", "Overture, por fuente")):
        a.imshow(img, extent=(w, e, s, n))
        a.set_xlim(w, e); a.set_ylim(s, n); a.set_axis_off(); a.set_title(titulo)
    ofi.plot(ax=ax[0], facecolor="none", edgecolor="#ffd400", linewidth=0.8)
    colores = {"Esri": "#ff7a00", "OpenStreetMap": "#00d0ff", "Google": "#ff2fd0", "Microsoft": "#7dff3a"}
    for f, sub in ove.groupby("fuente"):
        sub.plot(ax=ax[1], facecolor="none", edgecolor=colores.get(f, "white"), linewidth=0.8, label=f)
    ax[1].legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(salida or RAIZ / "resultados" / f"lamina_{zona}.png", dpi=90)


if __name__ == "__main__":
    rec = float(sys.argv[sys.argv.index("--recorte") + 1]) if "--recorte" in sys.argv else None
    main(sys.argv[1], rec)
