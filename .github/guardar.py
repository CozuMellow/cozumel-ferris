"""Guarda el JSON solo si cambió algo que importa; si no, descarta el cambio.

Variables: ARCHIVO, IGNORAR (claves separadas por coma), MENSAJE (prefijo del commit),
FECHA ("hoy" = fecha de Cozumel, o el nombre de una clave del JSON).
"""
import datetime, json, os, subprocess, sys
from zoneinfo import ZoneInfo

archivo = os.environ["ARCHIVO"]
ignorar = set(filter(None, os.environ.get("IGNORAR", "").split(",")))
run = lambda *a: subprocess.run(a, check=True, capture_output=True, text=True).stdout

viejo = json.loads(run("git", "show", f"HEAD:{archivo}"))
with open(archivo, encoding="utf-8") as fh:
    nuevo = json.load(fh)
if not nuevo:
    sys.exit(f"ERROR: {archivo} quedó vacío; no se subió.")

def limpio(d):
    return {k: v for k, v in d.items() if k not in ignorar}

def subir(nota=""):
    fecha = os.environ.get("FECHA", "hoy")
    fecha = datetime.datetime.now(ZoneInfo("America/Cancun")).date().isoformat() if fecha == "hoy" else nuevo[fecha]
    mensaje = f"{os.environ['MENSAJE']} {fecha}{nota}"
    run("git", "config", "user.name", "github-actions[bot]")
    run("git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    run("git", "add", archivo)
    run("git", "commit", "-m", mensaje)
    run("git", "push")
    print("Subido:", mensaje)

def edad_horas(d):
    """Horas desde la última revisión guardada (clave REFRESCAR); 0 si no hay clave."""
    clave = os.environ.get("REFRESCAR")
    try:
        return (datetime.datetime.now(datetime.timezone.utc)
                - datetime.datetime.fromisoformat(str(d[clave]).replace("Z", "+00:00"))).total_seconds() / 3600
    except Exception:
        return 0

if limpio(viejo) == limpio(nuevo):
    # REFRESCAR: clave con la hora de revisión. Aunque no cambie nada, se renueva una vez al día
    # para que la guía sepa que los datos se revisaron y no muestre el aviso de "sin actualizar".
    if edad_horas(viejo) > 20:
        subir(" (revisado, sin cambios)")
    else:
        print("Sin cambios.")
        run("git", "checkout", "--", archivo)
    sys.exit(0)

# Ferris: si una naviera confirmada pasa a "por confirmar", casi seguro falló la lectura.
# Se conservan SOLO sus datos anteriores y se guarda lo demás (Winjet, la fecha de revisión).
nota = ""
if "ops" in nuevo:
    previas = {o["n"]: o for o in viejo.get("ops", [])}
    perdidas = [o["n"] for o in nuevo["ops"] if previas.get(o["n"], {}).get("ok") and not o.get("ok")]
    if perdidas:
        mes = datetime.datetime.now(ZoneInfo("America/Cancun")).strftime("%Y-%m")

        def conservar(o):  # datos anteriores; si son de otro mes, ya no se muestran como confirmados
            v = previas[o["n"]]
            return v if str(v.get("fecha", ""))[:7] == mes else dict(v, ok=0)

        nuevo["ops"] = [conservar(o) if o["n"] in perdidas else o for o in nuevo["ops"]]
        with open(archivo, "w", encoding="utf-8") as fh:
            json.dump(nuevo, fh, ensure_ascii=False, separators=(",", ":"))
        # Aviso visible en el resumen de la ejecución en GitHub (no marca error).
        print("::warning::No se pudo leer " + ", ".join(perdidas) + "; se conservan sus datos anteriores.")
        nota = " (sin leer: " + ", ".join(perdidas) + ")"
        if limpio(viejo) == limpio(nuevo) and edad_horas(viejo) <= 20:
            print("Sin otros cambios.")
            run("git", "checkout", "--", archivo)
            sys.exit(0)

subir(nota)
