import pandas as pd

pd.set_option("display.width", 220, "display.max_columns", 40, "display.max_colwidth", 50)
a = pd.read_excel("datos_originales/historial-monitoreos-2026-11-17.xlsx")
o = pd.read_excel("datos_originales/historial-monitoreos-2026-09-09.xlsx")
for d in (a, o):
    d["Fecha"] = pd.to_datetime(d["Fecha"], errors="coerce")
    d["dia"] = d["Fecha"].dt.normalize()

nuevas = ["Lote", "Inicio del lote", "Evento entre lecturas", "Motivo", "OD postevento",
          "OD teórica post", "Refuerzo de aire", "Desviación OD (%)", "ΔOD/d"]
print("% de registros con dato en las columnas nuevas:")
print((a[nuevas].notna().mean() * 100).round(1).to_string())

for c in ["Evento entre lecturas", "Motivo", "Inicio del lote", "Refuerzo de aire"]:
    print(f"\n{c}:\n", a[c].value_counts(dropna=False).head(15).to_string())

print("\nLotes distintos:", a["Lote"].nunique())
print("Registros por lote:\n", a.groupby("Lote").size().describe().round(1).to_string())

ev = a[a["Evento entre lecturas"].notna()]
print("\nEjemplos de registros con evento:")
print(ev[["Fecha", "BIM", "Lote", "Estado", "OD", "OD postevento", "OD teórica post",
          "Evento entre lecturas", "Motivo"]].head(12).to_string(index=False))

clave = ["dia", "Localidad", "BIM", "OD"]
m = o.merge(a[clave + ["Estado"]].drop_duplicates(clave), on=clave, how="left",
            suffixes=("_antiguo", "_nuevo"), indicator=True)
ambos = m[m["_merge"] == "both"]
print("\nCambio de Estado en los registros que sobreviven (filas = antiguo, columnas = nuevo):")
print(pd.crosstab(ambos["Estado_antiguo"].fillna("NaN"), ambos["Estado_nuevo"].fillna("NaN")))
print("\nRegistros antiguos que faltan, por localidad:")
print(m.loc[m["_merge"] == "left_only", "Localidad"].value_counts().to_string())

rn = set(zip(a["Localidad"].astype(str), a["BIM"].astype(str)))
ro = set(zip(o["Localidad"].astype(str), o["BIM"].astype(str)))
print("\nRecipientes antiguos ausentes en el nuevo:", sorted(ro - rn))
print("Recipientes nuevos ausentes en el antiguo:", sorted(rn - ro))
