"""
Datos para el informe a partir de los CSV de datos_csv/.

Ejecutar desde la carpeta que contiene datos_csv (la carpeta interior del repo):
    python datos_informe.py

Imprime todo en pantalla y lo guarda en datos_informe/resumen.txt
(pegar ese archivo en el chat para redactar el informe).
Tablas CSV: datos_informe/*.csv
"""
import sys
import numpy as np
import pandas as pd
from pathlib import Path

D = Path("datos_csv")
OUT = Path("datos_informe")
OUT.mkdir(exist_ok=True)

PRIORITARIAS = ["Planta__BIM-08_C12", "Planta__BIM-02_C01", "Planta__BIM-02_C04"]
# Rangos plausibles (heurísticos, a validar con TACHI)
RANGOS = {"pH": (4, 11), "Temperatura (°C)": (5, 35), "EC": (200, 4000)}
ORDEN_CLASE = {"Prioritario para caracterización": 0,
               "Caracterización exploratoria": 1,
               "Exploratorio con revisión": 2,
               "Insuficiente para caracterizar": 3}

pd.set_option("display.width", 230, "display.max_columns", 40, "display.max_colwidth", 40)


class Tee:
    """Escribe a la pantalla y al archivo resumen.txt a la vez."""
    def __init__(self, *flujos):
        self.flujos = flujos

    def write(self, x):
        for f in self.flujos:
            f.write(x)

    def flush(self):
        for f in self.flujos:
            f.flush()


_log = open(OUT / "resumen.txt", "w", encoding="utf-8")
sys.stdout = Tee(sys.__stdout__, _log)


def titulo(t):
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def como_bool(s):
    return s.astype(str).str.strip().str.lower().isin(["true", "1", "1.0", "si", "sí"])


def es_descarte(b):
    return b["Estado"].astype(str).str.strip().str.lower().eq("descarte")


def leer(nombre):
    return pd.read_csv(D / nombre)


def base():
    b = leer("datos_procesados_corregidos__Sheet1.csv")
    b["Fecha"] = pd.to_datetime(b["Fecha"], errors="coerce")
    return b


def corto(s):
    return str(s).replace("Planta__", "P:").replace("Laboratorio__", "L:")


# ---------------------------------------------------------------- 1
def seccion_base():
    titulo("1. DESCRIPCION DE LA BASE")
    b = base()
    dias = (b["Fecha"].max() - b["Fecha"].min()).days
    print(f"Periodo: {b['Fecha'].min().date()} a {b['Fecha'].max().date()} ({dias} dias)")
    print(f"Registros: {len(b)} | recipientes: {b['Grupo_Recipiente'].nunique()} "
          f"| ciclos: {b['Ciclo_ID'].nunique()}")

    por_loc = b.groupby("Localidad").agg(registros=("Fecha", "size"),
                                          recipientes=("Grupo_Recipiente", "nunique"),
                                          ciclos=("Ciclo_ID", "nunique"))
    print("\nPor localidad:\n", por_loc)

    rr = b.groupby("Grupo_Recipiente").size()
    print(f"\nRegistros por recipiente: min {rr.min()} | mediana {rr.median():.0f} | max {rr.max()}")
    print("\nEstado:\n", b["Estado"].value_counts(dropna=False).to_string())
    print("\nRitmo:\n", b["Ritmo"].value_counts(dropna=False).to_string())

    od = pd.to_numeric(b["OD"], errors="coerce")
    alta = como_bool(b["OD_Alta_Revisar"])
    ok = od[od.notna() & ~alta]
    print(f"\nOD disponible en {od.notna().sum()} de {len(b)} registros "
          f"({100 * od.notna().mean():.1f}%); faltante: {od.isna().sum()}")
    print(f"OD sin los marcados como altos: min {ok.min():.3f} | mediana {ok.median():.3f} | max {ok.max():.3f}")
    print("\nOD por localidad:\n", ok.groupby(b.loc[ok.index, "Localidad"]).describe().round(3).to_string())

    dt = pd.to_numeric(b["Dias_Entre_Registros"], errors="coerce").dropna()
    print(f"\nIntervalo entre registros consecutivos del mismo recipiente (dias): "
          f"mediana {dt.median():.2f}; {100 * (dt <= 1.1).mean():.0f}% <= 1.1 d; "
          f"{100 * (dt > 3.1).mean():.0f}% > 3.1 d; max {dt.max():.1f}")


# ---------------------------------------------------------------- 2
def seccion_ciclos():
    titulo("2. CICLOS Y EMBUDO DE SELECCION (conteo por ciclo, no por segmento)")
    b = base()
    b["OD"] = pd.to_numeric(b["OD"], errors="coerce")
    b["Dias"] = pd.to_numeric(b["Días cultivo"], errors="coerce")
    b["od_valido"] = b["OD"].notna() & b["Dias"].notna() & ~es_descarte(b)

    g = b.groupby("Ciclo_ID")
    c = pd.DataFrame({
        "Localidad": g["Localidad"].first(),
        "registros": g.size(),
        "OD_total": g["OD"].count(),
        "OD_validos": g["od_valido"].sum(),
        "termina_en_descarte": g["Cierre_Ciclo_Descarte"].apply(lambda s: como_bool(s).any()),
        "duracion_dias": g["Fecha"].agg(lambda s: (s.max() - s.min()).total_seconds() / 86400),
    })
    print("Ciclos totales:", len(c))
    print("Ciclos que terminan en descarte:", int(c["termina_en_descarte"].sum()))
    print("Ciclos con >=3 OD (incluye descarte; criterio 'Candidato_Revision' del script original):",
          int((c["OD_total"] >= 3).sum()))
    for k in (3, 5, 7):
        print(f"Ciclos con >={k} OD validos (sin descarte y con edad): {int((c['OD_validos'] >= k).sum())}")
    print("\nOD validos por ciclo (cuantos ciclos tienen cada cantidad):\n",
          c["OD_validos"].astype(int).value_counts().sort_index().to_string())
    print("\nDuracion en dias de los ciclos con >=3 OD validos:\n",
          c.loc[c["OD_validos"] >= 3, "duracion_dias"].describe().round(1).to_string())
    c.reset_index().to_csv(OUT / "ciclos_resumen.csv", index=False)


# ---------------------------------------------------------------- 3
def seccion_variables():
    titulo("3. CALIDAD DE VARIABLES AMBIENTALES")
    b = base()
    for v in list(RANGOS) + ["Volumen (L)"]:
        b[v] = pd.to_numeric(b[v], errors="coerce")
    todas = ["pH", "Temperatura (°C)", "EC", "Volumen (L)", "Luces encendidas", "Aire encendido"]
    print("% de registros sin dato, por variable (toda la base):")
    print(b[todas].isna().mean().mul(100).round(1).to_string())

    filas = []
    for v, (lo, hi) in RANGOS.items():
        fuera = b[b[v].notna() & ((b[v] < lo) | (b[v] > hi))]
        print(f"\n{v}: {len(fuera)} valores fuera de [{lo}, {hi}]")
        for _, r in fuera.iterrows():
            filas.append({"variable": v, "Ciclo_ID": r["Ciclo_ID"], "Fecha": str(r["Fecha"])[:16],
                          "valor": r[v], "pH": r["pH"], "T": r["Temperatura (°C)"], "EC": r["EC"]})
    if filas:
        t = pd.DataFrame(filas)
        print("\nDetalle (revisar si hay columnas intercambiadas o decimales mal puestos):")
        print(t.to_string(index=False))
        t.to_csv(OUT / "variables_fuera_de_rango.csv", index=False)
        afect = t[t["Ciclo_ID"].isin(PRIORITARIAS)]
        print("\nValores fuera de rango en las 3 secuencias prioritarias:", len(afect))
        if len(afect):
            print(afect.to_string(index=False))
    else:
        print("\nNingun valor fuera de rango.")

    p = b[b["Ciclo_ID"].isin(PRIORITARIAS) & ~es_descarte(b)]
    print("\n% sin dato en las 3 secuencias prioritarias (sin descarte):")
    print(p.groupby("Ciclo_ID")[todas].apply(lambda x: x.isna().mean() * 100).round(1).to_string())


# ---------------------------------------------------------------- 4
def seccion_descarte():
    titulo("4. REGISTROS DE DESCARTE: cambio de OD respecto al registro previo")
    b = base()
    b["OD"] = pd.to_numeric(b["OD"], errors="coerce")
    b = b.sort_values(["Ciclo_ID", "Fecha"])
    desc = es_descarte(b)
    alta = como_bool(b["OD_Alta_Revisar"])
    print(f"Registros con Estado=Descarte: {int(desc.sum())} ({100 * desc.mean():.1f}% de la base)")
    print("Ritmo en esos registros:\n", b.loc[desc, "Ritmo"].value_counts(dropna=False).to_string())

    filas = []
    for cid, g in b.groupby("Ciclo_ID"):
        d = g[desc.loc[g.index] & g["OD"].notna() & ~alta.loc[g.index]]
        if d.empty:
            continue
        f = d.iloc[-1]
        prev = g[(g["Fecha"] < f["Fecha"]) & g["OD"].notna()
                 & ~desc.loc[g.index] & ~alta.loc[g.index]]
        if prev.empty:
            continue
        filas.append({"Ciclo_ID": cid, "OD_previo": prev.iloc[-1]["OD"], "OD_descarte": f["OD"]})
    t = pd.DataFrame(filas)
    if t.empty:
        print("No hay pares comparables.")
        return
    t["cambio_%"] = 100 * (t["OD_descarte"] / t["OD_previo"] - 1)
    n, caidas = len(t), int((t["cambio_%"] < 0).sum())
    print(f"\nCiclos comparables: {n} | con caida de OD en el descarte: {caidas} ({100 * caidas / n:.0f}%)")
    print("Cambio relativo (%): mediana {:.1f} | cuartiles {:.1f} a {:.1f}".format(
        t["cambio_%"].median(), t["cambio_%"].quantile(.25), t["cambio_%"].quantile(.75)))
    t.to_csv(OUT / "descarte_cambio_OD.csv", index=False)


# ---------------------------------------------------------------- 5
def regresion(t, y):
    t = np.asarray(t, float)
    y = np.asarray(y, float)
    if len(t) < 3 or (t.max() - t.min()) == 0:
        return np.nan, np.nan, np.nan
    A = np.column_stack([np.ones_like(t), t])
    coef = np.linalg.lstsq(A, y, rcond=None)[0]
    res = y - A @ coef
    sxx = ((t - t.mean()) ** 2).sum()
    se = np.sqrt((res ** 2).sum() / (len(t) - 2) / sxx)
    sst = ((y - y.mean()) ** 2).sum()
    r2 = 1 - (res ** 2).sum() / sst if sst > 0 else np.nan
    return coef[1], se, r2


def seccion_tasas():
    titulo("5. TASA DE CRECIMIENTO POR SECUENCIA (regresion log-lineal de ln OD)")
    det = leer("evaluacion_secuencias_final__Detalle_OD.csv")
    det["Fecha"] = pd.to_datetime(det["Fecha"])
    res = (leer("evaluacion_secuencias_final__Resumen_secuencias.csv")
           [["Secuencia", "Clasificacion"]].drop_duplicates("Secuencia"))
    filas = []
    for s, g in det.sort_values(["Secuencia", "Fecha"]).groupby("Secuencia"):
        tf = (g["Fecha"] - g["Fecha"].iloc[0]).dt.total_seconds() / 86400
        fila = {"Secuencia": s, "n": len(g), "rango_dias": tf.max(), "gap_max_dias": tf.diff().max()}
        y = np.log(g["OD"].to_numpy(float))
        for nombre, t in [("fecha", tf.to_numpy()),
                          ("edad", (g["Edad"] - g["Edad"].iloc[0]).to_numpy(float))]:
            r, se, r2 = regresion(t, y)
            fila[f"r_{nombre}"], fila[f"se_{nombre}"], fila[f"R2_{nombre}"] = r, se, r2
        filas.append(fila)
    T = pd.DataFrame(filas).merge(res, on="Secuencia", how="left")
    T["t_duplicacion_dias"] = np.where(T["r_fecha"] > 0, np.log(2) / T["r_fecha"], np.nan)
    T["_o"] = T["Clasificacion"].map(ORDEN_CLASE)
    T = T.sort_values(["_o", "n"], ascending=[True, False]).drop(columns="_o")
    T.to_csv(OUT / "tasas_crecimiento_por_secuencia.csv", index=False)

    m = T.copy()
    m["Secuencia"] = m["Secuencia"].map(corto)
    m["Clasificacion"] = m["Clasificacion"].astype(str).str[:16]
    cols = ["Secuencia", "Clasificacion", "n", "rango_dias", "gap_max_dias",
            "r_fecha", "se_fecha", "R2_fecha", "t_duplicacion_dias", "r_edad"]
    print("r en 1/dia (pendiente de ln OD). 'fecha' = dias calendario; 'edad' = Dias cultivo registrados.")
    print("Con n < 5 no interpretar: la pendiente es muy inestable.\n")
    print(m[cols].round(3).to_string(index=False))

    ok = T[T["n"] >= 5]
    print(f"\nSecuencias con n>=5: {len(ok)} | con r>0: {int((ok['r_fecha'] > 0).sum())} | "
          f"r mediana: {ok['r_fecha'].median():.3f} 1/d | "
          f"tiempo de duplicacion mediano: {np.log(2) / ok['r_fecha'].median():.1f} d")


# ---------------------------------------------------------------- 6
def seccion_modelos():
    titulo("6. TABLA CONSOLIDADA DE MODELOS (3 secuencias prioritarias)")
    ex = leer("comparacion_modelos_ode__Metricas.csv")
    e = ex[ex["Modelo"].str.startswith("Exp")].set_index("Secuencia")
    ba = ex[ex["Modelo"].str.startswith("Bar")].set_index("Secuencia")
    lg = leer("resultados_primer_ajuste_ode__Comparacion_modelos.csv")
    lg = lg[lg["Modelo"].str.startswith("Log")].set_index("Secuencia")
    loo = leer("resultados_validacion_loo__Resumen.csv").set_index("Secuencia")
    om = leer("resultados_validacion_origen_movil__Metricas_secuencia.csv").set_index("Secuencia")

    T = pd.DataFrame({
        "n_mediciones": e["N"],
        "r_exp (1/d)": e["r"],
        "t_duplicacion_exp (d)": np.log(2) / e["r"],
        "RMSE_ajuste_exp": e["RMSE"],
        "RMSE_ajuste_baranyi": ba["RMSE"],
        "RMSE_ajuste_logistico": lg["RMSE"],
        "AICc_exp": e["AICc"],
        "AICc_baranyi": ba["AICc"],
        "AICc_logistico": lg["AICc"],
        "aviso_logistico": lg["Aviso"].fillna(""),
        "q0_baranyi": ba["q0"],
        "RMSE_LOO_exp": loo["RMSE_LOO_exponencial"],
        "RMSE_LOO_baranyi": loo["RMSE_LOO_baranyi"],
        "ajustes_baranyi_q0_en_limite": loo["ajustes_q0_cerca_limite"],
        "N_pred_origen_movil": om["N_Referencia"],
        "MAE_origen_movil_persistencia": om["MAE_Referencia"],
        "MAE_origen_movil_exp": om["MAE_Exponencial"],
        "MAE_origen_movil_logistico": om["MAE_Logistico"],
    })
    T.to_csv(OUT / "tabla_modelos_consolidada.csv")
    T.index = [corto(s) for s in T.index]
    print(T.T.to_string())


def ejecutar(f):
    try:
        f()
    except Exception as err:
        print(f"\n[ERROR en {f.__name__}] {type(err).__name__}: {err}")


for f in (seccion_base, seccion_ciclos, seccion_variables,
          seccion_descarte, seccion_tasas, seccion_modelos):
    ejecutar(f)

print(f"\nListo. Resumen en {OUT / 'resumen.txt'} y tablas CSV en {OUT}/")
