import type { Datos, Lote } from "./tipos";

const SVG = "http://www.w3.org/2000/svg";

/**
 * Plano con los lotes dibujados encima. Se mueve con el dedo o el mouse, se acerca con pellizco,
 * rueda o botones. Las cajas de los lotes están en píxeles de la imagen del plano.
 */
export class Mapa {
  private escala = 1;
  private x = 0;
  private y = 0;
  private minimo = 1;
  private punteros = new Map<number, { x: number; y: number }>();
  private distanciaInicial = 0;
  private escalaInicial = 1;
  private movido = false;
  private rects = new Map<string, SVGRectElement>();

  constructor(
    private lienzo: HTMLElement,
    private capa: HTMLElement,
    private datos: Datos,
    private alTocar: (lote: Lote) => void,
  ) {
    const { ancho, alto, archivo } = datos.imagen;
    capa.style.width = `${ancho}px`;
    capa.style.height = `${alto}px`;

    const img = document.createElement("img");
    img.src = `/${archivo}`;
    img.alt = "Plano de Las Palmeras de Huaral";
    img.width = ancho;
    img.height = alto;
    img.draggable = false;
    capa.append(img);

    const svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("viewBox", `0 0 ${ancho} ${alto}`);
    svg.setAttribute("width", String(ancho));
    svg.setAttribute("height", String(alto));
    for (const l of datos.lotes) {
      const r = document.createElementNS(SVG, "rect");
      const [x, y, w, h] = l.caja;
      r.setAttribute("x", String(x + 1));
      r.setAttribute("y", String(y + 1));
      r.setAttribute("width", String(Math.max(w - 2, 1)));
      r.setAttribute("height", String(Math.max(h - 2, 1)));
      r.setAttribute("rx", "3");
      r.classList.add("lote", l.estado);
      r.dataset.id = l.id;
      const t = document.createElementNS(SVG, "title");
      t.textContent = l.precio ? `Mz ${l.mz} · Lote ${l.lote} · ${l.estado}` : `Mz ${l.mz} · Lote ${l.lote} · ${l.estado}`;
      r.append(t);
      svg.append(r);
      this.rects.set(l.id, r);
    }
    capa.append(svg);

    svg.addEventListener("click", (e) => {
      if (this.movido) return;
      const id = (e.target as Element).getAttribute("data-id");
      const lote = id ? datos.lotes.find((l) => l.id === id) : undefined;
      if (lote) this.alTocar(lote);
    });

    lienzo.addEventListener("pointerdown", (e) => this.bajar(e));
    lienzo.addEventListener("pointermove", (e) => this.mover(e));
    lienzo.addEventListener("pointerup", (e) => this.soltar(e));
    lienzo.addEventListener("pointercancel", (e) => this.soltar(e));
    lienzo.addEventListener("wheel", (e) => {
      e.preventDefault();
      const r = lienzo.getBoundingClientRect();
      this.zoom(e.deltaY < 0 ? 1.2 : 1 / 1.2, e.clientX - r.left, e.clientY - r.top);
    }, { passive: false });
    lienzo.addEventListener("dblclick", (e) => {
      const r = lienzo.getBoundingClientRect();
      this.zoom(1.8, e.clientX - r.left, e.clientY - r.top);
    });
    window.addEventListener("resize", () => this.encuadrar());
    this.encuadrar(true);
  }

  /**
   * Todo el plano a la vista. En pantallas verticales (celular) el plano horizontal quedaría como una
   * franja con lotes diminutos: al cargar, se acerca hasta llenar el alto (el botón ⤢ muestra todo).
   */
  encuadrar(llenarAlto = false): void {
    const { ancho, alto } = this.datos.imagen;
    const w = this.lienzo.clientWidth;
    const h = this.lienzo.clientHeight;
    this.minimo = Math.min(w / ancho, h / alto);
    this.escala = llenarAlto && w < h ? Math.min(h / alto, this.minimo * 10) : this.minimo;
    this.x = (w - ancho * this.escala) / 2;
    this.y = (h - alto * this.escala) / 2;
    this.aplicar();
  }

  /** factor > 1 acerca; (cx, cy) es el punto del lienzo que queda fijo */
  zoom(factor: number, cx = this.lienzo.clientWidth / 2, cy = this.lienzo.clientHeight / 2): void {
    const nueva = Math.min(Math.max(this.escala * factor, this.minimo), this.minimo * 10);
    const f = nueva / this.escala;
    this.x = cx - (cx - this.x) * f;
    this.y = cy - (cy - this.y) * f;
    this.escala = nueva;
    this.aplicar();
  }

  /** Centra un lote y lo acerca */
  irA(id: string): void {
    const lote = this.datos.lotes.find((l) => l.id === id);
    if (!lote) return;
    const [x, y, w, h] = lote.caja;
    const objetivo = Math.min(Math.max((this.lienzo.clientWidth * 0.18) / w, this.minimo), this.minimo * 10);
    this.escala = objetivo;
    this.x = this.lienzo.clientWidth / 2 - (x + w / 2) * objetivo;
    this.y = this.lienzo.clientHeight / 2 - (y + h / 2) * objetivo;
    this.aplicar();
  }

  marcar(id: string | null): void {
    for (const [k, r] of this.rects) r.classList.toggle("elegido", k === id);
  }

  /** Apaga los lotes libres que no cumplen el filtro */
  filtrar(cumple: (l: Lote) => boolean): number {
    let n = 0;
    for (const l of this.datos.lotes) {
      const ok = l.estado === "libre" && cumple(l);
      if (ok) n++;
      this.rects.get(l.id)?.classList.toggle("apagado", l.estado === "libre" && !ok);
    }
    return n;
  }

  private aplicar(): void {
    const { ancho, alto } = this.datos.imagen;
    const w = this.lienzo.clientWidth;
    const h = this.lienzo.clientHeight;
    const aw = ancho * this.escala;
    const ah = alto * this.escala;
    // no dejar que el plano se vaya fuera de la vista
    this.x = aw <= w ? (w - aw) / 2 : Math.min(0, Math.max(w - aw, this.x));
    this.y = ah <= h ? (h - ah) / 2 : Math.min(0, Math.max(h - ah, this.y));
    this.capa.style.transform = `translate(${this.x}px, ${this.y}px) scale(${this.escala})`;
    this.lienzo.classList.toggle("acercado", this.escala > this.minimo * 1.05);
  }

  private bajar(e: PointerEvent): void {
    this.lienzo.setPointerCapture(e.pointerId);
    this.punteros.set(e.pointerId, { x: e.clientX, y: e.clientY });
    this.movido = false;
    if (this.punteros.size === 2) {
      const [a, b] = [...this.punteros.values()];
      this.distanciaInicial = Math.hypot(a.x - b.x, a.y - b.y);
      this.escalaInicial = this.escala;
    }
  }

  private mover(e: PointerEvent): void {
    const antes = this.punteros.get(e.pointerId);
    if (!antes) return;
    const ahora = { x: e.clientX, y: e.clientY };
    if (Math.hypot(ahora.x - antes.x, ahora.y - antes.y) > 0) {
      if (this.punteros.size === 1) {
        if (Math.abs(ahora.x - antes.x) + Math.abs(ahora.y - antes.y) > 1) this.movido = true;
        this.x += ahora.x - antes.x;
        this.y += ahora.y - antes.y;
        this.punteros.set(e.pointerId, ahora);
        this.aplicar();
      } else if (this.punteros.size === 2) {
        this.punteros.set(e.pointerId, ahora);
        const [a, b] = [...this.punteros.values()];
        const d = Math.hypot(a.x - b.x, a.y - b.y);
        const r = this.lienzo.getBoundingClientRect();
        const cx = (a.x + b.x) / 2 - r.left;
        const cy = (a.y + b.y) / 2 - r.top;
        this.movido = true;
        this.zoom((this.escalaInicial * d) / this.distanciaInicial / this.escala, cx, cy);
      }
    }
  }

  private soltar(e: PointerEvent): void {
    this.punteros.delete(e.pointerId);
    // el "click" llega después del pointerup: se deja pasar solo si no hubo arrastre
    setTimeout(() => (this.movido = false), 0);
  }
}
