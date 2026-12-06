import "./estilos.css";
import sitioJson from "../config/sitio.json";
import { enlaceWhatsapp, fechaCorta, idDeBusqueda, soles } from "./formato";
import { abrirCotizacion, htmlPanel } from "./panel";
import type { Datos, Lote, Sitio } from "./tipos";

const sitio = sitioJson as Sitio;
const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

const MENSAJES: Record<string, string> = {
  visita: "Hola, vi la web de Las Palmeras de Huaral y quiero separar un cupo para la visita del domingo.",
  hola: "Hola, vi la web de Las Palmeras de Huaral y quiero más información.",
};

function enlacesFijos(): void {
  for (const a of document.querySelectorAll<HTMLAnchorElement>(".js-whatsapp")) {
    const url = enlaceWhatsapp(sitio, MENSAJES[a.dataset.mensaje ?? "hola"] ?? MENSAJES.hola);
    if (url) Object.assign(a, { href: url, target: "_blank", rel: "noopener" });
    else a.classList.add("desactivado");
  }
  for (const a of document.querySelectorAll<HTMLAnchorElement>(".js-mapas")) a.href = sitio.mapsUrl;
  $("nota-van").textContent = `El cupo en la van se separa con ${soles(sitio.vanPrecio)} por Yape.`;
}

/** El video del avance de obra se descarga y reproduce solo cuando el visitante llega a esa sección */
function videoPerezoso(): void {
  const v = $<HTMLVideoElement>("avance-video");
  new IntersectionObserver((entradas) => {
    for (const e of entradas) {
      if (e.isIntersecting) void v.play().catch(() => undefined);
      else v.pause();
    }
  }, { threshold: 0.35 }).observe(v);
}

async function iniciar(): Promise<void> {
  enlacesFijos();
  videoPerezoso();
  const r = await fetch("/datos/lotes.json", { cache: "no-cache" });
  const datos = (await r.json()) as Datos;
  const libres = datos.lotes.filter((l) => l.estado === "libre");
  const precios = libres.map((l) => l.precio).filter((p): p is number => typeof p === "number");
  const desde = precios.length ? Math.min(...precios) : 0;
  const hasta = precios.length ? Math.max(...precios) : 0;
  const fecha = fechaCorta(datos.plano_fecha);

  $("cifras").innerHTML = `
    <li><b>${datos.conteo.libre}</b> lotes disponibles</li>
    <li>desde <b>${soles(desde)}</b> al contado</li>
    <li><b>120 m²</b> · 8 × 15 m</li>`;
  $("plano-fecha").textContent = `Plano del ${fecha} · se actualiza a diario`;
  $("aviso").textContent = `Disponibilidad según el plano del ${fecha}; se confirma al separar. Precios sujetos a disponibilidad.`;
  $("conteos").innerHTML = `
    <li><span class="punto libre"></span>Disponibles<b>${datos.conteo.libre}</b></li>
    <li><span class="punto separado"></span>Separados<b>${datos.conteo.separado}</b></li>
    <li><span class="punto vendido"></span>Vendidos<b>${datos.conteo.vendido}</b></li>`;

  // --- el mapa (MapLibre se carga aparte) ---
  const { Mapa } = await import("./mapa");
  const panel = $<HTMLElement>("panel");
  const app = $<HTMLElement>("app");
  let elegido: Lote | null = null;
  let modo: "contado" | "cuotas" = "contado";
  const mapa = new Mapa($("lienzo"), datos, (l) => abrir(l));

  const intro = $<HTMLElement>("intro");
  function explorar(encuadrar = true): void {
    if (app.classList.contains("explorando")) return;
    app.classList.add("explorando");
    intro.setAttribute("aria-hidden", "true");
    mapa.detenerRecorrido();
    void mapa.modo3d(false).then(() => { if (encuadrar) mapa.encuadrar(); });
  }
  for (const b of document.querySelectorAll<HTMLElement>(".js-explorar")) {
    b.addEventListener("click", (e) => {
      if (b.tagName === "A") e.preventDefault();
      app.scrollIntoView({ behavior: "smooth" });
      explorar();
    });
  }

  function abrir(l: Lote, centrar = true): void {
    explorar(false);   // sin encuadre general: pisaría el vuelo al lote
    elegido = l;
    modo = "contado";
    mapa.marcar(l.id);
    if (centrar) mapa.irA(l.id);
    panel.innerHTML = htmlPanel(l, datos, sitio, modo);
    panel.hidden = false;
    app.classList.remove("filtros-abiertos");
    history.replaceState(null, "", `#lote=${l.id}`);
  }
  function cerrar(): void {
    elegido = null;
    mapa.marcar(null);
    panel.hidden = true;
    history.replaceState(null, "", location.pathname);
  }
  panel.addEventListener("click", async (e) => {
    const t = e.target as HTMLElement;
    if (t.closest(".cerrar")) return cerrar();
    const pestana = t.closest<HTMLButtonElement>(".pestana");
    if (pestana && elegido) {
      modo = pestana.dataset.modo === "cuotas" ? "cuotas" : "contado";
      panel.innerHTML = htmlPanel(elegido, datos, sitio, modo);
      return;
    }
    if (t.closest(".js-cotizar") && elegido) return abrirCotizacion(elegido, datos, sitio, modo);
    const c = t.closest<HTMLButtonElement>(".js-compartir");
    if (c) {
      const url = c.dataset.url ?? location.href;
      if (navigator.share) await navigator.share({ title: c.dataset.titulo, url }).catch(() => undefined);
      else {
        await navigator.clipboard.writeText(url);
        c.textContent = "✅ Enlace copiado";
      }
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") elegido ? cerrar() : app.classList.remove("filtros-abiertos");
  });

  // --- filtros ---
  const tipos = [...new Set(libres.map((l) => l.tipo).filter((t): t is string => !!t))];
  const orden = ["Calle", "Frente al parque", "Avenida", "Esquina", "Óvalo"];
  tipos.sort((a, b) => orden.indexOf(a) - orden.indexOf(b));
  const hay48 = libres.some((l) => l.plan48);
  $("filtros").innerHTML = `
    ${precios.length ? `<label class="precio">
      <span>Precio al contado hasta <b id="precio-valor">${soles(hasta)}</b></span>
      <input id="precio" type="range" min="${desde}" max="${hasta}" step="500" value="${hasta}" />
    </label>` : ""}
    <p class="panel-titulo">Tipo de lote</p>
    <div class="chips" role="group" aria-label="Tipo de lote">
      ${tipos.map((t) => `<button type="button" class="chip" aria-pressed="false" data-tipo="${t}">${t}</button>`).join("")}
      ${hay48 ? `<button type="button" class="chip" aria-pressed="false" data-plan48="1">Inicial ${soles(sitio.plan48.inicial)}</button>` : ""}
    </div>
    <p class="resultado" id="resultado">${datos.conteo.libre} lotes disponibles</p>`;
  const activos = new Set<string>();
  let solo48 = false;
  let tope = hasta;
  function aplicarFiltros(): void {
    const n = mapa.filtrar((l) =>
      (activos.size === 0 || (l.tipo !== undefined && activos.has(l.tipo))) &&
      (!solo48 || !!l.plan48) && (l.precio === undefined || l.precio <= tope));
    const filtrando = activos.size > 0 || solo48 || tope < hasta;
    $("resultado").textContent = `${n} ${n === 1 ? "lote disponible" : "lotes disponibles"}${filtrando ? " con tu filtro" : ""}`;
    $("resumen-movil").textContent = `${n} disponibles`;
  }
  $("filtros").addEventListener("click", (e) => {
    const b = (e.target as HTMLElement).closest<HTMLButtonElement>(".chip");
    if (!b) return;
    const on = b.getAttribute("aria-pressed") !== "true";
    b.setAttribute("aria-pressed", String(on));
    if (b.dataset.plan48) solo48 = on;
    else if (b.dataset.tipo) on ? activos.add(b.dataset.tipo) : activos.delete(b.dataset.tipo);
    aplicarFiltros();
  });
  document.getElementById("precio")?.addEventListener("input", (e) => {
    tope = Number((e.target as HTMLInputElement).value);
    $("precio-valor").textContent = soles(tope);
    aplicarFiltros();
  });
  $("resumen-movil").textContent = `${datos.conteo.libre} disponibles`;
  $("abrir-filtros").addEventListener("click", () => { explorar(); app.classList.add("filtros-abiertos"); });
  $("cerrar-filtros").addEventListener("click", () => app.classList.remove("filtros-abiertos"));

  // --- búsqueda ---
  const buscar = $<HTMLInputElement>("buscar");
  buscar.addEventListener("change", () => {
    const id = idDeBusqueda(buscar.value);
    const l = id ? datos.lotes.find((x) => x.id === id) : undefined;
    buscar.setCustomValidity(l ? "" : "No encontramos ese lote en el plano");
    buscar.reportValidity();
    if (l) abrir(l);
  });

  // --- controles del mapa ---
  $("zoom-mas").addEventListener("click", () => mapa.zoom(1.5));
  $("zoom-menos").addEventListener("click", () => mapa.zoom(1 / 1.5));
  $("zoom-todo").addEventListener("click", () => mapa.encuadrar());
  const boton3d = $<HTMLButtonElement>("modo-3d");
  boton3d.addEventListener("click", () => {
    const on = boton3d.getAttribute("aria-pressed") !== "true";
    boton3d.setAttribute("aria-pressed", String(on));
    void mapa.modo3d(on);
  });
  $("recorrido").addEventListener("click", () => {
    explorar();
    boton3d.setAttribute("aria-pressed", "true");
    void mapa.recorrido();
  });
  const botonPlano = $<HTMLButtonElement>("ver-plano");
  botonPlano.addEventListener("click", () => {
    const on = botonPlano.getAttribute("aria-pressed") !== "true";
    botonPlano.setAttribute("aria-pressed", String(on));
    mapa.planoVisible(on);
  });

  // --- enlace directo (#lote=F-3) o portada con el dron virtual ---
  const inicial = location.hash.match(/lote=([A-Z0-9]+-\d+)/i)?.[1]?.toUpperCase();
  const l = inicial ? datos.lotes.find((x) => x.id === inicial) : undefined;
  if (l) abrir(l);
  else void mapa.orbitar();
}

iniciar().catch(() => {
  $("aviso").textContent = "No pudimos cargar el mapa. Recarga la página o escríbenos por WhatsApp.";
});
