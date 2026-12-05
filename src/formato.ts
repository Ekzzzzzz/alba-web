import type { Sitio } from "./tipos";

const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "set", "oct", "nov", "dic"];

/** 28000 → "S/ 28 000" (espacio fino como en el material de Alba) */
export function soles(n: number): string {
  return "S/ " + Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, " ");
}

/** "2026-11-09" → "9-nov-2026" */
export function fechaCorta(iso: string): string {
  const [a, m, d] = iso.split("-").map(Number);
  return `${d}-${MESES[(m ?? 1) - 1]}-${a}`;
}

/** Normaliza una búsqueda: "mz z lote 7", "Z7", "z-7" → "Z-7" */
export function idDeBusqueda(texto: string): string | null {
  const t = texto
    .toUpperCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/MANZANA|MZ\.?|LOTE|LT\.?/g, " ")
    .trim();
  const m = t.match(/^([A-Z]\d?)\s*[-\s]?\s*(\d{1,3})$/);
  return m ? `${m[1]}-${Number(m[2])}` : null;
}

/** Enlace de WhatsApp con el mensaje ya escrito, o null si falta el número en config/sitio.json */
export function enlaceWhatsapp(sitio: Sitio, mensaje: string): string | null {
  const numero = sitio.whatsapp.replace(/\D/g, "");
  if (numero.length < 9) return null;
  return `https://wa.me/${numero}?text=${encodeURIComponent(mensaje)}`;
}
