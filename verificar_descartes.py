import csv
from collections import Counter

with open("datos_csv/datos_procesados_corregidos__Sheet1.csv", encoding="utf-8", newline="") as f:
    filas = list(csv.DictReader(f))


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


desc = [r for r in filas if (r["Estado"] or "").strip() == "Descarte"]
od = sorted(v for v in (num(r["OD"]) for r in desc) if v is not None)
print("registros:", len(filas), "| descartes:", len(desc))
print("descartes con OD informada:", len(od))
print("  con OD < 0,3 :", sum(v < 0.3 for v in od))
print("  con OD >= 0,6:", sum(v >= 0.6 for v in od))
print("  con OD >= 0,8:", sum(v >= 0.8 for v in od))
print("  OD del descarte: min", od[0], "| mediana", od[len(od) // 2], "| max", od[-1])

pares = [(num(r["Micro (1-5)"]), num(r["Macro (1-5)"])) for r in desc]
informadas = sum(1 for a, b in pares if a is not None or b is not None)
con_cinco = sum(1 for a, b in pares if a == 5 or b == 5)
print("descartes con Micro o Macro informadas:", informadas, "| con alguna = 5:", con_cinco)

print("\nEstado x Ritmo (numero de registros):")
c = Counter(((r["Estado"] or "sin dato"), (r["Ritmo"] or "sin dato")) for r in filas)
for (e, ritmo), n in sorted(c.items()):
    print(f"  {e:16s} {ritmo:13s} {n}")
