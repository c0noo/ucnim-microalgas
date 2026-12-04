import pandas as pd

a = pd.read_excel("datos_originales/historial-monitoreos-2026-11-17.xlsx")
o = pd.read_excel("datos_originales/historial-monitoreos-2026-09-09.xlsx")
for d in (a, o):
    d["Fecha"] = pd.to_datetime(d["Fecha"], errors="coerce")
    d["dia"] = d["Fecha"].dt.normalize()

print("Columnas solo en el nuevo:   ", sorted(set(a.columns) - set(o.columns)))
print("Columnas solo en el antiguo: ", sorted(set(o.columns) - set(a.columns)))

print("\nEstado, base nueva:\n", a["Estado"].value_counts(dropna=False).to_string())
print("\nEstado, base antigua:\n", o["Estado"].value_counts(dropna=False).to_string())

print("\nLocalidad, base nueva:\n", a["Localidad"].value_counts(dropna=False).to_string())
print("Recipientes: nuevo", a.groupby(["Localidad", "BIM"]).ngroups,
      "| antiguo", o.groupby(["Localidad", "BIM"]).ngroups)

ini, fin = o["Fecha"].min(), o["Fecha"].max()
v = a[a["Fecha"].between(ini, fin)]
print(f"\nVentana {ini.date()} a {fin.date()}: nuevo {len(v)} | antiguo {len(o)}")
print("Estado del nuevo dentro de esa ventana:\n", v["Estado"].value_counts(dropna=False).to_string())

# ¿Cuáles registros antiguos siguen existiendo? clave: día + localidad + recipiente + OD
clave = ["dia", "Localidad", "BIM", "OD"]
m = o.merge(a[clave].drop_duplicates(), on=clave, how="left", indicator=True)
print(f"\nRegistros antiguos que siguen en el nuevo: {(m['_merge'] == 'both').sum()} de {len(o)}")
perdidos = m[m["_merge"] == "left_only"]
print("Estado de los antiguos que NO aparecen en el nuevo:\n",
      perdidos["Estado"].value_counts(dropna=False).to_string())
