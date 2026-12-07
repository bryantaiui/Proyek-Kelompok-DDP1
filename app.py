"""Entry point website (Flask) — menghubungkan Database (Neil), Mekanik (Daffa), dan Desain (Esuhe)."""
import os
import sqlite3
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

load_dotenv()

from database import db
from mechanics import priority

app = Flask(__name__)

# Inisialisasi database saat server dimulai
db.init_db()
db.seed_default_calendar_if_empty()
if not db.get_calendars() and not os.environ.get("SCELE_ICS_FILE"):
    db.seed_sample_if_empty()


def _validate_task_payload(data, partial=False):
    """Validasi payload JSON untuk POST/PUT tugas (mengembalikan tuple (clean_dict, error_msg))."""
    name = data.get("name")
    if name is not None:
        name = str(name).strip()
        if not name:
            return None, "name tidak boleh kosong"
    elif not partial:
        return None, "name dan deadline wajib diisi"

    deadline = data.get("deadline")
    if deadline is not None:
        deadline = str(deadline).strip()
        if not deadline:
            return None, "deadline tidak boleh kosong"
        try:
            datetime.fromisoformat(deadline)
        except ValueError:
            return None, "Format deadline tidak valid"
    elif not partial:
        return None, "name dan deadline wajib diisi"

    course = data.get("course")
    if course is not None:
        course = str(course).strip()
    elif not partial:
        course = ""

    grade_weight = data.get("grade_weight")
    if grade_weight is not None:
        try:
            grade_weight = float(grade_weight)
            if not 0 <= grade_weight <= 100:
                raise ValueError
        except (ValueError, TypeError):
            return None, "Bobot nilai harus antara 0–100"
    elif not partial:
        grade_weight = 5.0

    difficulty = data.get("difficulty")
    if difficulty is not None:
        try:
            difficulty = int(difficulty)
            if difficulty not in range(1, 6):
                raise ValueError
        except (ValueError, TypeError):
            return None, "Kesulitan harus berupa angka 1–5"
    elif not partial:
        difficulty = 3

    return {
        "name": name,
        "course": course,
        "grade_weight": grade_weight,
        "difficulty": difficulty,
        "deadline": deadline,
    }, None


@app.route("/")
def index():
    """Halaman utama (Royal Homework Quest)."""
    return render_template("index.html")


# ---------- REST API Tugas ----------

@app.route("/api/tasks", methods=["GET"])
def api_get_tasks():
    """Auto-sync kalender (jika perlu), ambil semua tugas, lalu urutkan lewat mechanics/priority.py."""
    sync_info = db.sync_scele_if_needed(force=False)
    ranked = priority.rank_tasks(db.get_all_tasks())
    return jsonify({"tasks": ranked, "sync": sync_info})


@app.route("/api/history", methods=["GET"])
def api_get_history():
    """Mengambil daftar riwayat tugas (sudah dikalahkan di battle atau sudah overdue)."""
    ranked = priority.rank_tasks(db.get_all_tasks())
    history_tasks = [
        t for t in ranked
        if t.get("completed", 0) or t.get("deadline_status") == "overdue"
    ]
    for t in history_tasks:
        t["history_reason"] = "completed" if t.get("completed", 0) else "overdue"
    return jsonify(history_tasks)


@app.route("/api/tasks", methods=["POST"])
def api_add_task():
    """Tambah tugas baru secara manual (terlihat semua pengguna)."""
    data = request.get_json(silent=True) or {}
    clean, err = _validate_task_payload(data, partial=False)
    if err:
        return jsonify({"error": err}), 400

    task = db.add_task(
        name=clean["name"],
        course=clean["course"],
        grade_weight=clean["grade_weight"],
        difficulty=clean["difficulty"],
        deadline=clean["deadline"],
        submitted=bool(data.get("submitted", False)),
        source="manual",
    )
    return jsonify(priority.evaluate_task(task)), 201


@app.route("/api/tasks/<int:task_id>", methods=["PUT"])
def api_update_task(task_id):
    """Edit nama, matkul, bobot nilai, tingkat kesulitan, atau deadline suatu tugas."""
    data = request.get_json(silent=True) or {}
    clean, err = _validate_task_payload(data, partial=True)
    if err:
        return jsonify({"error": err}), 400

    task = db.update_task(
        task_id,
        name=clean["name"],
        course=clean["course"],
        grade_weight=clean["grade_weight"],
        difficulty=clean["difficulty"],
        deadline=clean["deadline"],
    )
    if task is None:
        return jsonify({"error": "Tugas tidak ditemukan"}), 404
    return jsonify(priority.evaluate_task(task))


@app.route("/api/tasks/<int:task_id>/toggle", methods=["POST"])
def api_toggle_task(task_id):
    """Tandai bos selesai/kalah atau aktifkan kembali."""
    task = db.toggle_complete(task_id)
    if task is None:
        return jsonify({"error": "Tugas tidak ditemukan"}), 404
    return jsonify(priority.evaluate_task(task))


@app.route("/api/tasks/<int:task_id>/complete", methods=["POST"])
def api_complete_task(task_id):
    """Tandai bos telah dikalahkan (completed = 1) di database."""
    task = db.mark_completed(task_id, completed=1)
    if task is None:
        return jsonify({"error": "Tugas tidak ditemukan"}), 404
    return jsonify(priority.evaluate_task(task))


@app.route("/api/tasks/<int:task_id>/submit", methods=["POST"])
def api_submit_task(task_id):
    """Toggle status submitted (untuk tugas manual atau menguji efek Serangan Terakhir)."""
    task = db.toggle_submitted(task_id)
    if task is None:
        return jsonify({"error": "Tugas tidak ditemukan"}), 404
    return jsonify(priority.evaluate_task(task))


@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
def api_delete_task(task_id):
    """Hapus tugas dari database."""
    if not db.delete_task(task_id):
        return jsonify({"error": "Tugas tidak ditemukan"}), 404
    return jsonify({"deleted": True})


# ---------- REST API Sumber Kalender (.ics) ----------

@app.route("/api/calendars", methods=["GET"])
def api_get_calendars():
    return jsonify(db.get_calendars())


@app.route("/api/calendars", methods=["POST"])
def api_add_calendar():
    """Tambahkan link .ics baru (Google Calendar, Apple Calendar, SCELE, dll) langsung dari web."""
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    url = (data.get("url") or "").strip()
    filter_mode = data.get("filter_mode", "tasks_only")
    if not name or not url:
        return jsonify({"error": "Nama kalender dan URL .ics wajib diisi"}), 400
    try:
        cal = db.add_calendar(name=name, url=url, filter_mode=filter_mode)
    except sqlite3.IntegrityError:
        return jsonify({"error": "URL kalender tersebut sudah terdaftar"}), 409
    sync_info = db.sync_scele_if_needed(force=True)
    return jsonify({"calendar": cal, "sync": sync_info}), 201


@app.route("/api/calendars/<int:cal_id>", methods=["DELETE"])
def api_delete_calendar(cal_id):
    if not db.delete_calendar(cal_id):
        return jsonify({"error": "Kalender tidak ditemukan"}), 404
    return jsonify({"deleted": True})


@app.route("/api/sync", methods=["POST"])
def api_sync_scele():
    """Paksa sinkronisasi semua kalender .ics + status submit sekarang juga."""
    result = db.sync_scele_if_needed(force=True)
    status = 500 if "error" in result else 200
    return jsonify(result), status


@app.route("/api/sync/submissions", methods=["POST"])
def api_sync_submissions():
    """Cek status submit di SCELE secara cepat untuk membuka Serangan Terakhir pada bos."""
    result = db.sync_scele_submissions()
    status = 500 if "error" in result else 200
    return jsonify(result), status


if __name__ == "__main__":
    # Pakai port 5001 agar tidak bentrok dengan AirPlay Receiver macOS di port 5000
    port = int(os.environ.get("PORT", 5001))
    app.run(debug=True, host="127.0.0.1", port=port)
