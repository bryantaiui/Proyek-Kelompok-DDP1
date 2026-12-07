
// Mengambil dan menampilkan tugas aktif
async function loadTasks() {
  const res = await fetch("/api/tasks");
  const tasks = await res.json();

  const list = document.getElementById("task-list");

  if (!tasks.length) {
    list.innerHTML = "<p>Belum ada tugas aktif.</p>";
    return;
  }

  list.innerHTML = tasks.map((t) => renderTask(t, "active")).join("");
}

// Mengambil dan menampilkan riwayat
async function loadHistory() {
  const res = await fetch("/api/history");
  const tasks = await res.json();

  const list = document.getElementById("history-list");

  if (!tasks.length) {
    list.innerHTML = "<p>Belum ada riwayat tugas.</p>";
    return;
  }

  list.innerHTML = tasks.map((t) => renderTask(t, "history")).join("");
}

// Membuat tampilan satu task
function renderTask(t, location) {
  const isCompleted = Boolean(t.completed);

  const deadlineLabel =
    t.deadline_status === "overdue"
      ? "OVERDUE"
      : t.deadline_status === "critical"
      ? `KRITIS — ${t.hours_left} jam ${t.minutes_left} menit lagi`
      : t.deadline_status === "warning"
      ? `WASPADA — ${t.hours_left} jam ${t.minutes_left} menit lagi`
      : t.deadline_status === "safe"
      ? `AMAN — ${t.hours_left} jam ${t.minutes_left} menit lagi`
      : t.deadline_status === "normal"
      ? `${t.hours_left} jam ${t.minutes_left} menit lagi`
      : "Deadline tidak diketahui";

  const statusLabel =
    location === "history"
      ? isCompleted
        ? "SELESAI"
        : "OVERDUE — BELUM SELESAI"
      : "";

  return `
    <div class="task-item ${isCompleted ? "done" : ""} deadline-${t.deadline_status}">
      <div>
        <span class="badge ${t.monster_tier}">
          ${t.monster_tier} (${t.priority_score})
        </span>

        <strong>${t.name}</strong>
        ${t.course ? `· ${t.course}` : ""}

        <div style="font-size: 13px; color: #555; margin-top: 4px;">
          Bobot: ${t.grade_weight}% · Kesulitan: ${t.difficulty}/5
          · Deadline: ${t.deadline.replace("T", " ")}
          · <em>${t.recommendation}</em>
        </div>

        <div class="deadline-label">
          ${location === "history" ? statusLabel : deadlineLabel}
        </div>
      </div>

      <div class="actions">
        ${
          location === "active"
            ? `<button onclick="toggleTask(${t.id})">Kalahkan</button>`
            : isCompleted
            ? `<button onclick="toggleTask(${t.id})">Aktifkan</button>`
            : ""
        }

        <button onclick="deleteTask(${t.id})">Hapus</button>
      </div>
    </div>
  `;
}

// Memuat kedua daftar sekaligus
async function refreshTasks() {
  await Promise.all([loadTasks(), loadHistory()]);
}

// Kalahkan atau aktifkan kembali task
async function toggleTask(id) {
  const res = await fetch(`/api/tasks/${id}/toggle`, {
    method: "POST",
  });

  if (!res.ok) {
    alert("Gagal mengubah status tugas.");
    return;
  }

  await refreshTasks();
}

// Hapus task secara permanen setelah konfirmasi
async function deleteTask(id) {
  if (!confirm("Yakin ingin menghapus tugas ini secara permanen?")) {
    return;
  }

  const res = await fetch(`/api/tasks/${id}`, {
    method: "DELETE",
  });

  if (!res.ok) {
    alert("Gagal menghapus tugas.");
    return;
  }

  await refreshTasks();
}

// Form tambah tugas
document.getElementById("task-form").addEventListener("submit", async (e) => {
  e.preventDefault();

  const payload = {
    name: document.getElementById("name").value,
    course: document.getElementById("course").value,
    grade_weight: parseFloat(
      document.getElementById("grade_weight").value || 0
    ),
    difficulty: parseInt(
      document.getElementById("difficulty").value || 3,
      10
    ),
    deadline: document.getElementById("deadline").value,
  };

  const res = await fetch("/api/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    const error = await res.json();
    alert(error.error || "Gagal menambahkan tugas.");
    return;
  }

  e.target.reset();
  await refreshTasks();
});

// Inisialisasi dan auto-refresh
refreshTasks();
setInterval(refreshTasks, 60 * 1000);
