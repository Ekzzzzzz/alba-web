import { enlaceWhatsapp, fechaCorta, soles } from "./formato";
import type { Datos, Lote, Sitio } from "./tipos";

const NOMBRE_ESTADO = { libre: "Disponible", separado: "No disponible", vendido: "No disponible" } as const;

export function nombreLote(l: Lote): string {
  return l.lote ? `Mz ${l.mz} · Lote ${l.lote}` : `Mz ${l.mz} · lote por confirmar`;
}

function medidas(l: Lote): string {
  if (!l.frente || !l.fondo) return "";
  const n = (v: number) => (Number.isInteger(v) ? String(v) : v.toFixed(2).replace(/0$/, ""));
  return `${n(l.frente)} × ${n(l.fondo)} m${l.medidas_exactas ? "" : " aprox."}`;
}

function boton(texto: string, href: string | null, clase: string): string {
  if (!href) return `<span class="boton ${clase} desactivado" title="Falta el número de WhatsApp en config/sitio.json">${texto}</span>`;
  return `<a class="boton ${clase}" href="${href}" target="_blank" rel="noopener">${texto}</a>`;
}

/** La tarjeta del lote (como en el video de Las Lagunas): precio, contado o cuotas, desglose y acciones */
export function htmlPanel(l: Lote, datos: Datos, sitio: Sitio, modo: "contado" | "cuotas" = "contado"): string {
  const fecha = fechaCorta(datos.plano_fecha);
  const nombre = nombreLote(l);
  const cab = `
    <button type="button" class="cerrar" aria-label="Cerrar">×</button>
    <div class="tarjeta-cabeza">
      <h3>${nombre}</h3>
      <span class="estado ${l.estado}">${NOMBRE_ESTADO[l.estado]}</span>
    </div>
    ${l.zona ? `<p class="lugar-lote">📍 Zona ${l.zona}${l.ubicacion ? ` · frente a ${l.ubicacion}` : ""}</p>` : ""}`;
  if (l.estado !== "libre") {
    const msg = `Hola, vi en la web Las Palmeras de Huaral (${nombreLote(l)}, no disponible). ¿Qué lotes parecidos tienen libres?`;
    return `${cab}
      <p class="texto-estado">Este lote ya no está disponible. Mira los lotes verdes cercanos o pídenos uno parecido.</p>
      <div class="botones">${boton("💬 Pedir uno parecido", enlaceWhatsapp(sitio, msg), "boton-principal")}</div>
      <p class="pequeno">Según el plano del ${fecha}.</p>`;
  }
  const p = sitio.plan48;
  const porM2 = l.precio && l.m2 ? l.precio / l.m2 : null;
  const visita = `Hola, vi en la web Las Palmeras de Huaral: ${nombreLote(l)} (${medidas(l) || `${l.m2 ?? 120} m²`}). Quiero agendar una visita para verlo.`;
  const plan = `Hola, me interesa ${nombreLote(l)} de Las Palmeras de Huaral. ¿Cuál es su precio y qué planes en cuotas tienen?`;
  const compartir = `${location.origin}${location.pathname}#lote=${l.id}`;
  const desglose = modo === "cuotas" && l.plan48
    ? `<ul class="desglose">
         <li><span>Separación (en la visita)</span><b>${soles(sitio.separacion)}</b></li>
         <li><span>Inicial</span><b>${soles(p.inicial)}</b></li>
         <li><span>${p.cuotas} cuotas mensuales</span><b>${soles(p.cuota)}</b></li>
         <li class="total"><span>Total</span><b>${soles(p.total)}</b></li>
       </ul>`
    : modo === "cuotas"
      ? `<p class="texto-estado">Para este lote te armamos un plan en cuotas a tu medida. Escríbenos y te lo enviamos.</p>
         <div class="botones">${boton("💬 Pedir mi plan en cuotas", enlaceWhatsapp(sitio, plan), "boton-secundario")}</div>`
      : `<ul class="desglose">
           <li><span>Separación (en la visita)</span><b>${soles(sitio.separacion)}</b></li>
           <li class="total"><span>Precio al contado</span><b>${l.precio ? soles(l.precio) : "Consultar"}</b></li>
         </ul>
         ${l.precio ? "" : `<div class="botones">${boton("💬 Pedir precio de este lote", enlaceWhatsapp(sitio, plan), "boton-secundario")}</div>`}`;
  return `${cab}
    <div class="cifras-lote">
      <div><span>Área</span><b>${Math.round(l.m2 ?? 120)} m²</b></div>
      <div><span>Medidas</span><b>${medidas(l) || "—"}</b></div>
      ${porM2 ? `<div><span>Precio por m²</span><b>${soles(porM2)}</b></div>` : `<div><span>Tipo</span><b>${l.tipo ?? "Lote"}</b></div>`}
    </div>
    <p class="precio-grande">${modo === "cuotas" && l.plan48 ? `${soles(p.cuota)}<small> al mes</small>` : l.precio ? soles(l.precio) : `<small>Precio a consultar</small>`}</p>
    <div class="pestanas" role="tablist">
      <button type="button" role="tab" class="pestana" data-modo="contado" aria-selected="${modo === "contado"}">Al contado</button>
      <button type="button" role="tab" class="pestana" data-modo="cuotas" aria-selected="${modo === "cuotas"}">En cuotas</button>
    </div>
    ${desglose}
    <div class="botones">
      ${boton("📅 Agendar visita al terreno", enlaceWhatsapp(sitio, visita), "boton-principal")}
      <button type="button" class="boton boton-oscuro js-cotizar" data-id="${l.id}" data-modo="${modo}">📄 Crear cotización</button>
    </div>
    <div class="enlaces">
      <button type="button" class="enlace js-compartir" data-url="${compartir}" data-titulo="${nombre} · Las Palmeras de Huaral">🔗 Compartir</button>
      <a class="enlace" href="${sitio.mapsUrl}" target="_blank" rel="noopener">🧭 Cómo llegar</a>
    </div>
    <p class="pequeno">Según el plano del ${fecha}; la disponibilidad se confirma al separar. Precios sujetos a disponibilidad.</p>`;
}

/** Cotización imprimible (el navegador la guarda como PDF). Nunca usa el precio de lista: solo el de mostrador. */
export function abrirCotizacion(l: Lote, datos: Datos, sitio: Sitio, modo: string): void {
  const hoy = new Date().toLocaleDateString("es-PE", { day: "numeric", month: "long", year: "numeric" });
  const p = sitio.plan48;
  const filas = [
    ["Lote", nombreLote(l)], ["Área", `${Math.round(l.m2 ?? 120)} m²`], ["Medidas (frente × fondo)", medidas(l) || "—"], ["Tipo", l.tipo ?? "—"],
    ["Zona", l.zona || "—"], ["Precio al contado", l.precio ? soles(l.precio) : "Consultar"],
    ...(modo === "cuotas" && l.plan48 ? [["Plan en cuotas", `Inicial ${soles(p.inicial)} + ${p.cuotas} cuotas de ${soles(p.cuota)} (total ${soles(p.total)})`]] : []),
    ["Separación", `${soles(sitio.separacion)} el día de la visita`],
  ];
  const w = window.open("", "_blank");
  if (!w) return;
  w.document.write(`<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Cotización ${l.id} · Las Palmeras de Huaral</title>
  <style>body{font-family:system-ui,sans-serif;color:#1d2626;max-width:720px;margin:40px auto;padding:0 24px}
  header{display:flex;justify-content:space-between;align-items:center;border-bottom:3px solid #2ba534;padding-bottom:12px}
  h1{font-size:22px;margin:24px 0 4px}table{width:100%;border-collapse:collapse;margin:16px 0}
  td{padding:10px 8px;border-bottom:1px solid #e3e8e6}td:first-child{color:#5b6b6a;width:40%}
  .nota{background:#f6f7f4;border-radius:10px;padding:12px 14px;font-size:14px}small{color:#5b6b6a}
  @media print{button{display:none}}</style></head><body>
  <header><img src="${location.origin}/marca/alba.png" alt="Alba Inversiones" height="64"><small>${hoy}</small></header>
  <h1>Cotización · Las Palmeras de Huaral</h1><small>Antigua Panamericana Norte Km 6.5, Huaral · Proyecto de Urbanikawsay</small>
  <table>${filas.map(([k, v]) => `<tr><td>${k}</td><td><b>${v}</b></td></tr>`).join("")}</table>
  <p class="nota">Esta cotización es válida hasta que el lote se reserve o se venda. Ofelia confirma la disponibilidad con la empresa antes de separar.
  Disponibilidad según el plano del ${fechaCorta(datos.plano_fecha)}.</p>
  <p><small>Alba Inversiones · asesoría inmobiliaria${sitio.whatsapp ? ` · WhatsApp +${sitio.whatsapp}` : ""}</small></p>
  <button onclick="print()">Guardar como PDF</button></body></html>`);
  w.document.close();
}
