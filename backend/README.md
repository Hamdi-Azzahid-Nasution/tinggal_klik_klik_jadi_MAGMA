# Backend — Volcanic Ash Prediction API

Fondasi backend FastAPI (P0) untuk proyek `tinggal_klik_klik_jadi_MAGMA`.

## Persyaratan
- Python 3.13.5 (atau Python 3.10+)
- PowerShell di Windows 11

## Setup Virtual Environment & Dependency (Windows 11)

Jalankan perintah berikut dari **root repository**:

```powershell
python -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```

## Konfigurasi Environment

Salin `backend\.env.example` menjadi `backend\.env` (sudah tersedia untuk pengembangan lokal):

```powershell
Copy-Item backend\.env.example backend\.env
```

## Menjalankan Backend

Dari **root repository** dengan virtual environment aktif:

```powershell
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Endpoint yang tersedia pada tahap P0:
- Health Check: `http://127.0.0.1:8000/api/health`
- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

## Menjalankan Backend dan Frontend Bersamaan (Windows 11)

1. **Terminal 1 (Backend):**
   ```powershell
   .\backend\.venv\Scripts\Activate.ps1
   uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
   ```
2. **Terminal 2 (Frontend):**
   ```powershell
   cd frontend\frontend
   npm install
   npm run dev
   ```
   Frontend berjalan di `http://localhost:5173`.
