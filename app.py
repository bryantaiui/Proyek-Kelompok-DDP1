
"""Entry point website Flask."""
from flask import Flask, jsonify, render_template, request
from datetime import datetime
from database import db
from mechanics import priority

app = Flask(__name__)

db.init_db()
db.seed_sample_if_empty()


@app.route("/")
def index():
    return render_template("index.html")


# ---------- REST API ----------

@app.route("/api/tasks", methods=["GET"])
def api_get_tasks():
    """Mengambil tugas aktif yang belum overdue."""
    raw_tasks = db.get_all_tasks()
    evaluated = [priority.evaluate_task(task) for task in raw_tasks]

    active_tasks = [
        task for task in evaluated
        if not task.get("completed", 0)
        and task.get("deadline_status") != "overdue"
    ]

    ranked = priority.rank_tasks(active_tasks)
    return jsonify(ranked)


@app.route("/api/history", methods=["GET"])
def api_get_history():
    """Mengambil tugas selesai dan overdue."""
    raw_tasks = db.get_all_tasks()
    evaluated = [priority.evaluate_task(task) for task in raw_tasks]

    history_tasks = [
        task for task in evaluated
        if task.get("completed", 0)
        or task.get("deadline_status") == "overdue"
    ]

    # Tandai alasan task masuk riwayat.
    for task in history_tasks:
        task["history_reason"] = (
            "completed" if task.get("completed", 0)
            else "overdue"
        )

    return jsonify(history_tasks)


@app.route("/api/tasks", methods=["POST"])
def api_add_task():
    data = request.get_json(silent=True) or {}

    name = (data.get("name") or "").strip()
    deadline = (data.get("deadline") or "").strip()
    course = (data.get("course") or "").strip()

    if not name or not deadline:
        return jsonify({"error": "name dan deadline wajib diisi"}), 400

    try:
        datetime.fromisoformat(deadline)
    except ValueError:
        return jsonify({"error": "Format deadline tidak valid"}), 400

    try:
        grade_weight = float(data.get("grade_weight", 0))
        if not 0 <= grade_weight <= 100:
            raise ValueError
    except (ValueError, TypeError):
        return jsonify({"error": "Bobot nilai harus antara 0–100"}), 400

    try:
        difficulty = int(data.get("difficulty", 3))
        if difficulty not in range(1, 6):
            raise ValueError
    except (ValueError, TypeError):
        return jsonify({"error": "Kesulitan harus berupa angka 1–5"}), 400

    task = db.add_task(
        name=name,
        course=course,
        grade_weight=grade_weight,
        difficulty=difficulty,
        deadline=deadline,
    )

    return jsonify(priority.evaluate_task(task)), 201


@app.route("/api/tasks/<int:task_id>/toggle", methods=["POST"])
def api_toggle_task(task_id):
    task = db.toggle_complete(task_id)

    if task is None:
        return jsonify({"error": "Tugas tidak ditemukan"}), 404

    return jsonify(priority.evaluate_task(task))


@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
def api_delete_task(task_id):
    if not db.delete_task(task_id):
        return jsonify({"error": "Tugas tidak ditemukan"}), 404

    return jsonify({"deleted": True})


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
