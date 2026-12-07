
from datetime import datetime
from mechanics.priority import evaluate_task, rank_tasks

now = datetime(2026, 11, 29, 10, 0)

tasks = [
    {
        "id": 1,
        "name": "Tugas aktif deadline besok",
        "grade_weight": 10.0,
        "difficulty": 3,
        "deadline": "2026-11-30T23:59:00",
        "completed": 0
    },
    {
        "id": 2,
        "name": "Tugas aktif deadline terlewat",
        "grade_weight": 10.0,
        "difficulty": 3,
        "deadline": "2026-11-28T23:59:00",
        "completed": 0
    },
    {
        "id": 3,
        "name": "Tugas selesai",
        "grade_weight": 100.0,
        "difficulty": 5,
        "deadline": "2026-11-29T12:00:00",
        "completed": 1
    }
]

results = rank_tasks(tasks, now=now)

print("=== HASIL PENGUJIAN ===")

for task in results:
    print(
        task["name"],
        "| Score:", task["priority_score"],
        "| Tier:", task["monster_tier"],
        "| Rekomendasi:", task["recommendation"]
    )

# Pemeriksaan otomatis
assert results[0]["id"] == 2, "Tugas overdue seharusnya di urutan pertama."
assert results[-1]["id"] == 3, "Tugas selesai seharusnya di urutan terakhir."

overdue = evaluate_task(tasks[1], now=now)
assert overdue["priority_score"] == 52

print("\nSemua pengujian berhasil!")
