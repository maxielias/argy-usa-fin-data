import os
import glob
import pandas as pd
from pathlib import Path

DATA_DIR = Path("data/processed/csv")

def load_all():
    dfs = []
    for path in glob.glob(os.path.join(DATA_DIR, "*_rates.csv")):
        bank = os.path.basename(path).replace("_rates.csv", "")
        try:
            df = pd.read_csv(path, encoding="utf-8")
        except UnicodeDecodeError:
            df = pd.read_csv(path, encoding="latin-1")
        df["bank"] = bank
        dfs.append(df)
    if dfs:
        return pd.concat(dfs, ignore_index=True)
    return pd.DataFrame()

def main():
    df = load_all()
    if df.empty:
        print("[INFO] No se encontraron CSVs en data/csv")
        return
    # Filtro PESOS y coerción
    if "moneda" in df.columns:
        df = df[df["moneda"].str.upper() == "PESOS"]
    for c in ["plazo_min","plazo_max","tna","tea"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    # Resumen por banco
    bancos = sorted(df["bank"].unique()) if "bank" in df.columns else []
    print("=== RESUMEN TASAS (PESOS) ===")
    for b in bancos:
        sub = df[df["bank"] == b]
        total = len(sub)
        faltan_tna = sub["tna"].isna().sum() if "tna" in sub.columns else total
        faltan_plazo = (sub["plazo_min"].isna() | sub["plazo_max"].isna()).sum() if "plazo_min" in sub.columns and "plazo_max" in sub.columns else total
        print(f"- {b}: {total} filas | sin TNA: {faltan_tna} | sin plazo: {faltan_plazo}")
    # Detectar plazos típicos faltantes
    expected = [30, 90, 180]
    print("\n=== FALTANTES POR PLAZO (30/90/180) ===")
    for b in bancos:
        sub = df[df["bank"] == b]
        missing = []
        for p in expected:
            has_p = False
            for _, r in sub.iterrows():
                pm = r.get("plazo_min")
                px = r.get("plazo_max")
                if pd.notna(pm) and pd.notna(px) and pm <= p <= px:
                    has_p = True
                    break
            if not has_p:
                missing.append(p)
        if missing:
            print(f"- {b}: faltan {missing}")
        else:
            print(f"- {b}: OK para {expected}")

if __name__ == "__main__":
    main()
