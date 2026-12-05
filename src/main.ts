import "./estilos.css";
import sitioJson from "../config/sitio.json";
import { enlaceWhatsapp, fechaCorta, idDeBusqueda, soles } from "./formato";
import { htmlPanel } from "./panel";
import type { Datos, Lote, Sitio } from "./tipos";

const sitio = sitioJson as Sitio;
const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

const MENSAJES: Record<string, string> = {
  visita: "Hola, vi la web de Las Palmeras de Huaral y quiero separar un cupo para la visita del domingo.",
};

function enlacesFijos(): void {
  for (const a of document.querySelectorAll<HTMLAnchorElement>(".js-whatsapp")) {
    const url = enlaceWhatsapp(sitio, MENSAJES[a.dataset.mensaje ?? "visita"] ?? MENSAJES.visita);
    if (url) {
      a.href = url;
      a.target = "_blank";
      a.rel = "noopener";
    } else {
      a.classList.add("desactivado");
      a.title = "Falta el número de WhatsApp en config/sitio.json";
    }
  }
  for (const a of document.querySelectorAll<HTMLAnchorElement>(".js-mapas")) a.href = sitio.mapsUrl;
  $("nota-van").textContent = `El cupo en la van se separa con ${soles(sitio.vanPrecio)} por Yape.`;
}

async function iniciar(): Promise<void> {
  enlacesFijos();
  const r = await fetch("/datos/lotes.json", { cache: "no-cache" });
  const datos = (await r.json()) as Datos;
  const libres = datos.lotes.filter((l) => l.estado === "libre");
  const precios = libres.map((l) => l.precio).filter((p): p is number => typeof p === "number");
  const desde = precios.length ? Math.min(...precios) : 0;
  const hasta = precios.length ? Math.max(...precios) : 0;

  $("cifras").innerHTML = `
    <li><b>${datos.conteo.libre}</b> lotes libres</li>
    <li><b>${soles(desde)}</b> al contado, desde</li>
    <li><b>120 m²</b> (8 × 15 m)</li>`;
  $("aviso").textContent = `Disponibilidad según el plano del ${fechaCorta(datos.plano_fecha)}; se confirma al separar. Precios referenciales al contado, sujetos a disponibilidad.`;
  $("leyenda").innerHTML = `
    <span class="punto libre"></span>Libres <b>${datos.conteo.libre}</b>
    <span class="punto separado"></span>Separados <b>${datos.conteo.separado}</b>
    <span class="punto vendido"></span>Vendidos <b>${datos.conteo.vendido}</b>`;

  // --- panel del lote ---
  const panel = $<HTMLElement>("panel");
  let elegido: string | null = null;
  const { Mapa } = await import("./mapa");   // MapLibre se carga aparte: la portada aparece sin esperarlo
  const mapa = new Mapa($("lienzo"), datos, (l) => abrir(l));
  function abrir(l: Lote, centrar = false): void {
    elegido = l.id;
    mapa.marcar(l.id);
    if (centrar) mapa.irA(l.id);
    panel.innerHTML = htmlPanel(l, datos, sitio);
    panel.hidden = false;
    $("pista").hidden = true;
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
    if (t.closest(".cerrar")) cerrar();
    const c = t.closest<HTMLButtonElement>(".js-compartir");
    if (c) {
      const url = c.dataset.url ?? location.href;
      if (navigator.share) {
        await navigator.share({ title: c.dataset.titulo, url }).catch(() => undefined);
      } else {
        await navigator.clipboard.writeText(url);
        c.textContent = "✅ Enlace copiado";
      }
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && elegido) cerrar();
  });

  // --- filtros ---
  const tipos = [...new Set(libres.map((l) => l.tipo).filter((t): t is string => !!t))];
  const orden = ["Calle", "Frente al parque", "Avenida", "Esquina", "Óvalo"];
  tipos.sort((a, b) => orden.indexOf(a) - orden.indexOf(b));
  const hay48 = libres.some((l) => l.plan48);
  $("filtros").innerHTML = `
    <div class="chips" role="group" aria-label="Tipo de lote">
      ${tipos.map((t) => `<button type="button" class="chip" aria-pressed="false" data-tipo="${t}">${t}</button>`).join("")}
      ${hay48 ? `<button type="button" class="chip" aria-pressed="false" data-plan48="1">Inicial ${soles(sitio.plan48.inicial)}</button>` : ""}
    </div>
    ${precios.length ? `<label class="precio">
      <span>Precio al contado hasta <b id="precio-valor">${soles(hasta)}</b></span>
      <input id="precio" type="range" min="${desde}" max="${hasta}" step="500" value="${hasta}" />
    </label>` : ""}
    <p class="resultado" id="resultado"></p>`;
  const activos = new Set<string>();
  let solo48 = false;
  let tope = hasta;
  function aplicarFiltros(): void {
    const n = mapa.filtrar((l) =>
      (activos.size === 0 || (l.tipo !== undefined && activos.has(l.tipo))) &&
      (!solo48 || !!l.plan48) &&
      (l.precio === undefined || l.precio <= tope));
    const filtrando = activos.size > 0 || solo48 || tope < hasta;
    $("resultado").textContent = filtrando ? `${n} lotes libres cumplen tu filtro` : "";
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

  // --- búsqueda ---
  const buscar = $<HTMLInputElement>("buscar");
  buscar.addEventListener("change", () => {
    const id = idDeBusqueda(buscar.value);
    const l = id ? datos.lotes.find((x) => x.id === id) : undefined;
    buscar.setCustomValidity(l ? "" : "No encontramos ese lote en el plano");
    buscar.reportValidity();
    if (l) abrir(l, true);
  });

  // --- zoom ---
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
    boton3d.setAttribute("aria-pressed", "true");
    $("pista").hidden = true;
    void mapa.recorrido();
  });
  const botonPlano = $<HTMLButtonElement>("ver-plano");
  botonPlano.addEventListener("click", () => {
    const on = botonPlano.getAttribute("aria-pressed") !== "true";
    botonPlano.setAttribute("aria-pressed", String(on));
    mapa.planoVisible(on);
  });

  // --- enlace directo: #lote=F-3 ---
  const inicial = location.hash.match(/lote=([A-Z0-9]+-\d+)/i)?.[1]?.toUpperCase();
  const l = inicial ? datos.lotes.find((x) => x.id === inicial) : undefined;
  if (l) {
    $("mapa").scrollIntoView();
    abrir(l, true);
  }
}

iniciar().catch(() => {
  $("aviso").textContent = "No pudimos cargar el plano. Recarga la página o escríbenos por WhatsApp.";
});
