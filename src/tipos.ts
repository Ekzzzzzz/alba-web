export type Estado = "libre" | "separado" | "vendido";

export interface Lote {
  id: string;
  mz: string;
  lote: string;
  estado: Estado;
  zona: string;
  /** x, y, ancho, alto en píxeles de la imagen del plano */
  caja: [number, number, number, number];
  m2?: number;
  tipo?: string;
  ubicacion?: string;
  /** Precio al contado de mostrador (el único que se publica) */
  precio?: number;
  plan48?: boolean;
  frente?: number;
  fondo?: number;
  medidas_exactas?: boolean;
  /** Polígono del lote: 4 esquinas [lon, lat] */
  poly?: number[][];
  /** Centro del lote [lon, lat] */
  c?: number[];
}

export interface Datos {
  plano_fecha: string;
  generado: string;
  imagen: { archivo: string; ancho: number; alto: number };
  /** Plano georreferenciado: esquinas de la imagen [lon, lat], rumbo del "arriba" del plano y centro */
  geo: { plano: number[][]; rumbo: number; centro: number[] };
  conteo: Record<Estado, number>;
  lotes: Lote[];
}

export interface Sitio {
  whatsapp: string;
  mapsUrl: string;
  separacion: number;
  vanPrecio: number;
  plan48: { inicial: number; cuotas: number; cuota: number; total: number };
}
