import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from pathlib import Path

D = Path("datos_csv")
OUT = Path("figuras_diapositiva"); OUT.mkdir(exist_ok=True)

EJE_X = "Edad"   # "Edad" = días de cultivo registrados; "Fecha" = días calendario

det = pd.read_csv(D / "evaluacion_secuencias_final__Detalle_OD.csv", parse_dates=["Fecha"])
res = (pd.read_csv(D / "evaluacion_secuencias_final__Resumen_secuencias.csv")
         [["Secuencia", "Clasificacion"]].drop_duplicates("Secuencia"))

COL = {"Prioritario para caracterización": "#d62728",
       "Caracterización exploratoria": "#1f77b4",
       "Exploratorio con revisión": "#2ca02c",
       "Insuficiente para caracterizar": "#999999"}

# --- normalización por secuencia ---
partes = []
for s, g in det.sort_values(["Secuencia", "Fecha"]).groupby("Secuencia"):
    g = g.copy()
    if EJE_X == "Fecha":
        g["t"] = (g["Fecha"] - g["Fecha"].iloc[0]).dt.total_seconds() / 86400
    else:
        g["t"] = g["Edad"] - g["Edad"].iloc[0]
    g["OD_norm"] = g["OD"] / g["OD"].iloc[0]
    g["ln_OD_norm"] = np.log(g["OD_norm"])
    partes.append(g)
N = pd.concat(partes).merge(res, on="Secuencia", how="left")
N.to_csv(OUT / "curvas_OD_normalizadas.csv", index=False)
print("Secuencias:", N["Secuencia"].nunique(), "| mediciones:", len(N))

handles = [Line2D([0], [0], color=c, lw=2, label=k) for k, c in COL.items()]
def color(g): return COL.get(g["Clasificacion"].iloc[0], "#999999")
def corto(s): return s.replace("Planta__", "P: ").replace("Laboratorio__", "L: ")

# --- 9: superpuestas ---
fig, ax = plt.subplots(1, 2, figsize=(13, 5))
for s, g in N.groupby("Secuencia"):
    prio = g["Clasificacion"].iloc[0] == "Prioritario para caracterización"
    kw = dict(color=color(g), lw=2.2 if prio else 1, alpha=1 if prio else .55,
              marker="o", ms=3.5 if prio else 2.5)
    ax[0].plot(g["t"], g["OD_norm"], **kw)
    ax[1].plot(g["t"], g["ln_OD_norm"], **kw)
ax[0].axhline(1, color="k", lw=.6, ls=":"); ax[1].axhline(0, color="k", lw=.6, ls=":")
ax[0].set_ylabel("OD / OD inicial"); ax[1].set_ylabel("ln(OD / OD inicial)")
for a in ax:
    a.set_xlabel("Días desde la primera medición"); a.grid(alpha=.3)
ax[0].set_title("OD normalizada"); ax[1].set_title("Escala logarítmica (pendiente = tasa de crecimiento)")
ax[0].legend(handles=handles, fontsize=8, loc="upper left")
plt.suptitle("Curvas de OD normalizadas de las 36 secuencias")
plt.tight_layout(); plt.savefig(OUT / "9_curvas_normalizadas_superpuestas.png", dpi=200); plt.close()

# --- 10: cuadrícula 6x6 ---
orden = (N.groupby("Secuencia").agg(c=("Clasificacion", "first"), n=("OD", "size")).reset_index())
orden["r"] = orden["c"].map({k: i for i, k in enumerate(COL)})
orden = orden.sort_values(["r", "n"], ascending=[True, False])
fig, axes = plt.subplots(6, 6, figsize=(18, 16))
for a, s in zip(axes.ravel(), orden["Secuencia"]):
    g = N[N["Secuencia"] == s]
    a.plot(g["t"], g["OD_norm"], "o-", ms=3, color=color(g))
    a.axhline(1, color="k", lw=.5, ls=":")
    a.set_title(f"{corto(s)} (n={len(g)})", fontsize=7)
    a.tick_params(labelsize=6); a.grid(alpha=.3)
for a in axes.ravel()[len(orden):]:
    a.axis("off")
fig.legend(handles=handles, loc="lower center", ncol=4, fontsize=9)
plt.suptitle("OD normalizada (OD / OD inicial) por secuencia, ordenadas por clasificación", y=.995)
plt.tight_layout(rect=[0, .03, 1, .985])
plt.savefig(OUT / "10_curvas_normalizadas_36.png", dpi=200); plt.close()