const ESTADO = { "con respaldo": ["#3fd0e0", "Sobre construcción oficial"], "sin respaldo, en lote": ["#ff9a2e", "Sin respaldo, dentro de un lote"], "sin respaldo, fuera de lote": ["#ff4fd8", "Sin respaldo, fuera de todo lote"] };
const FUENTE = { Esri: "#ff9a2e", OpenStreetMap: "#3fd0e0", Google: "#ff4fd8", Microsoft: "#8dff4a" };
const fmt = (x, d = 2) => x == null ? "—" : x.toLocaleString("es-CO", { minimumFractionDigits: d, maximumFractionDigits: d });
const pct = (x) => x == null ? "—" : Math.round(x * 100) + " %";
const num = (x) => x.toLocaleString("es-CO");
let META, actual, modo = "estado";

const mapa = new maplibregl.Map({
  container: "mapa",
  style: { version: 8, sources: { esri: { type: "raster", tileSize: 256, maxzoom: 19,
    tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"],
    attribution: "Esri, Maxar, Earthstar Geographics" } },
    layers: [{ id: "esri", type: "raster", source: "esri", paint: { "raster-saturation": -0.5, "raster-opacity": 0.75 } }] },
  center: [-74.1, 4.65], zoom: 15, attributionControl: { compact: true },
});
mapa.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");

function color() {
  if (modo === "fuente") return ["match", ["get", "fuente"], ...Object.entries(FUENTE).flat(), "#ffffff"];
  return ["match", ["get", "estado"], ...Object.entries(ESTADO).flatMap(([k, v]) => [k, v[0]]), "#ffffff"];
}

function cifras() {
  const Z = META.zonas, R = META.revision;
  const exh = Z.map((z) => z.area.exhaustividad);
  const encontradas = Z.reduce((a, z) => a + z.objetos.encontradas * z.objetos.oficiales_por_lote, 0) / Z.reduce((a, z) => a + z.objetos.oficiales_por_lote, 0);
  const g = R.por_fuente.Google || {};
  const items = [
    [pct(encontradas), "de las construcciones oficiales, disueltas por lote, tienen huella en Overture (" + pct(Math.min(...exh)) + " a " + pct(Math.max(...exh)) + " del área, según la zona)"],
    [R.total.real + " <small>/ " + R.n + "</small>", "huellas sin respaldo oficial, revisadas a ojo, que son edificios reales que la capa oficial no tiene"],
    [R.total.astilla + " <small>/ " + R.n + "</small>", "son pedazos de un edificio que el catastro sí tiene, partido de otra manera: no faltan ni sobran"],
    [(g.no || 0) + " <small>/ " + ((g.no || 0) + (g.real || 0) + (g.dudoso || 0)) + "</small>", "de las de Google revisadas no eran edificios: árboles, pasto y parqueaderos, sobre todo en " + '<span class="geo">El Chicó</span>'],
  ];
  document.getElementById("cifras").innerHTML = items.map(([n, p]) => '<div class="cifra"><div class="n">' + n + "</div><p>" + p + "</p></div>").join("");
  document.getElementById("kicker").textContent = Z.length + " zonas · 600 × 600 m · " + num(Z.reduce((a, z) => a + z.objetos.overture, 0)) + " huellas de Overture contra " + num(Z.reduce((a, z) => a + z.objetos.oficiales_por_lote, 0)) + " construcciones oficiales";
  document.getElementById("release").textContent = META.release_overture;
}

function hallazgos() {
  const Z = Object.fromEntries(META.zonas.map((z) => [z.zona, z]));
  const R = META.revision;
  const t = Z.torres.objetos.por_tamano["menos de 50 m²"];
  const h = [
    ["Lo que falta en Overture es poco, y es lo pequeño", "En las seis zonas Overture tiene huella para el " + pct(Z.ladera.objetos.encontradas) + " o más de las construcciones oficiales, salvo en " + '<span class="geo">El Chicó</span>' + " (" + pct(Z.torres.objetos.encontradas) + "), donde se le escapan las construcciones pequeñas: de las de menos de 50 m² encuentra el " + pct(t.encontradas) + ". Garajes, porterías y cubiertas bajas entre torres."],
    ["Lo que sobra casi nunca es un error", "De " + R.n + " huellas sin respaldo oficial miradas una por una, " + R.total.real + " son cubiertas reales que la capa oficial no tiene y " + R.total.astilla + " son el mismo edificio partido de otra manera. Solo " + R.total.no + " no eran edificios. La exactitud por área subestima a Overture: mide también lo que le falta al catastro."],
    ["Las casas que el catastro todavía no tiene", "En el borde de " + '<span class="geo">Ciudad Bolívar</span>' + " el catastro tiene los lotes del asentamiento nuevo pero ni una construcción. Las de Google y Microsoft trazan esas casas: " + (R.por_zona.ladera.real || 0) + " de las 10 revisadas ahí eran casas reales. Para saber dónde creció la ciudad, la capa abierta va adelante."],
    ["Google se equivoca donde hay árboles", "Las huellas de Google rellenan donde no hay otra fuente. En " + '<span class="geo">El Chicó</span>' + ", con parques y parqueaderos, 8 de las 10 revisadas eran copas de árbol, pasto o carros. En " + '<span class="geo">Patio Bonito</span>' + " y " + '<span class="geo">Suba</span>' + " casi todo viene de Esri, que parte cada techo en pedazos: por eso la exactitud por área baja a " + pct(Z["popular-consolidado"].area.exactitud) + " sin que falte nada."],
  ];
  document.getElementById("hallazgos").innerHTML = h.map(([a, p]) => "<div><h3>" + a + "</h3><p>" + p + "</p></div>").join("");
}

function tabla() {
  const filas = META.zonas.map((z) => "<tr><td>" + z.nombre + "<br><small>" + z.tejido + "</small></td><td>" + num(z.objetos.oficiales_por_lote) + "</td><td>" + num(z.objetos.overture) + "</td><td>" + pct(z.area.exhaustividad) + "</td><td>" + pct(z.area.exactitud) + "</td><td>" + pct(z.objetos.encontradas) + "</td><td>" + pct(z.objetos.sin_respaldo) + "</td><td>" + Object.entries(z.fuentes).sort((a, b) => b[1].huellas - a[1].huellas).map(([f, v]) => f + " " + num(v.huellas)).join(", ") + "</td></tr>");
  document.getElementById("tabla").innerHTML = "<thead><tr><th>Zona</th><th>Construcciones oficiales (por lote)</th><th>Huellas Overture</th><th>Exhaustividad (área)</th><th>Exactitud (área)</th><th>Oficiales encontradas</th><th>Overture sin respaldo</th><th>Fuentes</th></tr></thead><tbody>" + filas.join("") + "</tbody>";
}

function claves() {
  const z = actual;
  const items = modo === "fuente"
    ? Object.entries(FUENTE).map(([f, c]) => [c, f, (z.fuentes[f] || {}).huellas || 0])
    : Object.entries(ESTADO).map(([k, [c, t]]) => [c, t, Math.round(z.objetos.overture * (k === "con respaldo" ? 1 - z.objetos.sin_respaldo : k.endsWith("en lote") ? z.objetos.sin_respaldo_en_lote : z.objetos.sin_respaldo_fuera_de_lote))]);
  document.getElementById("clv").innerHTML = items.map(([c, t, n]) => '<li><span class="muestra" style="border-color:' + c + '"></span>' + t + '<span class="n">' + num(n) + "</span></li>").join("");
}

function cuentas(z) {
  document.getElementById("cuentas").innerHTML = "<tbody><tr><td>Exhaustividad por área</td><td class='n'>" + pct(z.area.exhaustividad) + "</td></tr><tr><td>Exactitud por área</td><td class='n'>" + pct(z.area.exactitud) + "</td></tr><tr><td>Oficiales encontradas</td><td class='n'>" + pct(z.objetos.encontradas) + "</td></tr></tbody>";
}

async function elegir(id) {
  actual = META.zonas.find((z) => z.zona === id);
  document.querySelectorAll("#zonas button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.id === id));
  document.getElementById("que").innerHTML = '<span class="geo">' + actual.nombre + "</span>. " + actual.tejido + ".";
  cuentas(actual); claves();
  const [ofi, ove] = await Promise.all(["oficial", "overture"].map((k) => fetch("datos/" + id + "_" + k + ".geojson").then((r) => r.json())));
  for (const [k, d] of [["ofi", ofi], ["ove", ove]]) {
    if (mapa.getSource(k)) mapa.getSource(k).setData(d); else mapa.addSource(k, { type: "geojson", data: d });
  }
  const [w0, s0, e0, n0] = actual.caja_4326;
  const marco = { type: "Feature", geometry: { type: "Polygon", coordinates: [[[w0, s0], [e0, s0], [e0, n0], [w0, n0], [w0, s0]]] } };
  if (mapa.getSource("marco")) mapa.getSource("marco").setData(marco); else mapa.addSource("marco", { type: "geojson", data: marco });
  if (!mapa.getLayer("ove")) {
    mapa.addLayer({ id: "marco", type: "line", source: "marco", paint: { "line-color": "#ffffff", "line-width": 2, "line-dasharray": [3, 2] } });
    mapa.addLayer({ id: "ofi", type: "line", source: "ofi", paint: { "line-color": "#ffd400", "line-width": 1.2 } });
    mapa.addLayer({ id: "ove-relleno", type: "fill", source: "ove", paint: { "fill-color": color(), "fill-opacity": 0.16 } });
    mapa.addLayer({ id: "ove", type: "line", source: "ove", paint: { "line-color": color(), "line-width": 1.4 } });
  }
  aplicar();
  const [w, s, e, n] = actual.caja_4326;
  mapa.fitBounds([[w, s], [e, n]], { padding: 10, duration: 0 });
}

function aplicar() {
  if (!mapa.getLayer("ove")) return;
  mapa.setPaintProperty("ove", "line-color", color());
  mapa.setPaintProperty("ove-relleno", "fill-color", color());
  mapa.setLayoutProperty("ofi", "visibility", document.getElementById("ofi").checked ? "visible" : "none");
  claves();
}

mapa.on("click", "ove-relleno", (e) => {
  const p = e.features[0].properties;
  new maplibregl.Popup({ closeButton: false }).setLngLat(e.lngLat).setHTML("<b>" + p.fuente + "</b><br>" + p.estado + (p.num_floors && p.num_floors !== "null" ? "<br><span class='kicker'>" + p.num_floors + " pisos</span>" : "")).addTo(mapa);
});

(async () => {
  META = await fetch("datos/meta.json").then((r) => r.json());
  cifras(); hallazgos(); tabla();
  document.getElementById("zonas").innerHTML = META.zonas.map((z) => '<button type="button" data-id="' + z.zona + '" aria-pressed="false"><span class="geo">' + z.nombre + "</span><small>" + z.tejido.split(":")[0] + "</small></button>").join("");
  document.querySelectorAll("#zonas button").forEach((b) => b.addEventListener("click", () => elegir(b.dataset.id)));
  document.getElementById("modo").addEventListener("change", (e) => { modo = e.target.value; aplicar(); });
  document.getElementById("ofi").addEventListener("change", aplicar);
  const ir = () => elegir("ladera");
  if (mapa.loaded()) ir(); else mapa.on("load", ir);
})();
