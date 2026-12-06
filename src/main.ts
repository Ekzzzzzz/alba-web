import "./estilos.css";
import sitioJson from "../config/sitio.json";
import { enlaceWhatsapp, fechaCorta, idsDeBusqueda, soles } from "./formato";
import { abrirCotizacion, htmlPanel, icono, nombreLote, planMasLargo, type Modo } from "./panel";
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
  const [r, rm] = await Promise.all([fetch("/datos/lotes.json", { cache: "no-cache" }), fetch("/datos/mapa.json", { cache: "no-cache" })]);
  if (!r.ok || !rm.ok) throw new Error("datos");
  const datos = (await r.json()) as Datos;
  const maqueta = (await rm.json()) as GeoJSON.FeatureCollection;
  const libres = datos.lotes.filter((l) => l.estado === "libre");
  const precios = libres.map((l) => l.precio).filter((p): p is number => typeof p === "number");
  const desde = precios.length ? Math.min(...precios) : 0;
  const hasta = precios.length ? Math.max(...precios) : 0;
  const fecha = fechaCorta(datos.plano_fecha);

  const cuotas = libres.flatMap((l) => l.planes ?? []).map((p) => p[2]);
  $("cifras").innerHTML = `
    <li><b>${datos.conteo.libre}</b> lotes disponibles</li>
    ${desde ? `<li>desde <b>${soles(desde)}</b> al contado</li>` : ""}
    ${cuotas.length ? `<li>cuotas desde <b>${soles(Math.min(...cuotas))}</b> al mes</li>` : ""}`;
  $("plano-fecha").textContent = `Plano del ${fecha} · se actualiza a diario`;
  $("aviso").textContent = `Disponibilidad y precios según el plano del ${fecha}; se confirman al separar.`;
  $("conteos").innerHTML = `
    <li><span class="punto libre"></span>Disponibles<b>${datos.conteo.libre}</b></li>
    <li><span class="punto ocupado"></span>No disponibles<b>${datos.conteo["no-disponible"]}</b></li>`;

  // --- el mapa (MapLibre se carga aparte) ---
  const { Mapa } = await import("./mapa");
  const panel = $<HTMLElement>("panel");
  const app = $<HTMLElement>("app");
  let elegido: Lote | null = null;
  let modo: Modo = { tipo: "contado" };
  const mapa = new Mapa($("lienzo"), datos, maqueta, (l) => abrir(l));
  if (import.meta.env.DEV) Object.assign(window, { __mapa: mapa });   // solo en desarrollo, para las pruebas del navegador

  const intro = $<HTMLElement>("intro");
  const boton3d = $<HTMLButtonElement>("modo-3d");
  /** Quita la portada (solo la pantalla: no mueve la cámara). Devuelve si estaba puesta. */
  function quitarPortada(): boolean {
    if (app.classList.contains("explorando")) return false;
    app.classList.add("explorando");
    intro.setAttribute("aria-hidden", "true");
    return true;
  }
  /** Sale de la portada (vista 2D). Devuelve cuándo terminó, para que otro vuelo no se cruce con este. */
  function explorar(encuadrar = true): Promise<void> {
    if (!quitarPortada()) return Promise.resolve();
    mapa.detenerRecorrido();
    boton3d.setAttribute("aria-pressed", "false");
    return mapa.modo3d(false, encuadrar).then(() => { if (encuadrar) mapa.encuadrar(); });
  }
  for (const b of document.querySelectorAll<HTMLElement>(".js-explorar")) {
    b.addEventListener("click", (e) => {
      if (b.tagName === "A") e.preventDefault();
      app.scrollIntoView({ behavior: "smooth" });
      explorar();
    });
  }

  function abrir(l: Lote, centrar = true): void {
    // sin encuadre general (pisaría el vuelo al lote); el vuelo empieza cuando la portada ya se fue
    void explorar(false).then(() => { if (centrar) mapa.irA(l.id); });
    elegido = l;
    modo = { tipo: "contado" };
    mapa.marcar(l.id);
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
    const pestana = t.closest<HTMLButtonElement>(".pestana, .plan");
    if (pestana && elegido) {
      const meses = Number(pestana.dataset.meses) || planMasLargo(elegido);
      modo = pestana.dataset.modo === "contado" || !meses ? { tipo: "contado" } : { tipo: "cuotas", meses };
      panel.innerHTML = htmlPanel(elegido, datos, sitio, modo);
      return;
    }
    if (t.closest(".js-cotizar") && elegido) return abrirCotizacion(elegido, datos, sitio, modo);
    const c = t.closest<HTMLButtonElement>(".js-compartir");
    if (c) {
      const url = c.dataset.url ?? location.href;
      if (navigator.share) await navigator.share({ title: c.dataset.titulo, url }).catch(() => undefined);
      else {
        // sin HTTPS el portapapeles no está disponible: entonces se muestra el enlace para copiarlo a mano
        const copiado = await navigator.clipboard?.writeText(url).then(() => true, () => false);
        if (copiado) {
          const antes = c.innerHTML;
          c.innerHTML = `${icono("compartir")}Enlace copiado`;
          setTimeout(() => (c.innerHTML = antes), 2200);
        } else window.prompt("Copia este enlace:", url);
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
  const hay48 = libres.some((l) => l.planes?.some((p) => p[0] === 48));
  $("filtros").innerHTML = `
    ${precios.length ? `<label class="precio">
      <span>Precio al contado hasta <b id="precio-valor">${soles(hasta)}</b></span>
      <input id="precio" type="range" min="${desde}" max="${hasta}" step="500" value="${hasta}" />
    </label>` : ""}
    <p class="panel-titulo">Tipo de lote</p>
    <div class="chips" role="group" aria-label="Tipo de lote">
      ${tipos.map((t) => `<button type="button" class="chip" aria-pressed="false" data-tipo="${t}">${t}</button>`).join("")}
      ${hay48 ? `<button type="button" class="chip" aria-pressed="false" data-plan48="1">Hasta 48 cuotas</button>` : ""}
    </div>
    <p class="resultado" id="resultado">${datos.conteo.libre} lotes disponibles</p>
    <p class="panel-titulo">Lugares</p>
    <div class="lugares" role="group" aria-label="Lugares del proyecto">
      ${datos.lugares.map((g, i) => `<button type="button" class="lugar-boton" data-lugar="${i}">${g.nombre}</button>`).join("")}
    </div>`;
  const activos = new Set<string>();
  let solo48 = false;
  let tope = hasta;
  function aplicarFiltros(): void {
    const n = mapa.filtrar((l) =>
      (activos.size === 0 || (l.tipo !== undefined && activos.has(l.tipo))) &&
      (!solo48 || !!l.planes?.some((p) => p[0] === 48)) && (l.precio === undefined || l.precio <= tope));
    const filtrando = activos.size > 0 || solo48 || tope < hasta;
    $("resultado").textContent = `${n} ${n === 1 ? "lote disponible" : "lotes disponibles"}${filtrando ? " con tu filtro" : ""}`;
    $("resumen-movil").textContent = `${n} disponibles`;
  }
  $("filtros").addEventListener("click", (e) => {
    const g = (e.target as HTMLElement).closest<HTMLButtonElement>(".lugar-boton");
    const lugar = g ? datos.lugares[Number(g.dataset.lugar)] : undefined;
    if (lugar) {
      app.classList.remove("filtros-abiertos");
      boton3d.setAttribute("aria-pressed", "true");
      void mapa.volarA(lugar.c, lugar.nombre.startsWith("Pórtico"));
      return;
    }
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
    const hallados = idsDeBusqueda(buscar.value).map((id) => datos.lotes.find((x) => x.id === id)).filter((x): x is Lote => !!x);
    const [l] = hallados;
    buscar.setCustomValidity(
      hallados.length > 1 ? `¿${hallados.map(nombreLote).join(" o ")}? Escríbelo con un espacio: "${hallados.map((x) => `${x.mz} ${x.lote}`).join('" o "')}".`
      : l ? "" : "No encontramos ese lote en el plano. Prueba así: Mz Z lote 7");
    buscar.reportValidity();
    if (l && hallados.length === 1) abrir(l);
  });

  // --- controles del mapa ---
  $("zoom-mas").addEventListener("click", () => mapa.zoom(1.5));
  $("zoom-menos").addEventListener("click", () => mapa.zoom(1 / 1.5));
  $("zoom-todo").addEventListener("click", () => mapa.encuadrar());
  boton3d.addEventListener("click", () => {
    const on = boton3d.getAttribute("aria-pressed") !== "true";
    boton3d.setAttribute("aria-pressed", String(on));
    mapa.detenerRecorrido();
    void mapa.modo3d(on).then(() => { if (mapa.lejos) mapa.encuadrar(); });
  });
  // Recorrido: funciona igual con el 3D prendido o apagado (lo prende); tocarlo de nuevo lo detiene
  const botonRecorrido = $<HTMLButtonElement>("recorrido");
  mapa.alCambiarRecorrido = (activo) => {
    botonRecorrido.setAttribute("aria-pressed", String(activo));
    botonRecorrido.textContent = activo ? "■ Detener" : "▶ Recorrido";
  };
  botonRecorrido.addEventListener("click", () => {
    if (mapa.enRecorrido) {
      mapa.detenerRecorrido();
      if (mapa.lejos) mapa.encuadrar();   // detenido sobre el puerto: de vuelta al proyecto
      return;
    }
    quitarPortada();
    app.classList.remove("filtros-abiertos");
    boton3d.setAttribute("aria-pressed", "true");
    void mapa.recorrido();
  });
  const botonSatelite = $<HTMLButtonElement>("ver-satelite");
  botonSatelite.addEventListener("click", () => {
    const on = botonSatelite.getAttribute("aria-pressed") !== "true";
    botonSatelite.setAttribute("aria-pressed", String(on));
    mapa.sateliteVisible(on);
  });

  // --- enlace directo (#lote=F-3) o portada con el dron virtual ---
  // enlace directo: /#lote=F-3, o /lote/F-3/ si el sitio sirvió la página principal en esa dirección
  const porRuta = location.pathname.match(/^\/lote\/([A-Z0-9]+-\d+)\/?$/i)?.[1];
  if (porRuta) history.replaceState(null, "", `/#lote=${porRuta.toUpperCase()}`);
  const inicial = (porRuta ?? location.hash.match(/lote=([A-Z0-9]+-\d+)/i)?.[1])?.toUpperCase();
  const l = inicial ? datos.lotes.find((x) => x.id === inicial) : undefined;
  if (l) abrir(l);
  else void mapa.orbitar();
}

iniciar().catch(() => {
  $("aviso").textContent = "No pudimos cargar el mapa. Recarga la página o escríbenos por WhatsApp.";
});
