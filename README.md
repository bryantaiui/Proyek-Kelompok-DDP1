# Royal Homework Quest — Proyek Kelompok DDP1

Aplikasi web RPG berbasis **Python (Flask) + SQLite** untuk proyek akhir Dasar-Dasar Pemrograman 1 (AI Major, Fasilkom UI). Tugas kuliah dari SCELE (`.ics` & Moodle REST API), kalender eksternal, atau input manual diubah menjadi bos monster yang diurutkan berdasarkan skor prioritas.

## Pembagian Modul Tim

| Peran | Folder / File | Tanggung Jawab |
|---|---|---|
| **Database & Integrasi SCELE** | `database/db.py`, `database/scele.py` | Skema SQLite (`app.db`), CRUD tugas & multi-kalender `.ics`, serta deteksi submit real-time via Moodle REST API |
| **Mekanik & Prioritas** | `mechanics/priority.py`, `test_priority.py` | Perhitungan skor prioritas, tier monster (`Boss`/`Elite`/`Minion`), status urgensi, dan rekomendasi |
| **Desain & Game UI** | `templates/index.html`, `static/` | Tampilan *Royal Homework Quest*, Sync panel, Arena, battle RPG, dan hub Kelola & Riwayat |
| **Server & REST API** | `app.py` | Routing Flask dan endpoint `/api/tasks`, `/api/history`, `/api/calendars`, `/api/sync`, `/api/sync/submissions` |

---

## Cara Menjalankan di Localhost

### 1. Clone & Masuk ke Folder Proyek
```bash
git clone https://github.com/bryantaiui/Proyek-Kelompok-DDP1.git
cd Proyek-Kelompok-DDP1
```

### 2. Buat Virtual Environment & Install Dependensi
**macOS / Linux:**
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

**Windows (PowerShell / CMD):**
```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

### 3. (Opsional) Konfigurasi `.env` untuk Sync SCELE
Jika ingin menyambungkan kalender SCELE dan deteksi submit otomatis:
```bash
cp .env.example .env    # Windows: copy .env.example .env
```
Lalu isi `SCELE_ICS_URL` dan `SCELE_WS_TOKEN` di file `.env`.
> **Catatan:** Langkah ini opsional. Tanpa `.env`, aplikasi tetap berjalan normal menggunakan 3 data tugas contoh otomatis (*sample tasks*).

### 4. Jalankan Server Flask
**macOS / Linux:**
```bash
.venv/bin/python app.py
```

**Windows:**
```powershell
.venv\Scripts\python app.py
```

### 5. Buka di Browser
- **Normal:** `http://127.0.0.1:5001`
- **Mode Demo / Tes (`?tes`, HP bos = 3):** `http://127.0.0.1:5001/?tes`

> **Jika port `5001` sedang dipakai aplikasi lain**, jalankan di port berbeda:
> ```bash
> PORT=5002 .venv/bin/python app.py
> ```
> lalu buka `http://127.0.0.1:5002`. *(Port default menggunakan `5001` agar tidak bentrok dengan AirPlay Receiver macOS di port `5000`.)*

---

## Menjalankan Unit Test Prioritas
```bash
.venv/bin/python test_priority.py
```
