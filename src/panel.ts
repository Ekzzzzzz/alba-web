import { enlaceWhatsapp, fechaCorta, soles } from "./formato";
import type { Datos, Lote, Sitio } from "./tipos";

const NOMBRE_ESTADO = { libre: "Disponible", separado: "Separado", vendido: "Vendido" } as const;

function boton(texto: string, href: string | null, clase: string, nuevo = true): string {
  if (!href) return `<span class="boton ${clase} desactivado" title="Falta el número de WhatsApp en config/sitio.json">${texto}</span>`;
  return `<a class="boton ${clase}" href="${href}"${nuevo ? ' target="_blank" rel="noopener"' : ""}>${texto}</a>`;
}

/** El detalle del lote: precio de mostrador, plan de cuotas y los botones para agendar la visita */
export function htmlPanel(l: Lote, datos: Datos, sitio: Sitio): string {
  const fecha = fechaCorta(datos.plano_fecha);
  const nombre = `Mz ${l.mz} · Lote ${l.lote}`;
  const cab = `
    <button type="button" class="cerrar" aria-label="Cerrar">×</button>
    <p class="estado ${l.estado}">${NOMBRE_ESTADO[l.estado]}</p>
    <h3>${nombre}</h3>`;
  if (l.estado !== "libre") {
    const msg = `Hola, vi en la web que el lote ${l.id} de Las Palmeras está ${l.estado}. ¿Qué lotes parecidos tienen libres?`;
    return `${cab}
      <p>${l.estado === "vendido" ? "Este lote ya se vendió." : "Este lote ya está separado por otra persona."}
      ${l.zona ? `Mira los lotes verdes de la zona ${l.zona}: están cerca.` : ""}</p>
      <div class="botones">${boton("Pedir uno parecido por WhatsApp", enlaceWhatsapp(sitio, msg), "boton-principal")}</div>
      <p class="pequeno">Según el plano del ${fecha}.</p>`;
  }
  const p = sitio.plan48;
  const cuotas = l.plan48
    ? `<div class="opcion">
         <p class="opcion-titulo">En cuotas</p>
         <p class="cifra">${soles(p.cuota)} <span>al mes</span></p>
         <p>Inicial ${soles(p.inicial)} y ${p.cuotas} cuotas de ${soles(p.cuota)}. Total ${soles(p.total)}.</p>
       </div>`
    : `<div class="opcion">
         <p class="opcion-titulo">¿Prefieres en cuotas?</p>
         <p>Te armamos un plan a tu medida por WhatsApp.</p>
       </div>`;
  const visita = `Hola, vi en la web el lote ${l.id} de Las Palmeras (${l.tipo ?? "lote"}, ${l.m2 ?? 120} m²). Quiero agendar una visita.`;
  const plan = `Hola, me interesa el lote ${l.id} de Las Palmeras. ¿Qué planes en cuotas tienen?`;
  const compartir = `${location.origin}${location.pathname}#lote=${l.id}`;
  return `${cab}
    <div class="opciones">
      ${l.precio ? `<div class="opcion">
        <p class="opcion-titulo">Al contado</p>
        <p class="cifra">${soles(l.precio)}</p>
      </div>` : ""}
      ${cuotas}
    </div>
    <div class="botones">
      ${boton("📅 Agendar visita a este lote", enlaceWhatsapp(sitio, visita), "boton-principal")}
    </div>
    <p class="separa">Lo separas con ${soles(sitio.separacion)} el día de la visita.</p>
    <ul class="datos">
      ${l.m2 ? `<li><span>Área</span><b>${l.m2} m²</b></li>` : ""}
      ${l.tipo ? `<li><span>Tipo</span><b>${l.tipo}</b></li>` : ""}
      ${l.zona ? `<li><span>Zona</span><b>${l.zona}</b></li>` : ""}
      ${l.ubicacion ? `<li><span>Frente a</span><b>${l.ubicacion}</b></li>` : ""}
    </ul>
    <div class="botones">
      ${boton("💬 Consultar cuotas", enlaceWhatsapp(sitio, plan), "boton-secundario")}
      <button type="button" class="boton boton-claro js-compartir" data-url="${compartir}" data-titulo="${nombre} · Las Palmeras de Huaral">🔗 Compartir</button>
      <a class="boton boton-claro" href="${sitio.mapsUrl}" target="_blank" rel="noopener">📍 Cómo llegar</a>
    </div>
    <p class="pequeno">Según el plano del ${fecha}; la disponibilidad se confirma al separar. Precios sujetos a disponibilidad.</p>`;
}
