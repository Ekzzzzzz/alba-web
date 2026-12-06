/**
 * Palmeras, árboles, postes de luz y el pórtico, armados con prismas (fill-extrusion de MapLibre).
 * Se construyen en el navegador a partir de puntos: así el archivo que se descarga pesa poco y no hace falta
 * cargar modelos 3D. Desde arriba se ven como en un plano (estrellas verdes, círculos); inclinado, con volumen.
 */
type Pt = [number, number];
type Props = { base: number; alto: number; color: string };

const R = 6378137;

/** Mueve un punto [lon, lat] dx metros al este y dy al norte */
function mover([lon, lat]: Pt, dx: number, dy: number): Pt {
  return [lon + ((dx / (R * Math.cos((lat * Math.PI) / 180))) * 180) / Math.PI, lat + ((dy / R) * 180) / Math.PI];
}

/** Polígono regular (o estrella si radio2 se da) alrededor de c, cerrado */
function figura(c: Pt, n: number, radio: number, giro = 0, radio2?: number): Pt[] {
  const pts: Pt[] = [];
  const total = radio2 ? n * 2 : n;
  for (let k = 0; k < total; k++) {
    const a = giro + (2 * Math.PI * k) / total;
    const r = radio2 && k % 2 ? radio2 : radio;
    pts.push(mover(c, r * Math.cos(a), r * Math.sin(a)));
  }
  pts.push(pts[0]!);
  return pts;
}

/** Número pseudoaleatorio estable (0–1) a partir de un entero: cada palmera sale siempre igual */
function azar(i: number): number {
  const x = Math.sin(i * 12.9898 + 78.233) * 43758.5453;
  return x - Math.floor(x);
}

const VERDES = ["#3f8f3a", "#4c9a3f", "#35803a", "#5aa646"];

export function objetos3d(maqueta: GeoJSON.FeatureCollection): GeoJSON.FeatureCollection {
  const F: GeoJSON.Feature[] = [];
  const add = (anillo: Pt[], p: Props) => F.push({ type: "Feature", properties: p, geometry: { type: "Polygon", coordinates: [anillo] } });
  let i = 0;
  for (const f of maqueta.features) {
    const capa = f.properties?.capa as string | undefined;
    i++;
    if (capa === "portico") {
      add((f.geometry as GeoJSON.Polygon).coordinates[0] as Pt[], f.properties as Props);
      continue;
    }
    if (f.geometry.type !== "Point") continue;
    const c = f.geometry.coordinates as Pt;
    const z = azar(i);
    if (capa === "palmera") {
      // tronco delgado y una copa en estrella (las hojas), en dos capas giradas
      const grande = !!f.properties?.grande;
      const h = grande ? 7 + z * 2 : 3.6 + z * 1.4;
      const r = grande ? 3.3 : 2.1 + z * 0.4;
      add(figura(c, 6, grande ? 0.3 : 0.2), { base: 0, alto: h, color: "#8a6a48" });
      add(figura(c, 7, r, z * 6, r * 0.28), { base: h - 0.35, alto: h + 0.15, color: VERDES[i % 4]! });
      add(figura(c, 7, r * 0.75, z * 6 + 0.45, r * 0.22), { base: h, alto: h + 0.6, color: VERDES[(i + 1) % 4]! });
    } else if (capa === "arbol") {
      // tronco y copa redondeada (dos discos), más chicos en las veredas (árboles recién sembrados)
      const k = f.properties?.tipo === "vereda" ? 0.55 : 0.85 + z * 0.35;
      add(figura(c, 6, 0.18 * k), { base: 0, alto: 1.7 * k, color: "#7a5b3e" });
      add(figura(c, 10, 2.1 * k, z), { base: 1.5 * k, alto: 3.6 * k, color: VERDES[i % 4]! });
      add(figura(c, 10, 1.4 * k, z), { base: 3.6 * k, alto: 4.5 * k, color: VERDES[(i + 2) % 4]! });
    } else if (capa === "poste") {
      add(figura(c, 4, 0.13, Math.PI / 4), { base: 0, alto: 8.5, color: "#8e969b" });
      add(figura(c, 8, 0.38), { base: 8.3, alto: 8.6, color: "#eef2f0" });
    }
  }
  return { type: "FeatureCollection", features: F };
}
