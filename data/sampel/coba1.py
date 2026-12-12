import json
from pathlib import Path
import requests

url = "https://vsi.esdm.go.id/data/api/public/geohazard/my-location"
params = {
    "lat": -8.108,
    "lng": 112.922,
}

resp = requests.get(url, params=params, timeout=15)
resp.raise_for_status()
payload = resp.json()

out_path = Path("data/sample/geohazard_sample.json")
out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

data = payload.get("data", {})
volcano = data.get("volcano") or {}
print("Provinsi:", data.get("provinsi"))
print("Kab/Kota:", data.get("kab_kota"))
print("Gunung Api:", volcano.get("namobj"))
print("Keterangan:", volcano.get("remark"))