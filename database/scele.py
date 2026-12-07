"""Pengambil & parser kalender .ics (SCELE, Google Calendar, Apple Calendar, dll) — Area: Database (Neil).

Mengubah event kalender .ics menjadi list of dict yang siap disimpan ke SQLite:
  {"uid", "name", "course", "grade_weight", "difficulty", "deadline", "source"}
"""
import json
import os
import re
import ssl
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

import certifi
from icalendar import Calendar

WIB = timezone(timedelta(hours=7))
SCELE_REST_URL = "https://scele.cs.ui.ac.id/webservice/rest/server.php"

# Event yang menandakan tenggat tugas/ujian (dipakai saat filter_mode == "tasks_only")
_POLA_TUGAS = re.compile(
    r"\b(is due|closes|due|tugas|tp\b|lab\b|kuis|quiz|proyek|project|pr\b|uts|uas|ujian|deadline|exam|homework|assignment)\b",
    re.I,
)
# Event yang BUKAN tugas (jadwal kelas, waktu buka kuis, libur)
_POLA_ABAIKAN = re.compile(r"\b(opens|kelas|kuliah|materi|libur)\b", re.I)


def _bersihkan_nama(nama: str) -> str:
    nama = re.sub(r"\s+(is due|closes|due)$", "", nama.strip(), flags=re.I)
    return re.sub(r"^Pre-Class\s+", "", nama, flags=re.I).strip()


def _bersihkan_matkul(matkul: str | None) -> str:
    if not matkul:
        return ""
    return re.split(r"[-_ ]", matkul.split(",")[0].strip())[0]


def _ke_wib_iso(nilai) -> str:
    """Ubah DTSTART dari .ics menjadi string ISO 8601 WIB tanpa offset."""
    if isinstance(nilai, datetime):
        if nilai.tzinfo is None:
            nilai = nilai.replace(tzinfo=timezone.utc)
        return nilai.astimezone(WIB).strftime("%Y-%m-%dT%H:%M:%S")
    if isinstance(nilai, date):
        return f"{nilai.year:04d}-{nilai.month:02d}-{nilai.day:02d}T23:59:00"
    raise ValueError(f"Format tanggal .ics tidak dikenal: {nilai!r}")


def estimasi_bobot_kesulitan(nama: str) -> tuple[float, int]:
    """Estimasi awal (grade_weight %, difficulty 1-5) untuk tugas dari kalender .ics."""
    n = nama.lower()
    if any(k in n for k in ("proyek", "project", "final")):
        return 25.0, 5
    if any(k in n for k in ("uts", "uas", "ujian", "exam")):
        return 20.0, 5
    if any(k in n for k in ("tp ", "tp-", "tugas", "pr ", "assignment", "homework")):
        return 10.0, 4
    if any(k in n for k in ("lab", "praktikum")):
        return 5.0, 3
    if any(k in n for k in ("kuis", "quiz")):
        return 2.0, 2
    return 5.0, 3


def parse_ics(data: bytes, filter_mode: str = "tasks_only", source_name: str = "scele") -> list[dict]:
    cal = Calendar.from_ical(data)
    hasil = []
    for ev in cal.walk("VEVENT"):
        if ev.get("UID") is None or ev.get("DTSTART") is None:
            continue
        raw_summary = str(ev.get("SUMMARY", "")).strip()
        if not raw_summary:
            continue
        if filter_mode == "tasks_only":
            if _POLA_ABAIKAN.search(raw_summary):
                continue
            if not _POLA_TUGAS.search(raw_summary):
                continue

        kategori = ev.get("CATEGORIES")
        matkul_raw = None
        if kategori is not None:
            cats = kategori if isinstance(kategori, list) else [kategori]
            matkul_raw = ", ".join(str(x) for c in cats for x in getattr(c, "cats", [c]))

        nama = _bersihkan_nama(raw_summary)
        bobot, kesulitan = estimasi_bobot_kesulitan(nama)
        hasil.append({
            "uid": str(ev["UID"]),
            "name": nama,
            "course": _bersihkan_matkul(matkul_raw),
            "grade_weight": bobot,
            "difficulty": kesulitan,
            "deadline": _ke_wib_iso(ev["DTSTART"].dt),
            "source": source_name,
        })
    return hasil


def fetch_ics_url(url: str, filter_mode: str = "tasks_only", source_name: str = "scele", timeout: int = 20) -> list[dict]:
    """Ambil & parse kalender dari URL .ics (mendukung https:// dan webcal://)."""
    clean_url = url.strip()
    if clean_url.startswith("webcal://"):
        clean_url = "https://" + clean_url[len("webcal://"):]
    req = urllib.request.Request(clean_url, headers={"User-Agent": "DDP1-Homework-Monster/1.0"})
    ctx = ssl.create_default_context(cafile=certifi.where())
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        return parse_ics(resp.read(), filter_mode=filter_mode, source_name=source_name)


def fetch_scele_tasks(timeout: int = 20) -> list[dict]:
    """Helper kompatibilitas untuk mengambil dari SCELE_ICS_FILE atau SCELE_ICS_URL di .env."""
    file_path = os.environ.get("SCELE_ICS_FILE")
    if file_path:
        with open(file_path, "rb") as f:
            return parse_ics(f.read())
    url = os.environ.get("SCELE_ICS_URL")
    if not url:
        raise RuntimeError("SCELE_ICS_URL belum diatur di file .env")
    return fetch_ics_url(url, filter_mode="tasks_only", source_name="scele", timeout=timeout)


# ---------- Status pengumpulan via Moodle Web Services REST API ----------

def _moodle_call(token: str, wsfunction: str, extra: dict | None = None, timeout: int = 15):
    """Panggil satu fungsi Moodle Web Service. Moodle sering membalas HTTP 200 berisi error,
    jadi payload {"exception": ...} diubah menjadi RuntimeError (tanpa menyertakan token)."""
    params = {"wstoken": token, "wsfunction": wsfunction, "moodlewsrestformat": "json"}
    if extra:
        params.update(extra)
    url = f"{SCELE_REST_URL}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "DDP1-Homework-Monster/1.0"})
    ctx = ssl.create_default_context(cafile=certifi.where())
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if isinstance(data, dict) and data.get("exception"):
        raise RuntimeError(f"{data.get('errorcode', 'moodle_error')}: {data.get('message', '')}")
    return data


def _kunci(course, name) -> tuple[str, str]:
    """Kunci pencocokan (matkul, nama) yang sudah dinormalisasi & lowercase."""
    return _bersihkan_matkul(course or "").lower(), _bersihkan_nama(name or "").lower()


def fetch_completed_task_ids(token: str, active_tasks: list[dict], timeout: int = 15) -> list[int]:
    """Kembalikan id tugas (dari active_tasks) yang sudah 'submitted' (assignment)
    atau punya minimal satu attempt 'finished' (kuis) di SCELE.

    active_tasks: list of {"id", "uid", "name", "course"} — hanya tugas .ics yang belum selesai.
    """
    if not active_tasks:
        return []

    userid = _moodle_call(token, "core_webservice_get_site_info", timeout=timeout)["userid"]

    # 1) Katalog Moodle: assignment + kuis dari semua matkul yang diikuti (3 request).
    katalog = []  # (jenis, id, kunci_pasangan)
    assign_resp = _moodle_call(token, "mod_assign_get_assignments", timeout=timeout)
    for c in assign_resp.get("courses", []):
        for a in c.get("assignments", []):
            katalog.append(("assign", a["id"], _kunci(c.get("shortname"), a.get("name"))))

    courses = _moodle_call(token, "core_enrol_get_users_courses", {"userid": userid}, timeout=timeout)
    shortname_by_id = {c["id"]: c.get("shortname", "") for c in courses}
    if shortname_by_id:
        quiz_params = {f"courseids[{i}]": cid for i, cid in enumerate(shortname_by_id)}
        quiz_resp = _moodle_call(token, "mod_quiz_get_quizzes_by_courses", quiz_params, timeout=timeout)
        for q in quiz_resp.get("quizzes", []):
            katalog.append(("quiz", q["id"], _kunci(shortname_by_id.get(q.get("course")), q.get("name"))))

    by_pair: dict[tuple[str, str], list] = {}
    by_name: dict[str, list] = {}
    for jenis, mid, pair in katalog:
        by_pair.setdefault(pair, []).append((jenis, mid))
        by_name.setdefault(pair[1], []).append((jenis, mid))

    # 2) Cocokkan tugas aktif -> item Moodle (kunci utama, lalu fallback nama unik).
    task_ids_by_item: dict[tuple[str, int], list[int]] = {}
    for t in active_tasks:
        pair = _kunci(t.get("course"), t.get("name"))
        items = by_pair.get(pair)
        if not items:
            kandidat = by_name.get(pair[1], [])
            items = kandidat if len(kandidat) == 1 else []
        for item in items:
            task_ids_by_item.setdefault(item, []).append(t["id"])

    # 3) Cek status hanya untuk item Moodle yang cocok dengan tugas aktif.
    completed_ids: set[int] = set()
    for (jenis, mid), task_ids in task_ids_by_item.items():
        if completed_ids.issuperset(task_ids):
            continue
        if jenis == "assign":
            resp = _moodle_call(token, "mod_assign_get_submission_status", {"assignid": mid}, timeout=timeout)
            last = resp.get("lastattempt") or {}
            selesai = any(
                (last.get(k) or {}).get("status") == "submitted" for k in ("submission", "teamsubmission")
            )
        else:
            resp = _moodle_call(
                token,
                "mod_quiz_get_user_attempts",
                {"quizid": mid, "userid": userid, "status": "finished"},
                timeout=timeout,
            )
            selesai = len(resp.get("attempts", [])) > 0
        if selesai:
            completed_ids.update(task_ids)

    return sorted(completed_ids)
