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
}

export interface Datos {
  plano_fecha: string;
  generado: string;
  imagen: { archivo: string; ancho: number; alto: number };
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
