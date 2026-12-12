# ini bersihin data mentah wilayah jadi data json
import json
import pandas as pd

df = pd.read_csv("airports.csv")

# 1. Filter Indonesia (ID) & Jawa Timur (ID-JI)
# 2. Buang yang 'closed' dan 'heliport' agar fokus ke bandara
jatim_airports = df[
    (df["iso_country"] == "ID")
    & (df["iso_region"] == "ID-JI")
    & (~df["type"].isin(["closed", "heliport"]))
].copy()

# Rapikan ke format list of dict yang mudah dipakai di modul GIS & API
bandara_list = []
for _, row in jatim_airports.iterrows():
  bandara_list.append({
      "ident": row["ident"],
      "iata_code": None if pd.isna(row["iata_code"]) else row["iata_code"],
      "name": row["name"],
      "type": row["type"],
      "municipality": (
          None if pd.isna(row["municipality"]) else row["municipality"]
      ),
      "latitude": float(row["latitude_deg"]),
      "longitude": float(row["longitude_deg"]),
  })

with open("bandara_jatim.json", "w", encoding="utf-8") as f:
  json.dump(bandara_list, f, indent=2, ensure_ascii=False)

print(f"Berhasil menyimpan {len(bandara_list)} bandara ke bandara_jatim.json")