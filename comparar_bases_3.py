import pandas as pd

pd.set_option("display.width", 220, "display.max_columns", 40, "display.max_colwidth", 60)
a = pd.read_excel("datos_originales/historial-monitoreos-2026-11-17.xlsx")
o = pd.read_excel("datos_originales/historial-monitoreos-2026-09-09.xlsx")
for d in (a, o):
    d["Fecha"] = pd.to_datetime(d["Fecha"], errors="coerce")
    d["dia"] = d["Fecha"].dt.normalize()

clave = ["dia", "Localidad", "BIM", "OD"]

# 1) Los 66 registros de Planta que faltan
mm = o.merge(a[clave].drop_duplicates(), on=clave, how="left", indicator=True)
print("Registros de Planta antiguos que faltan, por recipiente:")
print(mm[(mm["_merge"] == "left_only") & (mm["Localidad"] == "Planta")]["BIM"].value_counts().to_string())

# 2) ¿Los descartes antiguos coinciden con eventos del registro nuevo?
cols = ["Lote", "Evento entre lecturas", "Motivo", "Estado"]
m = o.merge(a[clave + cols].drop_duplicates(clave), on=clave, how="inner",
            suffixes=("_antiguo", "_nuevo"))

def tipo(e):
    if pd.isna(e):
        return "sin evento"
    for k in ["Escalado", "Bajada de volumen", "Inoculación", "Cosecha", "Refuerzo de aire"]:
        if k in str(e):
            return k
    return "otro"

m["tipo_evento"] = m["Evento entre lecturas"].map(tipo)
m["era_descarte"] = m["Estado_antiguo"].eq("Descarte")
print("\nTipo de evento segun fuera descarte en la base antigua (filas) o no:")
print(pd.crosstab(m["era_descarte"], m["tipo_evento"]))
print("\nMotivo en la base nueva segun fuera descarte antes:")
print(pd.crosstab(m["era_descarte"], m["Motivo"].fillna("(vacio)")))

# 3) Eventos dentro de las 3 secuencias prioritarias
ventanas = [("BIM-08", "2026-08-24", "2026-09-04"),
            ("BIM-02", "2026-07-07", "2026-07-15"),
            ("BIM-02", "2026-07-27", "2026-08-05")]
for bim, i, f in ventanas:
    v = a[(a["BIM"] == bim) & (a["Fecha"] >= i) & (a["Fecha"] < pd.Timestamp(f) + pd.Timedelta(days=1))]
    print(f"\n{bim} del {i} al {f}: {len(v)} registros")
    print(v[["Fecha", "Lote", "Estado", "OD", "Volumen (L)", "Evento entre lecturas", "Motivo"]]
          .sort_values("Fecha").to_string(index=False))