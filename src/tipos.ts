export type Estado = "libre" | "no-disponible";

/** Plan en cuotas de mostrador: [meses, inicial, cuota, total] */
export type Plan = [number, number, number, number];

export interface Lote {
  id: string;
  mz: string;
  lote: string;
  estado: Estado;
  m2: number;
  frente?: number;
  fondo?: number;
  tipo?: string;
  ubicacion?: string;
  /** Precio al contado de MOSTRADOR (el único que se publica) */
  precio?: number;
  planes?: Plan[];
  /** Centro [lon, lat] */
  c: [number, number];
  /** Polígono [lon, lat] (sin repetir el primer punto) */
  poly: [number, number][];
}

export interface Lugar {
  nombre: string;
  c: [number, number];
}

export interface Datos {
  plano_fecha: string;
  generado: string;
  /** rumbo del "arriba" del plano, centro (el óvalo) y las 4 esquinas del proyecto en el sentido del plano */
  geo: { rumbo: number; centro: [number, number]; caja: [number, number][] };
  conteo: Record<Estado, number>;
  lugares: Lugar[];
  lotes: Lote[];
}

export interface Sitio {
  whatsapp: string;
  mapsUrl: string;
  separacion: number;
  vanPrecio: number;
}
