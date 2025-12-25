import os
import glob
import csv
import pandas as pd
from pathlib import Path

DATA_DIR = Path("data/processed/csv")
OUTPUT_XLSX = Path("data/summary/bancos_tasas.xlsx")
OUTPUT_CSV = Path("data/summary/bancos_tasas.csv")
OUTPUT_DIR = OUTPUT_XLSX.parent

def load_all_csvs():
    rows = []
    for path in glob.glob(os.path.join(DATA_DIR, "*_rates.csv")):
        bank = os.path.basename(path).replace("_rates.csv", "")
        try:
            df = pd.read_csv(path, encoding="utf-8")
        except UnicodeDecodeError:
            df = pd.read_csv(path, encoding="latin-1")
        df["bank"] = bank
        rows.append(df)
    if rows:
        return pd.concat(rows, ignore_index=True)
    return pd.DataFrame()

def select_pesos_tna_plazo(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    cols = [c for c in ["bank","moneda","plazo_min","plazo_max","tna","tea","tipo","vigencia"] if c in df.columns]
    df2 = df[cols].copy()
    # Filtro PESOS
    if "moneda" in df2.columns:
        df2 = df2[df2["moneda"].str.upper() == "PESOS"]
    # Coercionar numericos
    for c in ["plazo_min","plazo_max","tna","tea"]:
        if c in df2.columns:
            df2[c] = pd.to_numeric(df2[c], errors="coerce")
    # Orden
    sort_cols = [c for c in ["bank","plazo_min","plazo_max","tna"] if c in df2.columns]
    if sort_cols:
        df2 = df2.sort_values(sort_cols)
    return df2

def save_outputs(df: pd.DataFrame):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    # CSV siempre disponible
    df.to_csv(OUTPUT_CSV, index=False)
    print(f"Guardado CSV: {OUTPUT_CSV}")

    # Excel con engine xlsxwriter; si falta, avisar y continuar
    try:
        with pd.ExcelWriter(OUTPUT_XLSX, engine="xlsxwriter") as writer:
            df.to_excel(writer, sheet_name="bancos_tasas", index=False)
        print(f"Guardado XLSX: {OUTPUT_XLSX}")
    except Exception as e:
        print(f"[WARN] No se pudo generar XLSX (instale xlsxwriter). Detalle: {e}")

def main():
    df = load_all_csvs()
    sel = select_pesos_tna_plazo(df)
    save_outputs(sel)

if __name__ == "__main__":
    main()
