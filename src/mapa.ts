import * as maplibregl from "maplibre-gl";
import type { ExpressionSpecification, LngLatLike, Map as MapaGL } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import urlWorker from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import mapasJson from "../config/mapas.json";
import { soles } from "./formato";
import { nombreLote } from "./panel";
import { objetos3d } from "./objetos3d";
import type { Datos, Lote } from "./tipos";

interface ConfigMapas {
  satelite: { url: string; url_con_clave: string; maxzoom: number; atribucion: string; atribucion_con_clave: string };
  relieve: { url: string; maxzoom: number; atribucion: string };
  entorno: { imagen: string; fecha_base: string; fecha_desde: string; fecha_hasta: string; caja: number[]; zoom_lleno: number; zoom_fuera: number; atribucion: string };
  lugares: { nombre: string; lat: number; lon: number; detalle: string }[];
}
const config = mapasJson as ConfigMapas;
maplibregl.setWorkerUrl(urlWorker);

/** Las 4 esquinas de la foto del entorno (arriba-izq., arriba-der., abajo-der., abajo-izq.), como pide la fuente "image" */
const [oeste, sur, este, norte] = config.entorno.caja;
const esquinasEntorno: [[number, number], [number, number], [number, number], [number, number]] =
  [[oeste, norte], [este, norte], [este, sur], [oeste, sur]];
/** "2026-11-23" → "23 nov 2026": el día de la pasada base (la mayor parte de la foto; el resto rellena nubes) */
const fechaEntorno = new Date(`${config.entorno.fecha_base}T12:00:00Z`)
  .toLocaleDateString("es-PE", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).replace(".", "");

/** Paleta de la maqueta: lo disponible resalta en verde; lo demás, en gris claro (decisión de ekz) */
export const COLOR = {
  libre: "#22c55e",
  elegido: "#0e9f47",
  elegidoOcupado: "#9aa3a0",   // un lote no disponible elegido sigue gris (más oscuro): verde haría creer que está libre
  ocupado: "#c9cfcc",
  calle: "#8f8b84",
  vereda: "#ebe6dc",
  sardinel: "#f2c94c",
  pasto: "#6fae3e",
  flores: "#d6496f",
  otro: "#dcd6c9",
  fondo: "#e8e2d4",
} as const;
const ZOOM_LOTE = 18.7;
const capa = (nombre: string): ExpressionSpecification => ["==", ["get", "capa"], nombre];
const esLibre: ExpressionSpecification = ["==", ["get", "estado"], "libre"];
const estado = (nombre: string): ExpressionSpecification => ["boolean", ["feature-state", nombre], false];

/** Distancia en km en línea recta (fórmula del haversine) */
function km(a: [number, number], b: [number, number]): number {
  const r = (g: number) => (g * Math.PI) / 180;
  const d = Math.sin(r(b[1] - a[1]) / 2) ** 2 + Math.cos(r(a[1])) * Math.cos(r(b[1])) * Math.sin(r(b[0] - a[0]) / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(d));
}

/**
 * El mapa: satélite de fondo y, encima, la maqueta vectorial del proyecto (calles, veredas con sardinel, parques,
 * óvalo y los 623 lotes, nítidos a cualquier zoom), con nombres de calles, manzanas y lotes. En 3D: relieve real,
 * veredas, palmeras, árboles, postes de luz y el pórtico de ingreso.
 */
/** Satélite con licencia si hay clave de Esri (VITE_ESRI_KEY en .env.local, fuera de git); si no, el de prueba */
const claveEsri = import.meta.env.VITE_ESRI_KEY as string | undefined;
const satelite = claveEsri
  ? { url: `${config.satelite.url_con_clave}?token=${encodeURIComponent(claveEsri)}`, atribucion: config.satelite.atribucion_con_clave }
  : { url: config.satelite.url, atribucion: config.satelite.atribucion };

export class Mapa {
  private mapa: MapaGL;
  private porId = new Map<string, Lote>();
  private hover: string | null = null;
  private elegido: string | null = null;
  private es3d = false;
  /** Turno de la cámara: cada animación (portada, recorrido, vuelo) toma uno nuevo y la anterior se detiene sola
   *  al ver que ya no es su turno. Así nunca hay dos animaciones peleándose la cámara. */
  private turno = 0;
  private recorriendo = false;
  /** Avisa cuándo empieza y termina el recorrido (para el estado del botón) */
  alCambiarRecorrido: (activo: boolean) => void = () => {};
  private cargado = false;
  private pendiente: string | null = null;
  private listo: Promise<void>;
  private popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 12, className: "etiqueta-lote" });

  constructor(contenedor: HTMLElement, private datos: Datos, maqueta: GeoJSON.FeatureCollection, private alTocar: (lote: Lote) => void) {
    for (const l of datos.lotes) this.porId.set(l.id, l);
    const geo = datos.geo;
    this.mapa = new maplibregl.Map({
      container: contenedor,
      center: geo.centro as LngLatLike,
      zoom: 16.2,
      maxZoom: 20.5,
      bearing: geo.rumbo,
      pitch: 0,
      maxPitch: 76,
      attributionControl: { compact: true, customAttribution: config.entorno.atribucion },
      style: {
        version: 8,
        glyphs: `${location.origin}/fuentes/{fontstack}/{range}.pbf`,
        sources: {
          satelite: { type: "raster", tiles: [satelite.url], tileSize: 256, maxzoom: config.satelite.maxzoom,
                      attribution: satelite.atribucion },
          // Foto reciente del entorno (Sentinel-2, 10 m): de lejos muestra las urbanizaciones y vías de hoy
          entorno: { type: "image", url: config.entorno.imagen, coordinates: esquinasEntorno },
          relieve: { type: "raster-dem", tiles: [config.relieve.url], tileSize: 256, maxzoom: config.relieve.maxzoom,
                     encoding: "terrarium", attribution: config.relieve.atribucion },
          maqueta: { type: "geojson", data: maqueta },
          lotes: { type: "geojson", promoteId: "id", data: this.geojson() },
          objetos: { type: "geojson", data: objetos3d(maqueta) },
        },
        layers: [
          { id: "fondo", type: "background", paint: { "background-color": COLOR.fondo } },
          { id: "satelite", type: "raster", source: "satelite", paint: { "raster-fade-duration": 150 } },
          { id: "entorno", type: "raster", source: "entorno", maxzoom: config.entorno.zoom_fuera,
            paint: { "raster-fade-duration": 0, "raster-opacity": ["interpolate", ["linear"], ["zoom"],
              config.entorno.zoom_lleno, 1, config.entorno.zoom_fuera, 0] } },
          // --- la maqueta en el suelo ---
          { id: "calles", type: "fill", source: "maqueta", filter: capa("suelo"),
            paint: { "fill-color": COLOR.calle, "fill-opacity": ["interpolate", ["linear"], ["zoom"], 14, 0.55, 16.5, 0.95] } },
          { id: "otros", type: "fill", source: "maqueta", filter: capa("otro"), paint: { "fill-color": COLOR.otro } },
          { id: "otros-borde", type: "line", source: "maqueta", filter: capa("otro"),
            paint: { "line-color": "#b9b2a3", "line-width": 1, "line-dasharray": [3, 2] } },
          { id: "veredas", type: "fill", source: "maqueta", filter: capa("manzana"), paint: { "fill-color": COLOR.vereda } },
          { id: "parques", type: "fill", source: "maqueta", filter: capa("parque"), paint: { "fill-color": COLOR.pasto } },
          { id: "ovalo-anillo", type: "fill", source: "maqueta", filter: capa("ovalo-anillo"), paint: { "fill-color": COLOR.vereda } },
          { id: "ovalo-cesped", type: "fill", source: "maqueta", filter: capa("ovalo-cesped"), paint: { "fill-color": COLOR.pasto } },
          { id: "ovalo-flores", type: "line", source: "maqueta", filter: capa("ovalo-cesped"),
            paint: { "line-color": COLOR.flores, "line-width": ["interpolate", ["exponential", 2], ["zoom"], 15, 0.8, 19, 9] } },
          { id: "bermas", type: "fill", source: "maqueta", filter: capa("berma"), paint: { "fill-color": COLOR.pasto } },
          { id: "sardinel", type: "line", source: "maqueta",
            filter: ["any", capa("manzana"), capa("parque"), capa("berma"), capa("ovalo-anillo")],
            paint: { "line-color": COLOR.sardinel, "line-width": ["interpolate", ["exponential", 2], ["zoom"], 15, 0.4, 19, 3.2] } },
          // --- los lotes ---
          {
            id: "lotes-relleno", type: "fill", source: "lotes",
            paint: {
              "fill-color": ["case", estado("elegido"), ["case", esLibre, COLOR.elegido, COLOR.elegidoOcupado], esLibre, COLOR.libre, COLOR.ocupado],
              "fill-opacity": ["case", estado("elegido"), 1, estado("hover"), 0.8, estado("apagado"), 0.35, 1],
            },
          },
          {
            id: "lotes-borde", type: "line", source: "lotes",
            paint: {
              "line-color": ["case", estado("elegido"), ["case", esLibre, "#062b16", "#3d4543"], "rgba(255,255,255,0.85)"],
              "line-width": ["interpolate", ["linear"], ["zoom"], 15, ["case", estado("elegido"), 2, 0.3],
                17, ["case", estado("elegido"), 3, 0.8], 19, ["case", estado("elegido"), 3.5, 1.6]],
            },
          },
          // --- 3D: palmeras, árboles, postes y el pórtico (se ven también desde arriba, como en un plano) ---
          {
            id: "objetos", type: "fill-extrusion", source: "objetos", minzoom: 14.5,
            paint: {
              "fill-extrusion-color": ["get", "color"],
              "fill-extrusion-height": ["get", "alto"],
              "fill-extrusion-base": ["get", "base"],
              "fill-extrusion-opacity": 1,
              "fill-extrusion-vertical-gradient": true,
            },
          },
          // --- nombres ---
          {
            id: "nombres-calles", type: "symbol", source: "maqueta", filter: capa("calle"), minzoom: 16.2,
            layout: { "symbol-placement": "line", "text-field": ["get", "nombre"], "text-font": ["Noto Sans Medium"],
                      "text-size": ["interpolate", ["linear"], ["zoom"], 16.2, 10, 19, 14], "text-letter-spacing": 0.06,
                      "text-transform": "uppercase", "symbol-spacing": 420, "text-max-angle": 30 },
            paint: { "text-color": "#ffffff", "text-halo-color": "rgba(60,56,50,0.85)", "text-halo-width": 1.2 },
          },
          {
            id: "nombres-lugares", type: "symbol", source: "maqueta", filter: capa("nombre-lugar"), minzoom: 15.6,
            layout: { "text-field": ["get", "nombre"], "text-font": ["Noto Sans Medium"],
                      "text-size": ["interpolate", ["linear"], ["zoom"], 15.6, 10, 19, 15], "text-max-width": 7 },
            paint: { "text-color": "#1f4d14", "text-halo-color": "rgba(255,255,255,0.9)", "text-halo-width": 1.4 },
          },
          {
            id: "numeros-lotes", type: "symbol", source: "lotes", minzoom: 17.4,
            layout: { "text-field": ["get", "lote"], "text-font": ["Noto Sans Medium"],
                      "text-size": ["interpolate", ["linear"], ["zoom"], 17.4, 9, 19.5, 15], "text-padding": 1 },
            paint: { "text-color": ["case", esLibre, "#064022", "#59625f"] },
          },
          {
            id: "nombres-mz", type: "symbol", source: "maqueta", filter: capa("nombre-mz"), minzoom: 14.6, maxzoom: 17.8,
            layout: { "text-field": ["concat", "Mz ", ["get", "mz"]], "text-font": ["Noto Sans Medium"],
                      "text-size": ["interpolate", ["linear"], ["zoom"], 14.6, 10, 17, 16] },
            paint: { "text-color": "#10241f", "text-halo-color": "rgba(255,255,255,0.92)", "text-halo-width": 1.6 },
          },
        ],
      },
    });
    this.mapa.addControl(new maplibregl.NavigationControl({ visualizePitch: true, showZoom: false }), "bottom-right");
    this.mapa.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");
    this.apartarDeCreditos(contenedor);

    this.listo = new Promise((ok) => this.mapa.once("load", () => ok()));
    this.listo.then(() => {
      this.cargado = true;
      this.lugares();
      this.etiquetaEntorno(contenedor);
      if (this.pendiente) this.irA(this.pendiente);   // llegó con #lote=…: no se pisa con el encuadre inicial
      else this.vistaGeneral(false);
      if (this.elegido) this.mapa.setFeatureState({ source: "lotes", id: this.elegido }, { elegido: true });
    });

    // al pasar el mouse: se ilumina y muestra "Mz Z · Lote 7 · 120 m² · S/ 28 000"
    this.mapa.on("mousemove", "lotes-relleno", (e) => {
      const id = e.features?.[0]?.properties?.id as string | undefined;
      if (!id) return;
      this.mapa.getCanvas().style.cursor = "pointer";
      if (this.hover !== id) {
        if (this.hover) this.mapa.setFeatureState({ source: "lotes", id: this.hover }, { hover: false });
        this.hover = id;
        this.mapa.setFeatureState({ source: "lotes", id }, { hover: true });
      }
      const l = this.porId.get(id);
      if (l) this.popup.setLngLat(e.lngLat).setHTML(this.etiqueta(l)).addTo(this.mapa);
    });
    this.mapa.on("mouseleave", "lotes-relleno", () => {
      this.mapa.getCanvas().style.cursor = "";
      if (this.hover) this.mapa.setFeatureState({ source: "lotes", id: this.hover }, { hover: false });
      this.hover = null;
      this.popup.remove();
    });
    this.mapa.on("click", "lotes-relleno", (e) => {
      const id = e.features?.[0]?.properties?.id as string | undefined;
      const l = id ? this.porId.get(id) : undefined;
      if (l) this.alTocar(l);
    });
    // cualquier gesto del usuario corta el recorrido automático
    for (const ev of ["mousedown", "touchstart", "wheel"] as const) this.mapa.on(ev, () => this.cortar());
    // también los botones propios del mapa (brújula, inclinación): si no, cortarían un tramo y el recorrido seguiría torcido
    this.mapa.getContainer().addEventListener("pointerdown", (e) => {
      if ((e.target as HTMLElement).closest(".maplibregl-ctrl")) this.cortar();
    });
  }

  /** Deja sitio para los créditos, el aviso y la brújula según su tamaño real */
  private apartarDeCreditos(contenedor: HTMLElement): void {
    const app = contenedor.parentElement;
    if (!app) return;
    const esquina = contenedor.querySelector(".maplibregl-ctrl-bottom-right");
    const creditos = esquina?.querySelector(".maplibregl-ctrl-attrib");
    const controles = app.querySelector(".controles");
    const aviso = app.querySelector(".aviso");
    const aireBarra = 8;
    const aireZoom = 7; // separación original entre el zoom y la brújula a 1920 × 1080

    const observador = new ResizeObserver(() => {
      const fondo = app.getBoundingClientRect().bottom;
      const barra = controles?.getBoundingClientRect();
      let sobreCreditos = 0;
      if (barra) {
        for (const obstaculo of [creditos, aviso]) {
          const caja = obstaculo?.getBoundingClientRect();
          if (caja && caja.width > 0 && caja.height > 0 &&
              caja.left < barra.right + aireBarra && caja.right > barra.left - aireBarra) {
            sobreCreditos = Math.max(sobreCreditos, fondo - caja.top + aireBarra);
          }
        }
      }
      const sobreEsquina = esquina ? fondo - esquina.getBoundingClientRect().top + aireZoom : 0;
      app.style.setProperty("--sobre-creditos", `${Math.ceil(sobreCreditos)}px`);
      app.style.setProperty("--sobre-esquina", `${Math.ceil(sobreEsquina)}px`);
    });
    for (const elemento of [contenedor, esquina, creditos, controles, aviso]) {
      if (elemento) observador.observe(elemento, { box: "border-box" });
    }
    this.mapa.on("remove", () => observador.disconnect());
  }

  private geojson(): GeoJSON.FeatureCollection {
    return {
      type: "FeatureCollection",
      features: this.datos.lotes.map((l) => ({
        type: "Feature",
        properties: { id: l.id, estado: l.estado, lote: l.lote },
        geometry: { type: "Polygon", coordinates: [[...l.poly, l.poly[0]!]] },
      })),
    };
  }

  private etiqueta(l: Lote): string {
    const partes = [`<b>${nombreLote(l)}</b>`, `${Math.round(l.m2)} m²`];
    if (l.estado === "libre") partes.push(l.precio ? soles(l.precio) : "Precio a consultar");
    else partes.push("No disponible");
    return partes.join(" · ");
  }

  private lugares(): void {
    for (const p of config.lugares) {
      const d = km(this.datos.geo.centro, [p.lon, p.lat]);
      const el = document.createElement("div");
      el.className = "lugar";
      el.innerHTML = `<b>${p.nombre}</b><span>${p.detalle} · ${d.toFixed(0)} km en línea recta</span>`;
      new maplibregl.Marker({ element: el, anchor: "bottom" }).setLngLat([p.lon, p.lat]).addTo(this.mapa);
    }
    const yo = document.createElement("div");
    yo.className = "lugar lugar-proyecto";
    yo.innerHTML = "<b>Las Palmeras de Huaral</b><span>Antigua Panamericana Norte Km 6.5</span>";
    new maplibregl.Marker({ element: yo, anchor: "bottom" }).setLngLat(this.datos.geo.centro).addTo(this.mapa);
    const cerca = () => yo.classList.toggle("oculto-lejos", this.mapa.getZoom() > 14.6);
    this.mapa.on("zoom", cerca);
    cerca();
  }

  /** Margen para que lo elegido no quede debajo de la tarjeta: abajo en el celular, a la derecha en la computadora */
  private margen(): maplibregl.PaddingOptions {
    const caja = this.mapa.getContainer();
    return window.innerWidth < 900
      ? { top: 0, left: 0, right: 0, bottom: Math.round(caja.clientHeight * 0.5) }
      : { top: 0, left: 0, bottom: 0, right: Math.min(400, Math.round(caja.clientWidth * 0.35)) };
  }

  /** Detiene la animación en curso (portada o recorrido) y devuelve el turno nuevo */
  private cortar(): number {
    if (this.recorriendo) {
      this.recorriendo = false;
      this.alCambiarRecorrido(false);
    }
    return ++this.turno;
  }

  /** Todo el proyecto a la vista, orientado como el plano oficial */
  encuadrar(animar = true): void {
    this.cortar();
    this.vistaGeneral(animar);
  }

  private vistaGeneral(animar: boolean): void {
    // cameraForBounds no considera el giro: el zoom se calcula con las medidas reales del proyecto en metros
    const [a, b, c, d] = this.datos.geo.caja as [[number, number], [number, number], [number, number], [number, number]];
    const lat = this.datos.geo.centro[1];
    const lienzo = this.mapa.getContainer();
    const vertical = lienzo.clientHeight > lienzo.clientWidth;
    const ancho = km(a, b) * 1000;
    const alto = km(a, d) * 1000;
    const [an, al] = vertical ? [alto, ancho] : [ancho, alto];
    // en la computadora, el panel de filtros ocupa la izquierda: el proyecto se centra en lo que queda libre
    const izquierda = window.innerWidth >= 900 ? 330 : 0;
    const mpp = Math.max(an / (lienzo.clientWidth - izquierda), al / lienzo.clientHeight) * 1.06;
    const zoom = Math.log2((78271.517 * Math.cos((lat * Math.PI) / 180)) / mpp);   // MapLibre usa mosaicos de 512 px
    const centro: [number, number] = [(a[0] + c[0]) / 2, (a[1] + c[1]) / 2];
    const destino = { center: centro, zoom, bearing: this.rumboVista(), pitch: this.es3d ? 55 : 0,
                      padding: { top: 0, bottom: 0, right: 0, left: izquierda } };
    animar ? this.mapa.flyTo({ ...destino, duration: 1200 }) : this.mapa.jumpTo(destino);
  }

  /** Rumbo del mapa: el del plano oficial; en pantallas verticales, girado 90° para que el lado largo use el alto */
  private rumboVista(): number {
    const c = this.mapa.getContainer();
    return this.datos.geo.rumbo + (c.clientHeight > c.clientWidth ? 90 : 0);
  }

  zoom(factor: number): void {
    this.cortar();
    this.mapa.easeTo({ zoom: this.mapa.getZoom() + Math.log2(factor), duration: 300 });
  }

  irA(id: string): void {
    if (!this.cargado) {
      this.pendiente = id;
      return;
    }
    const l = this.porId.get(id);
    if (!l) return;
    this.cortar();
    this.mapa.flyTo({ center: l.c, zoom: ZOOM_LOTE, pitch: this.es3d ? 60 : 0, padding: this.margen(),
                      bearing: this.rumboVista(), duration: 1400, essential: true });
  }

  /** Vuela a un lugar del proyecto (pórtico, óvalo, parques), en 3D para que se vea como en la visita.
   *  El pórtico se mira desde la Av. El Sol hacia el óvalo, como en la foto del plano. */
  async volarA(c: [number, number], portico = false): Promise<void> {
    const t = this.cortar();
    await this.listo;
    await this.modo3d(true, false);
    if (t !== this.turno) return;
    const padding = window.innerWidth < 900 ? { top: 0, left: 0, right: 0, bottom: 0 } : { top: 0, bottom: 0, right: 0, left: 330 };
    this.mapa.flyTo({ center: c, zoom: portico ? 19.2 : 18.4, pitch: portico ? 72 : 62, padding, duration: 2200, essential: true,
                      bearing: this.datos.geo.rumbo + (portico ? 0 : 20) });
  }

  marcar(id: string | null): void {
    if (this.cargado && this.elegido) this.mapa.setFeatureState({ source: "lotes", id: this.elegido }, { elegido: false });
    this.elegido = id;
    if (this.cargado && id) this.mapa.setFeatureState({ source: "lotes", id }, { elegido: true });
  }

  filtrar(cumple: (l: Lote) => boolean): number {
    let n = 0;
    const estados: [string, boolean][] = [];
    for (const l of this.datos.lotes) {
      const ok = l.estado === "libre" && cumple(l);
      if (ok) n++;
      estados.push([l.id, l.estado === "libre" && !ok]);
    }
    const aplicar = () => { for (const [id, apagado] of estados) this.mapa.setFeatureState({ source: "lotes", id }, { apagado }); };
    this.cargado ? aplicar() : void this.listo.then(aplicar);
    return n;
  }

  get en3d(): boolean {
    return this.es3d;
  }

  /** Vista 3D: relieve real (los cerros), cielo y cámara inclinada. Los lotes y las veredas van pegados al relieve
   *  (si se extruyen, en terreno con pendiente aparecen "muros" debajo); lo que tiene altura son los objetos. */
  async modo3d(activar: boolean, inclinar = true): Promise<void> {
    await this.listo;
    if (activar === this.es3d) return;   // ya está así: no mover la cámara (cortaría un vuelo en curso)
    this.es3d = activar;
    if (activar) {
      this.mapa.setTerrain({ source: "relieve", exaggeration: 1.3 });
      this.mapa.setSky({ "sky-color": "#a9cbe0", "horizon-color": "#efe7da", "fog-color": "#e9e2d6", "sky-horizon-blend": 0.6,
                         "horizon-fog-blend": 0.5, "fog-ground-blend": 0.4 });
      if (inclinar) this.mapa.easeTo({ pitch: 60, duration: 900 });
    } else {
      this.mapa.setTerrain(null);
      if (inclinar) this.mapa.easeTo({ pitch: 0, duration: 700 });
    }
  }

  /** Un tramo de vuelo; termina cuando la cámara llega (o a más tardar un poco después, por si otro movimiento lo cortó) */
  private tramo(opts: maplibregl.FlyToOptions): Promise<void> {
    return new Promise<void>((ok) => {
      // el aviso de llegada se escucha DESPUÉS de empezar el vuelo: flyTo detiene el movimiento anterior y ese "moveend"
      // no es el nuestro (si se escuchara antes, el tramo terminaría al instante y se saltaría)
      this.mapa.flyTo({ ...opts, essential: true });
      const listo = () => { clearTimeout(reloj); ok(); };
      const reloj = setTimeout(() => { this.mapa.off("moveend", listo); ok(); }, (opts.duration ?? 2000) + 1500);
      this.mapa.once("moveend", listo);
    });
  }

  /** Gira la cámara despacio mientras siga siendo el turno t */
  private girar(t: number, velocidad: number): void {
    let rumbo = this.mapa.getBearing();
    const paso = () => {
      if (t !== this.turno) return;
      rumbo += velocidad;
      this.mapa.jumpTo({ bearing: rumbo });
      requestAnimationFrame(paso);
    };
    requestAnimationFrame(paso);
  }

  /** La cámara está lejos del proyecto (por ejemplo, el recorrido se detuvo sobre el puerto) */
  get lejos(): boolean {
    const c = this.mapa.getCenter();
    return this.mapa.getZoom() < 14 || km([c.lng, c.lat], this.datos.geo.centro as [number, number]) > 1.5;
  }

  get enRecorrido(): boolean {
    return this.recorriendo;
  }

  /** Recorrido de cámara: del Megapuerto al proyecto, el pórtico, el óvalo y una vuelta (como un dron).
   *  Siempre en 3D: si estaba en 2D, lo activa. */
  async recorrido(): Promise<void> {
    const t = this.cortar();
    this.recorriendo = true;
    this.alCambiarRecorrido(true);
    await this.listo;
    await this.modo3d(true, false);
    const sigue = () => t === this.turno;
    if (!sigue()) return;
    const centro = this.datos.geo.centro;
    const puerto = config.lugares[0];
    const portico = this.datos.lugares.find((l) => l.nombre.startsWith("Pórtico"));
    const padding = { top: 0, bottom: 0, left: 0, right: 0 };
    const rumbo = this.datos.geo.rumbo;
    const tramos: maplibregl.FlyToOptions[] = [
      ...(puerto ? [{ center: [puerto.lon, puerto.lat] as [number, number], zoom: 12.6, pitch: 55, bearing: 20, duration: 2600 }] : []),
      { center: centro, zoom: 15.8, pitch: 62, bearing: rumbo - 30, duration: 4200, curve: 1.6 },
      // el pórtico visto desde la Av. El Sol, mirando hacia el óvalo (como en la foto del plano)
      ...(portico ? [{ center: portico.c, zoom: 18.6, pitch: 70, bearing: rumbo, duration: 3200 },
                     { center: centro, zoom: 18.2, pitch: 66, bearing: rumbo + 10, duration: 4200, curve: 1.1 }] : []),
      { center: centro, zoom: 16.9, pitch: 62, bearing: rumbo + 25, duration: 2500 },
    ];
    for (const opts of tramos) {
      await this.tramo({ padding, ...opts });
      if (!sigue()) return;
    }
    // al final, una vuelta lenta alrededor del proyecto hasta que la persona toque el mapa
    this.girar(t, 0.1);
  }

  /** Portada: el proyecto en 3D girando despacio, como un dron (se detiene al explorar o tocar el mapa) */
  async orbitar(): Promise<void> {
    const t = this.cortar();
    await this.listo;
    await this.modo3d(true, false);
    if (t !== this.turno) return;
    // el proyecto gira a la derecha del título (computadora) o encima de él (celular)
    const caja = this.mapa.getContainer();
    const celular = window.innerWidth < 900;
    const padding = celular ? { top: 0, left: 0, right: 0, bottom: Math.round(caja.clientHeight * 0.45) }
                            : { top: 0, bottom: 0, right: 0, left: Math.round(caja.clientWidth * 0.42) };
    this.mapa.jumpTo({ center: this.datos.geo.centro, zoom: celular ? 15.4 : 16.1, pitch: 62, bearing: this.datos.geo.rumbo - 25, padding });
    this.girar(t, 0.05);
  }

  detenerRecorrido(): void {
    this.cortar();
  }

  /** Etiqueta "foto del entorno: <fecha>": se ve mientras se ve la foto Sentinel-2 (de lejos) */
  private etiquetaEntorno(contenedor: HTMLElement): void {
    const el = document.createElement("div");
    el.className = "etiqueta-entorno";
    el.textContent = `Entorno: foto satelital del ${fechaEntorno}`;
    contenedor.appendChild(el);
    const ver = () => el.classList.toggle("oculta",
      this.mapa.getZoom() >= config.entorno.zoom_fuera - 0.3 || this.mapa.getLayoutProperty("entorno", "visibility") === "none");
    this.mapa.on("zoom", ver);
    this.mapa.on("styledata", ver);
    ver();
  }

  /** Muestra u oculta la foto satelital (sin ella queda la maqueta limpia) */
  sateliteVisible(visible: boolean): void {
    this.mapa.setLayoutProperty("satelite", "visibility", visible ? "visible" : "none");
    this.mapa.setLayoutProperty("entorno", "visibility", visible ? "visible" : "none");
  }
}
