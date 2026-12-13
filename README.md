# Horarios de los ferris Cozumel ↔ Playa del Carmen

Datos públicos que usa la guía **Cozumel Like a Local** (CozuMellow) en su herramienta *Ferris*.

- `ferris.json`: horarios y tarifas de Winjet, Ultramar y Xcaret Xailing.
- `actualizar.py`: programa que actualiza `ferris.json`.
  - **Winjet**: se lee a diario de su página oficial ([horarios](https://winjet.mx/horarios/) y [tarifas](https://winjet.mx/tarifas/)).
  - **Ultramar**: horarios de la API que usa su página de rutas y horarios
    (https://ultramar.ga.com.mx/info/es/rutas-y-horarios.html), porque www.ultramarferry.com da error desde el 11 dic 2026.
    Si esa página falla, se revisa la imagen oficial de la página anterior. Tarifas: se conservan las últimas confirmadas.
  - **Xcaret Xailing**: horario de referencia (`"ok": 0`); su página bloquea las lecturas desde servidores.
  - Si una fuente falla, se conservan los datos anteriores.

Una tarea programada de Claude ejecuta `actualizar.py` todos los días y sube el resultado.

## Formato

```json
{
  "actualizado": "2026-12-03T06:17:57Z",
  "ops": [
    {"n": "Winjet", "c": "#…", "d": 35, "u": "https://winjet.mx/", "ok": 1, "fecha": "2026-12-03",
     "tar": [["Adulto", "Adult", 300, 560]], "san": 0,
     "cz": ["07:00", "…"], "pdc": ["08:00", "…"]}
  ]
}
```

- `n` naviera, `c` color, `d` minutos de cruce, `ok` 1 = horario oficial / 0 = por confirmar.
- `cz` salidas de Cozumel y `pdc` salidas de Playa del Carmen, en hora local (24 h).
- `tar`: `[texto en español, texto en inglés, sencillo, redondo]` en pesos; `san`: derecho de saneamiento.

Los horarios y tarifas pueden cambiar; confírmalos en la taquilla.
