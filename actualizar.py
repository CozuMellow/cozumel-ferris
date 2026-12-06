#!/usr/bin/env python3
"""Horarios de los ferris Cozumel <-> Playa del Carmen (se guardan en ferris.json).

- Winjet: se lee de su página oficial https://winjet.mx/horarios/ (horarios del día)
  y https://winjet.mx/tarifas/ (tarifas).
- Ultramar: horario transcrito de la imagen oficial de su página; se revisa a diario que la imagen
  no haya cambiado (si cambió, queda "por confirmar" y se avisa).
- Xcaret Xailing: horario transcrito a mano de su página (captura de dic 2026). Sus páginas
  (xcaret.com y xailing.com, con Akamai) bloquean las lecturas automáticas desde servidores.
  Cozumel 6:30 a 20:30 y Playa del Carmen 7:30 a 21:30, cada hora (revisado dic 2026).

Si la página de Winjet falla o cambia de formato, se conservan los horarios de Winjet de la
versión anterior (o los de referencia).

Formato:
  {"actualizado": "AAAA-MM-DDTHH:MM:SSZ", "ops": [{"n": nombre, "c": color, "d": minutos de cruce,
    "u": página, "ok": 1|0, "fecha": "AAAA-MM-DD" (si se leyó de la fuente),
    "tar": [[es, en, sencillo, redondo], ...] y "san" (solo si las tarifas están confirmadas),
    "cz": ["07:00", ...] salidas de Cozumel, "pdc": [...] salidas de Playa del Carmen}]}

Uso: python3 -I actualizar.py  (lee ferris.json, lo actualiza y lo guarda)
"""
import datetime, hashlib, html, json, re, urllib.parse, urllib.request

URL_WINJET = "https://winjet.mx/horarios/"
URL_WINJET_TARIFAS = "https://winjet.mx/tarifas/"

# Ultramar publica sus horarios como imágenes en su página principal (una por ruta y mes).
# La de Playa del Carmen - Cozumel se transcribió a mano; cada día se compara su huella (SHA-256):
# si Ultramar cambia la imagen, el horario pasa a "por confirmar" hasta transcribir la nueva.
URL_ULTRAMAR = "https://www.ultramarferry.com/es"
URL_ULTRAMAR_TARIFAS = "https://www.ultramarferry.com/es/tarifas"
ULTRAMAR = {
    "imagen_sha256": "12ba652fe1263b13aa4281b5dca6b702ae644c7876cf36ccc0ab5b00622482d2",  # img/slider/CZ.jpg,
    "mes": "2026-12",
    "cz": ["08:00", "09:00", "10:00", "12:00", "14:00", "14:30", "16:00", "18:00", "20:00"],
    "pdc": ["09:00", "10:00", "11:00", "13:00", "15:00", "15:30", "17:00", "19:00", "21:00"],
    # Tarifas de la misma imagen (pesos): [es, en, sencillo, redondo]; san = derecho de saneamiento (no incluido).
    "tar": [["Primera clase", "First class", 450, 900],
            ["Regular · adulto", "Regular · adult", 420, 840],
            ["Regular · niño", "Regular · child", 340, 680],
            ["Residente Q. Roo · adulto", "Q. Roo resident · adult", 250, 500],
            ["Residente Q. Roo · niño", "Q. Roo resident · child", 150, 300]],
    "san": 24.37,
}

REFERENCIA = [
    {"n": "Ultramar", "c": "#ff4fa3", "d": 40, "u": "https://www.ultramarferry.com/es", "ok": 0,
     "cz": ULTRAMAR["cz"], "pdc": ULTRAMAR["pdc"]},
    {"n": "Xcaret Xailing", "c": "#ffd84a", "d": 45, "u": "https://www.xcaret.com/es/xailing/ferry-cozumel/", "ok": 1, "fecha": "2026-12",
     # Cada hora a la media: 15 salidas por lado. Confirmado con captura de xailing.com/es/rutas-horarios (dic 2026).
     "cz": ["%02d:30" % h for h in range(6, 21)], "pdc": ["%02d:30" % h for h in range(7, 22)]},
    {"n": "Winjet", "c": "#2de2e6", "d": 40, "u": "https://winjet.mx/horarios/", "ok": 0,
     "cz": ["07:00", "09:00", "11:00", "13:00", "15:00", "17:00", "19:00", "21:00"],
     "pdc": ["08:00", "10:00", "12:00", "14:00", "16:00", "18:00", "20:00", "22:00"]},
]


def descargar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (horarios-cozumel)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def leer_winjet():
    """Devuelve (fecha, salidas_cozumel, salidas_playa) de las tablas de la página."""
    s = descargar(URL_WINJET)
    tablas = re.findall(r'<table class="wj-horarios-ssr">(.*?)</table>', s, re.S)
    cz, pdc, fecha = None, None, None
    for t in tablas:
        cap = html.unescape(re.sub(r"<[^>]+>", "", (re.search(r"<caption>(.*?)</caption>", t, re.S) or [None, ""])[1]))
        m = re.search(r"(\d{2})-(\d{2})-(\d{4})", cap)
        if m:
            fecha = f"{m[3]}-{m[2]}-{m[1]}"
        horas = []
        for fila in re.findall(r"<tr>(.*?)</tr>", t, re.S):
            celdas = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", fila, re.S)]
            if len(celdas) >= 2 and re.fullmatch(r"\d{2}:\d{2}", celdas[0]):
                horas.append((celdas[0], celdas[1].lower()))
        if not horas:
            continue
        origen = horas[0][1]
        lista = sorted({h for h, _ in horas})
        if origen.startswith("cozumel"):
            cz = lista
        elif origen.startswith("playa"):
            pdc = lista
    if not cz or not pdc or not fecha:
        raise ValueError("no encontré las dos tablas de horarios de Winjet")
    for lista in (cz, pdc):
        if not (3 <= len(lista) <= 40):
            raise ValueError(f"número de salidas raro en Winjet: {len(lista)}")
    return fecha, cz, pdc


def leer_winjet_tarifas():
    """Tarifas visibles de https://winjet.mx/tarifas/ (pesos): (filas, saneamiento)."""
    s = descargar(URL_WINJET_TARIFAS)
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", s, flags=re.S)
    lineas = [l.strip() for l in html.unescape(re.sub(r"<[^>]+>", "\n", s)).split("\n") if l.strip()]
    may = [l.upper() for l in lineas]

    def buscar(etq, desde):
        return may.index(etq, desde)

    def par(i):  # los dos primeros precios en pesos después de la línea i: sencillo, redondo
        v = []
        for l in lineas[i + 1:i + 12]:
            m = re.fullmatch(r"\$\s*([\d,]+(?:\.\d+)?)\s*MXN", l)
            if m:
                v.append(int(float(m[1].replace(",", ""))))
                if len(v) == 2:
                    return v
        raise ValueError("no encontré los precios después de " + lineas[i])

    # Tarjetas de la página (dic 2026): Tarifas Regulares, Plan Quintana Roo, Plan Local, Discapacitados, INAPAM.
    r = buscar("TARIFAS REGULARES", 0)
    fin = buscar("SANEAMIENTO (DSA)", r)
    ra = buscar("ADULTO", r)
    q = buscar("PLAN QUINTANA ROO", ra)
    pl = buscar("PLAN LOCAL", q)
    pla = buscar("ADULTO", pl)
    d = buscar("DISCAPACITADOS", pla)
    ina = buscar("INAPAM", d)
    if ina > fin:
        raise ValueError("las tarjetas de tarifas no están en el orden esperado")
    filas = [["Adulto", "Adult"] + par(ra),
             ["Niño", "Child"] + par(buscar("MENOR", ra)),
             ["Residente Q. Roo · adulto", "Q. Roo resident · adult"] + par(buscar("ADULTO", q)),
             ["Residente Q. Roo · niño", "Q. Roo resident · child"] + par(buscar("MENOR", buscar("ADULTO", q))),
             ["Plan Local · adulto", "Local plan · adult"] + par(pla),
             ["Plan Local · niño", "Local plan · child"] + par(buscar("MENOR", pla)),
             ["♿ Discapacidad", "♿ Disability"] + par(d),
             ["INAPAM", "INAPAM (Mexican seniors)"] + par(ina)]
    for f in filas:
        if not (20 <= f[2] <= 3000 and f[2] < f[3] <= 2 * f[2] + 1):
            raise ValueError(f"precio raro en Winjet: {f}")
    m = re.search(r"Derecho de Saneamiento \(DSA\)\s*\$\s*([\d.]+)", " ".join(lineas))
    san = float(m[1]) if m and 5 < float(m[1]) < 200 else None
    return filas, san


def leer_ultramar_tarifas():
    """Tarifas Playa del Carmen - Cozumel de https://www.ultramarferry.com/es/tarifas (pesos)."""
    s = descargar(URL_ULTRAMAR_TARIFAS)
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", s, flags=re.S)
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s)))
    i = t.find("Playa del Carmen - Cozumel Servicio")
    j = t.find("Cancún - Isla Mujeres", i)
    if i < 0 or j < 0:
        raise ValueError("no encontré la sección Playa del Carmen - Cozumel")
    seg = t[i:j]

    def par(clave, quien):
        k = seg.find(clave)
        if k < 0:
            raise ValueError("no encontré " + clave)
        m = re.compile(quien + r" Sencillo \$\s*([\d,]+) MXN Redondo \$\s*([\d,]+) MXN").search(seg, k)
        if not m:
            raise ValueError(f"no encontré precios de {quien} en {clave}")
        return [int(m[1].replace(",", "")), int(m[2].replace(",", ""))]

    filas = [["Primera clase", "First class"] + par("Primera clase", ""),
             ["Regular · adulto", "Regular · adult"] + par("Premium Plus", "Adulto"),
             ["Regular · niño", "Regular · child"] + par("Premium Plus", "Niño"),
             ["Residente Q. Roo · adulto", "Q. Roo resident · adult"] + par("Plan Quintana Roo", "Adulto"),
             ["Residente Q. Roo · niño", "Q. Roo resident · child"] + par("Plan Quintana Roo", "Niño"),
             ["Plan Local (Ultraplan) · adulto", "Local plan (Ultraplan) · adult"] + par("Ultraplan / Plan Local", "Adulto"),
             ["Plan Local (Ultraplan) · niño", "Local plan (Ultraplan) · child"] + par("Ultraplan / Plan Local", "Niño")]
    try:
        filas.append(["INAPAM (adultos mayores)", "INAPAM (Mexican seniors)"] + par("Inapam", "Adulto"))
    except ValueError:
        pass
    for f in filas:
        if not (20 <= f[2] <= 3000 and f[2] < f[3] <= 2 * f[2] + 1):
            raise ValueError(f"precio raro en Ultramar: {f}")
    return filas


def descargar_bytes(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (horarios-cozumel)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def revisar_ultramar():
    """True si la imagen de horarios Playa del Carmen - Cozumel sigue siendo la transcrita."""
    s = descargar(URL_ULTRAMAR)
    imgs = sorted(set(re.findall(r'src="([^"]*/img/slider/[^"]*\.(?:jpe?g|png|webp))"', s, re.I)))
    if not imgs:
        raise ValueError("no encontré las imágenes del carrusel en la página")
    for u in imgs:
        u = urllib.parse.quote(u, safe=":/%")
        if hashlib.sha256(descargar_bytes(u)).hexdigest() == ULTRAMAR["imagen_sha256"]:
            return True
    return False


def generar(previo=None):
    """Devuelve {"fecha_winjet": ..., "ops": [...]}; previo = lo que había antes (o None)."""
    anterior = {o["n"]: o for o in (previo or {}).get("ops", [])}
    ops = []
    for ref in REFERENCIA:
        ops.append(dict(anterior.get(ref["n"], ref)) if ref["n"] == "Winjet" else dict(ref))
    u = next(o for o in ops if o["n"] == "Ultramar")
    try:
        if revisar_ultramar():
            u.update({"ok": 1, "fecha": ULTRAMAR["mes"], "tar": u.get("tar") or ULTRAMAR["tar"], "san": ULTRAMAR["san"]})
            print(f"Ultramar: la imagen de horarios no cambió (transcrita para {ULTRAMAR['mes']})")
        else:
            print("AVISO Ultramar: cambió la imagen de horarios; hay que transcribir la nueva (queda 'por confirmar')")
    except Exception as e:  # noqa: BLE001
        print(f"AVISO Ultramar: {e}; queda 'por confirmar'")
    try:  # página de tarifas (incluye Plan Local e INAPAM), con los precios de la imagen encima si sigue vigente
        u["tar"] = leer_ultramar_tarifas()
        if u.get("ok"):  # la imagen oficial vigente manda: sus precios reemplazan los de la página de tarifas
            img = {f[0]: f for f in ULTRAMAR["tar"]}
            u["tar"] = [img.get(f[0], f) for f in u["tar"]]
        print(f"Ultramar tarifas: regular ${u['tar'][1][2]}, Plan Local ${u['tar'][5][2]}")
    except Exception as e:  # noqa: BLE001
        print(f"AVISO Ultramar tarifas: {e}; se usan las de la imagen si sigue vigente")
    try:
        fecha, cz, pdc = leer_winjet()
        w = next(o for o in ops if o["n"] == "Winjet")
        w.update({"ok": 1, "fecha": fecha, "cz": cz, "pdc": pdc, "u": URL_WINJET})
        print(f"Winjet {fecha}: {len(cz)} salidas de Cozumel, {len(pdc)} de Playa del Carmen")
    except Exception as e:  # la página falló: se queda lo anterior
        print(f"AVISO Winjet: {e}; se conservan los horarios anteriores")
    try:
        filas, san = leer_winjet_tarifas()
        w = next(o for o in ops if o["n"] == "Winjet")
        w.update({"tar": filas, "san": san})
        print(f"Winjet tarifas: adulto ${filas[0][2]}, saneamiento {san}")
    except Exception as e:  # noqa: BLE001
        print(f"AVISO Winjet tarifas: {e}; se conservan las anteriores")
    return {"ops": ops}


def main():
    """Lee ferris.json (versión anterior), lo actualiza y lo guarda."""
    try:
        with open("ferris.json", encoding="utf-8") as fh:
            previo = json.load(fh)
    except Exception:  # noqa: BLE001
        previo = None
    datos = {"actualizado": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    datos.update(generar(previo))
    with open("ferris.json", "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, separators=(",", ":"))
    print("ferris.json guardado: " + ", ".join(
        f"{o['n']} {len(o.get('cz', []))}/{len(o.get('pdc', []))} salidas" + ("" if o.get("ok") else " (por confirmar)")
        for o in datos["ops"]))


if __name__ == "__main__":
    main()
