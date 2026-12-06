import { enlaceWhatsapp, fechaCorta, soles } from "./formato";
import type { Datos, Lote, Plan, Sitio } from "./tipos";

export type Modo = { tipo: "contado" } | { tipo: "cuotas"; meses: number };

/** Íconos de línea (SVG en el propio HTML: se ven igual en todos los equipos, a diferencia de los emojis) */
const ICONO = {
  visita: '<path d="M8 2v4M16 2v4M3 10h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z"/>',
  documento: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6M8 13h8M8 17h5"/>',
  compartir: '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/>',
  llegar: '<path d="m3 11 19-9-9 19-2-8Z"/>',
  chat: '<path d="M21 11.5a8.4 8.4 0 0 1-12.3 7.4L3 21l2.1-5.6A8.4 8.4 0 1 1 21 11.5Z"/>',
  lugar: '<path d="M12 22s7-6.2 7-12a7 7 0 1 0-14 0c0 5.8 7 12 7 12Z"/><circle cx="12" cy="10" r="2.5"/>',
};
export function icono(nombre: keyof typeof ICONO): string {
  return `<svg class="icono-svg" viewBox="0 0 24 24" aria-hidden="true">${ICONO[nombre]}</svg>`;
}

export function nombreLote(l: Lote): string {
  return `Mz ${l.mz} · Lote ${l.lote}`;
}

/** Enlace propio del lote: en WhatsApp se ve como una tarjeta con el plano y el lote resaltado (ver vite.config.ts) */
export function enlaceLote(l: Lote): string {
  return `${location.origin}/lote/${l.id}/`;
}

function n(v: number): string {
  return Number.isInteger(v) ? String(v) : v.toFixed(2).replace(/0$/, "");
}

export function medidas(l: Lote): string {
  return l.frente && l.fondo ? `${n(l.frente)} × ${n(l.fondo)} m` : "Irregular";
}

function boton(contenido: string, href: string | null, clase: string): string {
  if (!href) return `<span class="boton ${clase} desactivado">${contenido}</span>`;
  return `<a class="boton ${clase}" href="${href}" target="_blank" rel="noopener">${contenido}</a>`;
}

function planDe(l: Lote, meses: number): Plan | undefined {
  return l.planes?.find((p) => p[0] === meses);
}

/** El plan más largo: la cuota más baja, la que se muestra primero al elegir "En cuotas" */
export function planMasLargo(l: Lote): number | undefined {
  return l.planes?.length ? Math.max(...l.planes.map((p) => p[0])) : undefined;
}

/** La tarjeta del lote (como en el video de Las Lagunas): precio, contado o cuotas, desglose y acciones */
export function htmlPanel(l: Lote, datos: Datos, sitio: Sitio, modo: Modo = { tipo: "contado" }): string {
  const fecha = fechaCorta(datos.plano_fecha);
  const nombre = nombreLote(l);
  const libre = l.estado === "libre";
  const cab = `
    <button type="button" class="cerrar" aria-label="Cerrar">×</button>
    <div class="tarjeta-cabeza">
      <h3>${nombre}</h3>
      <span class="estado ${libre ? "libre" : "ocupado"}">${libre ? "Disponible" : "No disponible"}</span>
    </div>
    ${l.ubicacion && l.tipo !== "Calle" ? `<p class="lugar-lote">${icono("lugar")}${l.ubicacion}</p>` : ""}
    <div class="cifras-lote">
      <div><span>Área</span><b>${n(l.m2)} m²</b></div>
      <div><span>Frente × fondo</span><b${medidas(l).length > 12 ? ' class="largo"' : ""}>${medidas(l)}</b></div>
      ${libre && l.precio ? `<div><span>Precio por m²</span><b>${soles(l.precio / l.m2)}</b></div>` : `<div><span>Tipo</span><b>${l.tipo ?? "Lote"}</b></div>`}
    </div>`;
  if (!libre) {
    const msg = `Hola, vi en la web Las Palmeras de Huaral el ${nombre} (${n(l.m2)} m², no disponible). ¿Qué lotes parecidos tienen disponibles?`;
    return `${cab}
      <p class="texto-estado">Este lote ya tiene dueño. Te ayudamos a encontrar uno parecido: los lotes en verde están disponibles.</p>
      <div class="botones">${boton(`${icono("chat")}Pedir un lote parecido`, enlaceWhatsapp(sitio, msg), "boton-principal")}</div>
      <p class="pequeno">Según el plano del ${fecha}.</p>`;
  }
  const plan = modo.tipo === "cuotas" ? planDe(l, modo.meses) : undefined;
  const compartir = enlaceLote(l);
  // el mensaje va ordenado y con el enlace al final: WhatsApp lo convierte en la tarjeta del lote
  const ficha = `${nombre} · ${n(l.m2)} m²${l.frente && l.fondo ? ` (${medidas(l)})` : ""}`;
  const condicion = plan ? `Inicial de ${soles(plan[1])} + ${plan[0]} cuotas de ${soles(plan[2])}` : l.precio ? `${soles(l.precio)} al contado` : "";
  const visita = `Hola, quiero agendar una visita a Las Palmeras de Huaral para conocer este lote:\n\n${ficha}${condicion ? `\n${condicion}` : ""}\n\n${compartir}`;
  const consulta = `Hola, me interesa este lote de Las Palmeras de Huaral. ¿Cuál es su precio y qué planes en cuotas tienen?\n\n${ficha}\n\n${compartir}`;
  let precio: string;
  let desglose: string;
  if (!l.precio) {
    precio = `<small>Precio a consultar</small>`;
    desglose = `<div class="botones">${boton(`${icono("chat")}Pedir el precio de este lote`, enlaceWhatsapp(sitio, consulta), "boton-secundario")}</div>`;
  } else if (plan) {
    const [meses, inicial, cuota, total] = plan;
    precio = `${soles(cuota)}<small> al mes · ${meses} cuotas</small>`;
    desglose = `
      <div class="planes" role="group" aria-label="Plazo">
        ${(l.planes ?? []).map(([m]) => `<button type="button" class="plan" data-meses="${m}" aria-pressed="${m === meses}">${m} meses</button>`).join("")}
      </div>
      <ul class="desglose">
        <li><span>Separación (en la visita)</span><b>${soles(sitio.separacion)}</b></li>
        <li><span>Inicial</span><b>${soles(inicial)}</b></li>
        <li><span>${meses} cuotas mensuales</span><b>${soles(cuota)}</b></li>
        <li class="total"><span>Total</span><b>${soles(total)}</b></li>
      </ul>
      <p class="pequeno">Cuotas redondeadas al sol.</p>`;
  } else {
    precio = soles(l.precio);
    desglose = `
      <ul class="desglose">
        <li><span>Separación (en la visita)</span><b>${soles(sitio.separacion)}</b></li>
        <li class="total"><span>Precio al contado</span><b>${soles(l.precio)}</b></li>
      </ul>`;
  }
  const largo = planMasLargo(l);
  return `${cab}
    <p class="precio-grande">${precio}</p>
    ${l.precio && largo ? `<div class="pestanas" role="tablist">
      <button type="button" role="tab" class="pestana" data-modo="contado" aria-selected="${modo.tipo === "contado"}">Al contado</button>
      <button type="button" role="tab" class="pestana" data-modo="cuotas" data-meses="${largo}" aria-selected="${modo.tipo === "cuotas"}">En cuotas</button>
    </div>` : ""}
    ${desglose}
    <div class="botones">
      ${boton(`${icono("visita")}Agendar visita al terreno`, enlaceWhatsapp(sitio, visita), "boton-principal")}
      ${l.precio ? `<button type="button" class="boton boton-oscuro js-cotizar">${icono("documento")}Crear cotización</button>` : ""}
    </div>
    <div class="enlaces">
      <button type="button" class="enlace js-compartir" data-url="${compartir}" data-titulo="${nombre} · Las Palmeras de Huaral">${icono("compartir")}Compartir</button>
      <a class="enlace" href="${sitio.mapsUrl}" target="_blank" rel="noopener">${icono("llegar")}Cómo llegar</a>
    </div>
    <p class="pequeno">Precio y disponibilidad según el plano del ${fecha}; se confirman al separar.</p>`;
}

/** "51963742904" → "+51 963 742 904" */
function telefono(numero: string): string {
  const d = numero.replace(/\D/g, "");
  return d.length === 11 && d.startsWith("51") ? `+51 ${d.slice(2, 5)} ${d.slice(5, 8)} ${d.slice(8)}` : `+${d}`;
}

function escapar(t: string): string {
  return t.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);
}

/** Cotización imprimible (el navegador la guarda como PDF). Solo usa el precio de mostrador. */
export function abrirCotizacion(l: Lote, datos: Datos, sitio: Sitio, modo: Modo): void {
  const hoy = new Date().toLocaleDateString("es-PE", { day: "numeric", month: "long", year: "numeric" });
  const plan = modo.tipo === "cuotas" ? planDe(l, modo.meses) : undefined;
  const filas: [string, string][] = [
    ["Lote", nombreLote(l)], ["Área", `${n(l.m2)} m²`], ["Frente × fondo", medidas(l)],
    ...(l.ubicacion ? [["Ubicación", l.ubicacion] as [string, string]] : []),
    ["Precio al contado", l.precio ? soles(l.precio) : "Consultar"],
    ...(plan ? [["Plan en cuotas", `Inicial ${soles(plan[1])} + ${plan[0]} cuotas de ${soles(plan[2])} (total ${soles(plan[3])})`] as [string, string]] : []),
    ["Separación", `${soles(sitio.separacion)} el día de la visita`],
  ];
  const w = window.open("", "_blank");
  if (!w) return;
  w.document.write(`<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Cotización ${escapar(l.id)} · Las Palmeras de Huaral</title>
  <style>body{font-family:system-ui,sans-serif;color:#1d2626;max-width:720px;margin:40px auto;padding:0 24px}
  header{display:flex;justify-content:space-between;align-items:center;border-bottom:3px solid #2ba534;padding-bottom:12px}
  h1{font-size:22px;margin:24px 0 4px}table{width:100%;border-collapse:collapse;margin:16px 0}
  td{padding:10px 8px;border-bottom:1px solid #e3e8e6}td:first-child{color:#5b6b6a;width:40%}
  .nota{background:#f6f7f4;border-radius:10px;padding:12px 14px;font-size:14px}small{color:#5b6b6a}
  .ficha{display:block;width:100%;height:auto;border-radius:12px;margin:18px 0 4px;border:1px solid #e3e8e6}
  @media print{.ficha{break-inside:avoid}}
  button{font:inherit;font-weight:700;padding:10px 18px;border-radius:10px;border:0;background:#0f2a29;color:#fff;cursor:pointer}
  @media print{button{display:none}}</style></head><body>
  <header><img src="${location.origin}/marca/alba.png" alt="Alba Inversiones" height="64"><small>${hoy}</small></header>
  <h1>Cotización · Las Palmeras de Huaral</h1><small>Antigua Panamericana Norte Km 6.5, Huaral · Proyecto de Urbanikawsay</small>
  <a href="${enlaceLote(l)}"><img class="ficha" src="${location.origin}/fichas/${encodeURIComponent(l.id)}.jpg" alt="Ubicación del ${escapar(nombreLote(l))} en el plano" onerror="this.remove()"></a>
  <table>${filas.map(([k, v]) => `<tr><td>${k}</td><td><b>${escapar(v)}</b></td></tr>`).join("")}</table>
  <p class="nota">Esta cotización es válida hasta que el lote se reserve o se venda. La disponibilidad se confirma con la empresa antes de separar.
  Precio y disponibilidad según el plano del ${fechaCorta(datos.plano_fecha)}.</p>
  <p><small>Alba Inversiones · asesoría inmobiliaria${sitio.whatsapp ? ` · WhatsApp ${escapar(telefono(sitio.whatsapp))}` : ""}</small></p>
  <button onclick="print()">Guardar como PDF</button></body></html>`);
  w.document.close();
}
