# Auditoría de huellas de edificios: Overture contra el catastro de Bogotá

Overture Maps reúne más de 2.500 millones de huellas de edificios de OpenStreetMap, Esri Community Maps y los
modelos de Google y Microsoft. Antes de extraer edificios otra vez con IA, conviene saber qué tan buenas son las que
ya existen. Este repositorio las mide contra la capa oficial **Construcción** del catastro de Bogotá (UAECD) en seis
zonas de 600 × 600 m, una por tipo de tejido urbano, y mira a ojo lo que no coincide.

**Visor:** `web/` (MapLibre, sin servidor). Se publica con GitHub Pages al fusionar en `main`.

## Lo que sale

| Zona | Tejido | Construcciones oficiales (por lote) | Huellas Overture | Exhaustividad (área) | Exactitud (área) | Oficiales encontradas | Overture sin respaldo |
|---|---|---:|---:|---:|---:|---:|---:|
| La Candelaria | Centro histórico | 533 | 779 | 84 % | 88 % | 95 % | 8 % |
| El Chicó | Torres de vivienda y oficinas, estrato alto | 291 | 532 | 82 % | 93 % | 92 % | 11 % |
| Patio Bonito | Barrio popular consolidado | 1.889 | 6.539 | 98 % | 61 % | 99 % | 41 % |
| Ciudad Bolívar | Borde de ladera | 856 | 1.327 | 91 % | 76 % | 96 % | 21 % |
| Puente Aranda | Bodegas y naves industriales de cubierta grande | 262 | 608 | 90 % | 94 % | 94 % | 5 % |
| Suba | Conjuntos de vivienda en serie y casas de los años 80 y 90 | 1.698 | 5.319 | 99 % | 70 % | 100 % | 32 % |

*Exhaustividad*: qué parte del área construida oficial cubre Overture. *Exactitud*: qué parte del área de Overture cae
sobre construcción oficial. *Encontradas*: construcciones oficiales, disueltas por lote, con al menos la mitad cubierta.
*Sin respaldo*: huellas de Overture con menos de la mitad sobre construcción oficial.

1. **Lo que le falta a Overture es poco.** Encuentra el 92 % o más de las construcciones oficiales en todas las zonas.
   En El Chicó se le escapa lo pequeño: de las 16 de menos de 50 m² encuentra 9. En las otras cinco zonas encuentra
   entre el 91 % y casi el 100 % de lo pequeño.
2. **«Sin respaldo» suele ser un edificio que existe.** De 60 huellas sin respaldo oficial (10 al azar por zona, semilla fija,
   `resultados/revision_visual.csv`), 19 son cubiertas reales que la capa oficial no tiene, 21 son el mismo edificio
   partido de otra manera 12 no son edificios y en 8 la imagen no deja distinguir. La exactitud por área subestima a Overture: mide también lo que
   le falta al catastro.
3. **El catastro va detrás en el borde de la ciudad.** En el borde de Ciudad Bolívar el catastro tiene los lotes del
   asentamiento reciente pero casi ninguna construcción; las huellas de Google y Microsoft trazan esas casas.
4. **Google se equivoca en lo abierto.** Sus huellas rellenan donde no hay otra fuente: en El Chicó, 8 de 10 revisadas
   no eran edificios (dos árboles, dos parqueaderos, dos calzadas, una cancha y un prado). En Patio Bonito y Suba casi
   todo viene de Esri, que parte cada techo en pedazos, y Overture cubre entre un 40 % y un 60 % más de área que la capa
   oficial: por eso la exactitud por área baja al 61 % y al 70 %. Cuánto de ese sobrante es techo real, la muestra no
   alcanza a decirlo.
5. **No hay corrimiento sistemático.** El desplazamiento que mejor alinea Overture con la capa oficial es 0 m en las
   seis zonas (rejilla de 0,25 m, ventana de ±5 m); OpenStreetMap solo, hasta 2 m en Puente Aranda.

![Borde de Ciudad Bolívar: construcción oficial a la izquierda, Overture por fuente a la derecha](docs/ladera.png)

## Cómo se reproduce

```bash
python -m venv .venv && .venv/Scripts/activate   # en Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
python -m auditoria.bajar          # capas oficiales (servicio de la UAECD) y Overture (DuckDB sobre S3), a datos/ (~15 min)
python -m auditoria.medir          # resultados/metricas.json y resultados/capas/
python -m auditoria.muestra        # la muestra para revisar a ojo (resultados/muestra/)
python -m auditoria.exportar_web   # web/datos/
pytest -q                          # pruebas sin red
```

El cuaderno `auditoria_huellas_bogota.ipynb` lee los resultados versionados y corre de punta a punta sin red; con
`BAJAR = True` rehace todo. Las zonas, el release de Overture y las URL de los servicios están en
`auditoria/zonas.yaml`: para otra ciudad se cambian ahí, junto con el servicio oficial de construcciones.

## Límites

- La capa oficial, las huellas y la imagen del fondo no son de la misma fecha. Una casa construida después de la
  última actualización del catastro sale como «sin respaldo» y es real.
- La revisión a ojo es de 60 huellas, sobre World Imagery: sirve para saber qué hay detrás de la cifra, no para dar
  un porcentaje con decimales.
- Seis zonas de 0,36 km² no son Bogotá: son seis tejidos. La cifra de una zona no se extiende a la ciudad.
- Overture incluye huellas de Esri Community Maps que en Bogotá vienen, al menos en parte, del mismo catastro; donde
  dominan, la coincidencia alta no dice nada de los modelos.

## Licencia

Código Apache-2.0 (`LICENSE`). Lo derivado combina datos de la UAECD (CC BY 4.0) y de Overture (ODbL) y se publica
bajo ODbL: ver `LICENSE-DATA.md`. Hecho por [GeoAI LATAM](https://geoailatam.terrnova.com).
