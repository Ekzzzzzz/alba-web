#!/usr/bin/env python3
"""Lee la lista de precios (Excel) de Las Palmeras, sin librerías externas (el .xlsx es un zip con XML).

Columnas (hoja 1ERA ETAPA): A empresa · B manzana (solo en la primera fila de cada una) · C lote · D ubicación ·
E m² · F precio por m² · G contado · y por plan: 12 meses H total, I inicial, J cuota; 24 K, L, M; 36 N, O, P; 48 Q, R, S.
Estos son precios de LISTA (el piso): nunca salen tal cual al navegador (ver generar_datos.py).
"""
import re, sys, zipfile
import xml.etree.ElementTree as ET

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
PLANES = {12: "HIJ", 24: "KLM", 36: "NOP", 48: "QRS"}


def _celdas(xlsx):
    """→ lista de filas {columna: valor} de la primera hoja."""
    z = zipfile.ZipFile(xlsx)
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            ss.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    hoja = wb.find("m:sheets", NS)[0]
    ruta = rels[hoja.get("{%s}id" % NS["r"])].lstrip("/")
    ruta = ruta if ruta.startswith("xl/") else "xl/" + ruta
    filas = []
    for row in ET.fromstring(z.read(ruta)).iter("{%s}row" % NS["m"]):
        f = {}
        for c in row.findall("m:c", NS):
            v, t = c.find("m:v", NS), c.get("t")
            if t == "s" and v is not None:
                val = ss[int(v.text)]
            elif t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter("{%s}t" % NS["m"]))
            else:
                val = v.text if v is not None else None
            if val not in (None, ""):
                f[re.match(r"[A-Z]+", c.get("r")).group()] = val.strip() if isinstance(val, str) else val
        if f:
            filas.append(f)
    return filas


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def leer_excel(xlsx):
    """→ [{emp, mz, lote, ubic, m2, contado, planes: {12: {total, inicial, cuota}, …}}] (precios de LISTA)."""
    salida, mz = [], None
    for f in _celdas(xlsx):
        emp = str(f.get("A", "")).upper()
        if emp not in ("NOVA", "URBANIA"):
            continue
        if f.get("B"):
            mz = str(f["B"]).strip().upper()
        lote = _num(f.get("C"))
        if not mz or lote is None:
            continue
        planes = {}
        for meses, (ct, ci, cc) in PLANES.items():
            total, inicial, cuota = _num(f.get(ct)), _num(f.get(ci)), _num(f.get(cc))
            if total and inicial is not None and cuota:
                planes[meses] = {"total": total, "inicial": inicial, "cuota": cuota}
        salida.append({"emp": emp, "mz": mz, "lote": int(lote), "ubic": str(f.get("D", "")).strip(),
                       "m2": _num(f.get("E")), "contado": _num(f.get("G")), "planes": planes})
    return salida


if __name__ == "__main__":
    filas = leer_excel(sys.argv[1])
    print(len(filas), "filas ·", sum(1 for f in filas if f["emp"] == "NOVA"), "NOVA ·",
          sum(1 for f in filas if f["emp"] == "URBANIA"), "Urbania")
