"""Priority Engine — FocusFlow / Homework Monster Game (Daffa + hardened integration)."""

from datetime import datetime


def calculate_urgency(deadline: str, now: datetime) -> float:
    """Menghitung nilai urgensi berdasarkan waktu menuju deadline."""
    try:
        deadline_date = datetime.fromisoformat(deadline)
        days_left = (deadline_date - now).total_seconds() / 86400

        if days_left <= 0:
            return 1.0
        elif days_left <= 1:
            return 0.8
        elif days_left <= 3:
            return 0.6
        elif days_left <= 7:
            return 0.4
        else:
            return 0.2

    except (ValueError, TypeError):
        # Deadline tidak valid: gunakan urgensi terendah.
        return 0.2


def get_deadline_status(deadline: str, now: datetime | None = None) -> dict:
    """Menentukan status deadline berdasarkan sisa waktu."""
    now = now or datetime.now()

    try:
        deadline_date = datetime.fromisoformat(deadline)
        seconds_left = (deadline_date - now).total_seconds()

        if seconds_left <= 0:
            status = "overdue"
        elif seconds_left < 6 * 3600:
            status = "critical"
        elif seconds_left < 12 * 3600:
            status = "warning"
        elif seconds_left <= 24 * 3600:
            status = "safe"
        else:
            status = "normal"

        remaining_seconds = max(0, int(seconds_left))
        hours_left = remaining_seconds // 3600
        minutes_left = (remaining_seconds % 3600) // 60

        return {
            "deadline_status": status,
            "hours_left": hours_left,
            "minutes_left": minutes_left,
        }

    except (ValueError, TypeError):
        return {
            "deadline_status": "unknown",
            "hours_left": None,
            "minutes_left": None,
        }


def evaluate_task(task: dict, now: datetime | None = None) -> dict:
    """Menghitung priority score, tier monster, dan rekomendasi."""
    now = now or datetime.now()

    try:
        weight = float(task.get("grade_weight") or 0)
    except (TypeError, ValueError):
        weight = 0.0
    try:
        difficulty = int(task.get("difficulty") or 1)
    except (TypeError, ValueError):
        difficulty = 1

    urgency = calculate_urgency(task.get("deadline"), now)
    deadline_info = get_deadline_status(task.get("deadline"), now)

    score = round(
        (40 * weight / 100)
        + (30 * difficulty / 5)
        + (30 * urgency),
        2
    )

    try:
        deadline_date = datetime.fromisoformat(task["deadline"])
        is_overdue = deadline_date < now
    except (ValueError, TypeError, KeyError):
        is_overdue = False

    if score >= 70:
        monster_tier = "Boss"
    elif score >= 40:
        monster_tier = "Elite"
    else:
        monster_tier = "Minion"

    if is_overdue:
        recommendation = "Terlambat - segera selesaikan"
    elif score >= 70:
        recommendation = "Kerjakan sekarang"
    elif score >= 40:
        recommendation = "Kerjakan hari ini"
    else:
        recommendation = "Bisa dikerjakan nanti"

    enriched = dict(task)
    enriched["priority_score"] = score
    enriched["monster_tier"] = monster_tier
    enriched["recommendation"] = recommendation
    enriched["is_overdue"] = is_overdue
    enriched.update(deadline_info)

    return enriched


def rank_tasks(tasks: list[dict], now: datetime | None = None) -> list[dict]:
    """Mengurutkan tugas berdasarkan deadline dan priority score."""
    now = now or datetime.now()

    evaluated = [evaluate_task(task, now=now) for task in tasks]

    def sorting_key(task):
        status = task.get("deadline_status")

        # Task selesai berada paling bawah.
        if task.get("completed", 0):
            return (3, 0, "")

        # Task terlambat mendapat prioritas paling atas.
        if status == "overdue":
            return (-1, -task["priority_score"], task.get("deadline", ""))

        # Deadline maksimal 24 jam: urutkan dari sisa waktu terkecil.
        if status in ("critical", "warning", "safe"):
            remaining_minutes = (
                task["hours_left"] * 60 + task["minutes_left"]
            )
            return (0, remaining_minutes, "")

        # Deadline lebih dari 24 jam: Priority Score tertinggi dahulu.
        return (1, -task["priority_score"], task.get("deadline", ""))

    return sorted(evaluated, key=sorting_key)
