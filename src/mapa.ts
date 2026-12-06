import * as maplibregl from "maplibre-gl";
import type { GeoJSONSource, LngLatLike, Map as MapaGL } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import urlWorker from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import mapasJson from "../config/mapas.json";
import { soles } from "./formato";
import { nombreLote } from "./panel";
import type { Datos, Lote } from "./tipos";

interface ConfigMapas {
  satelite: { url: string; maxzoom: number; atribucion: string };
  relieve: { url: string; maxzoom: number; atribucion: string };
  lugares: { nombre: string; lat: number; lon: number; detalle: string }[];
}
const config = mapasJson as ConfigMapas;
maplibregl.setWorkerUrl(urlWorker);

// Los vendidos (la mayoría) van en gris: lo que resalta es lo que se puede comprar
const COLORES = { libre: "#22c55e", separado: "#f5b014", vendido: "#9aa5a4" } as const;
const ZOOM_LOTE = 18.6;

/** Distancia en km en línea recta (fórmula del haversine) */
function km(a: [number, number], b: [number, number]): number {
  const r = (g: number) => (g * Math.PI) / 180;
  const d = Math.sin(r(b[1] - a[1]) / 2) ** 2 + Math.cos(r(a[1])) * Math.cos(r(b[1])) * Math.sin(r(b[0] - a[0]) / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(d));
}

/**
 * El mapa: satélite, el plano oficial encima (georreferenciado), los lotes como polígonos con su color,
 * relieve en 3D, recorrido de cámara y lugares cercanos. Mantiene la misma interfaz que el plano 2D.
 */
export class Mapa {
  private mapa: MapaGL;
  private hover: string | null = null;
  private elegido: string | null = null;
  private es3d = false;
  private girando = false;
  private cargado = false;
  private pendiente: string | null = null;
  private listo: Promise<void>;
  private popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 12, className: "etiqueta-lote" });

  constructor(contenedor: HTMLElement, private datos: Datos, private alTocar: (lote: Lote) => void) {
    const geo = datos.geo;
    this.mapa = new maplibregl.Map({
      container: contenedor,
      center: geo.centro as LngLatLike,
      zoom: 16.4,
      bearing: geo.rumbo,
      pitch: 0,
      maxPitch: 78,
      attributionControl: { compact: true },
      style: {
        version: 8,
        sources: {
          satelite: { type: "raster", tiles: [config.satelite.url], tileSize: 256, maxzoom: config.satelite.maxzoom,
                      attribution: config.satelite.atribucion },
          relieve: { type: "raster-dem", tiles: [config.relieve.url], tileSize: 256, maxzoom: config.relieve.maxzoom,
                     encoding: "terrarium", attribution: config.relieve.atribucion },
          plano: { type: "image", url: `/${datos.imagen.archivo}`,
                   coordinates: geo.plano as [[number, number], [number, number], [number, number], [number, number]] },
          lotes: { type: "geojson", promoteId: "id", data: this.geojson() },
        },
        layers: [
          { id: "satelite", type: "raster", source: "satelite" },
          { id: "plano", type: "raster", source: "plano", paint: { "raster-opacity": 0.9, "raster-fade-duration": 0 } },
          {
            id: "lotes-relleno", type: "fill", source: "lotes",
            paint: {
              "fill-color": ["match", ["get", "estado"], "libre", COLORES.libre, "separado", COLORES.separado, COLORES.vendido],
              "fill-opacity": ["case",
                ["boolean", ["feature-state", "elegido"], false], 0.95,
                ["boolean", ["feature-state", "hover"], false], 0.85,
                ["boolean", ["feature-state", "apagado"], false], 0.12,
                ["==", ["get", "estado"], "vendido"], 0.32,
                ["==", ["get", "estado"], "libre"], 0.72, 0.7],
            },
          },
          {
            id: "lotes-3d", type: "fill-extrusion", source: "lotes", layout: { visibility: "none" },
            paint: {
              "fill-extrusion-color": ["match", ["get", "estado"], "libre", COLORES.libre, "separado", COLORES.separado, COLORES.vendido],
              "fill-extrusion-height": ["case",
                ["boolean", ["feature-state", "elegido"], false], 9,
                ["boolean", ["feature-state", "hover"], false], 4,
                ["boolean", ["feature-state", "apagado"], false], 0.2,
                ["==", ["get", "estado"], "vendido"], 0.25, 2.2],
              "fill-extrusion-opacity": 0.88,
            },
          },
          {
            id: "lotes-borde", type: "line", source: "lotes",
            paint: {
              "line-color": ["case", ["boolean", ["feature-state", "elegido"], false], "#ffffff",
                ["==", ["get", "estado"], "vendido"], "rgba(60,70,70,0.35)", "rgba(10,40,30,0.85)"],
              "line-width": ["case", ["boolean", ["feature-state", "elegido"], false], 3.5, 0.8],
            },
          },
        ],
      },
    });
    this.mapa.addControl(new maplibregl.NavigationControl({ visualizePitch: true, showZoom: false }), "bottom-right");
    this.mapa.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");

    this.listo = new Promise((ok) => this.mapa.once("load", () => ok()));
    this.listo.then(() => {
      this.cargado = true;
      this.lugares();
      if (this.pendiente) this.irA(this.pendiente);   // llegó con #lote=…: no se pisa con el encuadre inicial
      else this.encuadrar(false);
      if (this.elegido) this.mapa.setFeatureState({ source: "lotes", id: this.elegido }, { elegido: true });
    });

    // al pasar el mouse: se ilumina y muestra "Mz Z · Lote 7 · 120 m² · S/ 28 000"
    this.mapa.on("mousemove", "lotes-relleno", (e) => {
      const f = e.features?.[0];
      const id = f?.properties?.id as string | undefined;
      if (!id) return;
      this.mapa.getCanvas().style.cursor = "pointer";
      if (this.hover !== id) {
        if (this.hover) this.mapa.setFeatureState({ source: "lotes", id: this.hover }, { hover: false });
        this.hover = id;
        this.mapa.setFeatureState({ source: "lotes", id }, { hover: true });
      }
      const l = this.datos.lotes.find((x) => x.id === id);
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
      const l = id ? this.datos.lotes.find((x) => x.id === id) : undefined;
      if (l) this.alTocar(l);
    });
    // cualquier gesto del usuario corta el recorrido automático
    for (const ev of ["mousedown", "touchstart", "wheel"] as const) this.mapa.on(ev, () => (this.girando = false));
  }

  private geojson(): GeoJSON.FeatureCollection {
    return {
      type: "FeatureCollection",
      features: this.datos.lotes.filter((l) => l.poly).map((l) => ({
        type: "Feature",
        properties: { id: l.id, estado: l.estado },
        geometry: { type: "Polygon", coordinates: [[...(l.poly as [number, number][]), (l.poly as [number, number][])[0]]] },
      })),
    };
  }

  private etiqueta(l: Lote): string {
    const partes = [`<b>${nombreLote(l)}</b>`];
    if (l.frente && l.fondo) partes.push(`${l.frente} × ${l.fondo} m`);
    if (l.estado === "libre") partes.push(l.precio ? soles(l.precio) : "Precio a consultar");
    else partes.push("No disponible");
    return partes.join(" · ");
  }

  private lugares(): void {
    for (const p of config.lugares) {
      const d = km(this.datos.geo.centro as [number, number], [p.lon, p.lat]);
      const el = document.createElement("div");
      el.className = "lugar";
      el.innerHTML = `<b>${p.nombre}</b><span>${p.detalle} · ${d.toFixed(0)} km en línea recta</span>`;
      new maplibregl.Marker({ element: el, anchor: "bottom" }).setLngLat([p.lon, p.lat]).addTo(this.mapa);
    }
    const yo = document.createElement("div");
    yo.className = "lugar lugar-proyecto";
    yo.innerHTML = "<b>Las Palmeras de Huaral</b><span>Antigua Panamericana Norte Km 6.5</span>";
    new maplibregl.Marker({ element: yo, anchor: "bottom" }).setLngLat(this.datos.geo.centro as LngLatLike).addTo(this.mapa);
    const cerca = () => yo.classList.toggle("oculto-lejos", this.mapa.getZoom() > 14.8);
    this.mapa.on("zoom", cerca);
    cerca();
  }

  /** Todo el proyecto a la vista, orientado como el plano oficial */
  encuadrar(animar = true): void {
    this.girando = false;
    this.mapa.setPadding({ top: 0, bottom: 0, left: 0, right: 0 });
    // cameraForBounds no considera el giro: el zoom se calcula con las medidas reales del plano en metros
    const [a, b, , d] = this.datos.geo.plano as [number, number][];
    const lat = this.datos.geo.centro[1] ?? 0;
    const m = (p: [number, number], q: [number, number]) => km(p, q) * 1000;
    const ancho = m(a, b);
    const alto = m(a, d);
    const lienzo = this.mapa.getContainer();
    const vertical = lienzo.clientHeight > lienzo.clientWidth;
    const [an, al] = vertical ? [alto, ancho] : [ancho, alto];
    const mpp = Math.max(an / lienzo.clientWidth, al / lienzo.clientHeight) * 1.08;
    const zoom = Math.log2((78271.517 * Math.cos((lat * Math.PI) / 180)) / mpp);   // MapLibre usa mosaicos de 512 px
    const centro: [number, number] = [(a[0] + this.datos.geo.plano[2]![0]!) / 2, (a[1] + this.datos.geo.plano[2]![1]!) / 2];
    const destino = { center: centro, zoom, bearing: this.rumboVista(), pitch: this.es3d ? 55 : 0 };
    animar ? this.mapa.flyTo({ ...destino, duration: 1200 }) : this.mapa.jumpTo(destino);
  }

  /** Rumbo del mapa: el del plano oficial; en pantallas verticales, girado 90° para que el lado largo use el alto */
  private rumboVista(): number {
    const c = this.mapa.getContainer();
    return this.datos.geo.rumbo + (c.clientHeight > c.clientWidth ? 90 : 0);
  }

  zoom(factor: number): void {
    this.mapa.easeTo({ zoom: this.mapa.getZoom() + Math.log2(factor), duration: 300 });
  }

  irA(id: string): void {
    if (!this.cargado) {
      this.pendiente = id;
      return;
    }
    const l = this.datos.lotes.find((x) => x.id === id);
    if (!l?.c) return;
    this.girando = false;
    // deja libre el espacio del panel: abajo en el celular, a la derecha en la computadora
    const caja = this.mapa.getContainer();
    const celular = window.innerWidth < 900;
    const padding = celular ? { top: 0, left: 0, right: 0, bottom: Math.round(caja.clientHeight * 0.5) }
                            : { top: 0, left: 0, bottom: 0, right: Math.min(400, Math.round(caja.clientWidth * 0.35)) };
    this.mapa.flyTo({ center: l.c as LngLatLike, zoom: ZOOM_LOTE, pitch: this.es3d ? 60 : 0, padding,
                      bearing: this.rumboVista(), duration: 1400, essential: true });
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

  /** Vista 3D: relieve real (los cerros), cielo, lotes con altura y cámara inclinada */
  async modo3d(activar: boolean): Promise<void> {
    await this.listo;
    if (activar === this.es3d) return;   // ya está así: no mover la cámara (cortaría un vuelo en curso)
    this.es3d = activar;
    if (activar) {
      this.mapa.setTerrain({ source: "relieve", exaggeration: 1.4 });
      this.mapa.setSky({ "sky-color": "#a9cbe0", "horizon-color": "#efe7da", "fog-color": "#e9e2d6", "sky-horizon-blend": 0.6,
                         "horizon-fog-blend": 0.5, "fog-ground-blend": 0.4 });
      this.mapa.setLayoutProperty("lotes-3d", "visibility", "visible");
      this.mapa.easeTo({ pitch: 60, duration: 900 });
    } else {
      this.mapa.setTerrain(null);
      this.mapa.setLayoutProperty("lotes-3d", "visibility", "none");
      this.mapa.easeTo({ pitch: 0, duration: 700 });
    }
  }

  /** Recorrido de cámara: desde el Megapuerto hasta el proyecto, y una vuelta alrededor (como un dron) */
  async recorrido(): Promise<void> {
    await this.listo;
    if (!this.es3d) await this.modo3d(true);
    this.girando = true;
    const centro = this.datos.geo.centro as [number, number];
    const puerto = config.lugares[0];
    const paso = (opts: maplibregl.FlyToOptions) =>
      new Promise<void>((ok) => { this.mapa.once("moveend", () => ok()); this.mapa.flyTo({ ...opts, essential: true }); });
    if (puerto) await paso({ center: [puerto.lon, puerto.lat], zoom: 12.6, pitch: 55, bearing: 20, duration: 2200 });
    if (!this.girando) return;
    await paso({ center: centro, zoom: 15.6, pitch: 65, bearing: this.datos.geo.rumbo - 40, duration: 4200, curve: 1.6 });
    let rumbo = this.mapa.getBearing();
    const girar = () => {
      if (!this.girando) return;
      rumbo += 0.12;
      this.mapa.jumpTo({ bearing: rumbo });
      requestAnimationFrame(girar);
    };
    this.mapa.easeTo({ zoom: 16.8, pitch: 62, duration: 2500 });
    requestAnimationFrame(girar);
  }

  /** Portada: el proyecto en 3D girando despacio, como un dron (se detiene al explorar o tocar el mapa) */
  async orbitar(): Promise<void> {
    await this.listo;
    await this.modo3d(true);
    this.girando = true;
    const centro = this.datos.geo.centro as LngLatLike;
    // el proyecto gira a la derecha del título (computadora) o encima de él (celular)
    const caja = this.mapa.getContainer();
    const celular = window.innerWidth < 900;
    const padding = celular ? { top: 0, left: 0, right: 0, bottom: Math.round(caja.clientHeight * 0.45) }
                            : { top: 0, bottom: 0, right: 0, left: Math.round(caja.clientWidth * 0.42) };
    this.mapa.jumpTo({ center: centro, zoom: celular ? 15.3 : 15.9, pitch: 64, bearing: this.datos.geo.rumbo - 25, padding });
    let rumbo = this.mapa.getBearing();
    const girar = () => {
      if (!this.girando) return;
      rumbo += 0.06;
      this.mapa.jumpTo({ bearing: rumbo });
      requestAnimationFrame(girar);
    };
    requestAnimationFrame(girar);
  }

  detenerRecorrido(): void {
    this.girando = false;
  }

  /** Muestra u oculta el plano oficial encima del satélite */
  planoVisible(visible: boolean): void {
    this.mapa.setPaintProperty("plano", "raster-opacity", visible ? 0.9 : 0);
  }

  get fuente(): GeoJSONSource | undefined {
    return this.mapa.getSource("lotes") as GeoJSONSource | undefined;
  }
}
