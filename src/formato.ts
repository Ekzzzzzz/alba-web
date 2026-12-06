import type { Sitio } from "./tipos";

const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "set", "oct", "nov", "dic"];

/** 28000 → "S/ 28 000", con espacios que no se cortan: el precio nunca se parte en dos líneas */
export function soles(n: number): string {
  return "S/\u00a0" + Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, "\u202f");
}

/** "2026-11-09" → "9-nov-2026" */
export function fechaCorta(iso: string): string {
  const [a, m, d] = iso.split("-").map(Number);
  return `${d}-${MESES[(m ?? 1) - 1]}-${a}`;
}

/** Lotes que puede querer decir una búsqueda: "mz z lote 7", "Z7", "z-7" → ["Z-7"].
 *  Sin separación es ambiguo cuando la manzana lleva número: "C21" → ["C-21", "C2-1"] (Mz C lote 21 o Mz C2 lote 1). */
export function idsDeBusqueda(texto: string): string[] {
  const t = texto
    .toUpperCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/MANZANA|MZ\.?|LOTE|LT\.?/g, " ")
    .trim();
  const separado = t.match(/^([A-Z]\d?)\s*[-\s]\s*(\d{1,3})$/);
  if (separado) return [`${separado[1]}-${Number(separado[2])}`];
  const junto = t.match(/^([A-Z])(\d{1,3})$/);
  if (!junto) return [];
  const [, mz, num] = junto as unknown as [string, string, string];
  const ids = [`${mz}-${Number(num)}`];
  if (num.length >= 2) ids.push(`${mz}${num[0]}-${Number(num.slice(1))}`);
  return ids;
}

/** Enlace de WhatsApp con el mensaje ya escrito, o null si falta el número en config/sitio.json */
export function enlaceWhatsapp(sitio: Sitio, mensaje: string): string | null {
  const numero = sitio.whatsapp.replace(/\D/g, "");
  if (numero.length < 9) return null;
  return `https://wa.me/${numero}?text=${encodeURIComponent(mensaje)}`;
}
