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

if limpio(viejo) == limpio(nuevo):
    # REFRESCAR: clave con la hora de revisión. Aunque no cambie nada, se renueva una vez al día
    # para que la guía sepa que los datos se revisaron y no muestre el aviso de "sin actualizar".
    clave = os.environ.get("REFRESCAR")
    try:
        edad = (datetime.datetime.now(datetime.timezone.utc)
                - datetime.datetime.fromisoformat(str(viejo[clave]).replace("Z", "+00:00"))).total_seconds()
    except Exception:
        edad = 0
    if clave and edad > 20 * 3600:
        subir(" (revisado, sin cambios)")
    else:
        print("Sin cambios.")
        run("git", "checkout", "--", archivo)
    sys.exit(0)

# Ferris: si una naviera confirmada pasa a "por confirmar", casi seguro falló la lectura.
if "ops" in nuevo:
    antes = {o["n"]: o.get("ok") for o in viejo.get("ops", [])}
    perdidas = [o["n"] for o in nuevo["ops"] if antes.get(o["n"]) and not o.get("ok")]
    if perdidas:
        run("git", "checkout", "--", archivo)
        print("AVISO: no se pudo leer " + ", ".join(perdidas) + "; se conservan los datos anteriores.")
        sys.exit(0)

subir()
