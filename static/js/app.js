let currentDraft = null;
let currentBrief = "";

const briefForm = document.getElementById("brief-form");
const approvalSection = document.getElementById("approval-section");
const draftList = document.getElementById("draft-list");
const approveBtn = document.getElementById("approve-btn");
const rejectBtn = document.getElementById("reject-btn");
const refreshBtn = document.getElementById("refresh-btn");
const taskDashboard = document.getElementById("task-dashboard");

function renderDraft(tasks) {
  draftList.innerHTML = "";
  tasks.forEach((task, idx) => {
    const row = document.createElement("div");
    row.className = "draft-item";
    row.innerHTML = `
      <strong>${idx + 1}. ${task.task_name}</strong>
      <div>Prioritas: ${task.priority} | Estimasi: ${task.estimated_days} hari | Due: ${task.due_date}</div>
      <p>${task.description || ""}</p>
    `;
    draftList.appendChild(row);
  });
}

async function loadTasks() {
  const res = await fetch("/api/tasks");
  const data = await res.json();
  taskDashboard.innerHTML = "";
  (data.tasks || []).forEach((t) => {
    const li = document.createElement("li");
    li.innerHTML = `
      <span><strong>${t.task_name}</strong> (${t.priority}) — <em>${t.status}</em></span>
      <select data-id="${t.id}" class="status-select">
        <option value="todo" ${t.status === "todo" ? "selected" : ""}>todo</option>
        <option value="in_progress" ${t.status === "in_progress" ? "selected" : ""}>in_progress</option>
        <option value="done" ${t.status === "done" ? "selected" : ""}>done</option>
      </select>
    `;
    taskDashboard.appendChild(li);
  });
}

briefForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  currentBrief = document.getElementById("brief").value.trim();
  const payload = {
    project_name: document.getElementById("project-name").value.trim(),
    deadline: document.getElementById("deadline").value,
    brief: currentBrief,
  };

  const res = await fetch("/api/plan/draft", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    alert(data.error || "Gagal membuat draft.");
    return;
  }

  currentDraft = data.draft;
  renderDraft(currentDraft.tasks || []);
  approvalSection.classList.remove("hidden");
});

approveBtn.addEventListener("click", async () => {
  if (!currentDraft) return;
  const res = await fetch("/api/plan/approve-save", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      approved: true,
      project_name: currentDraft.project_name,
      project_brief: currentBrief,
      deadline: currentDraft.deadline,
      tasks: currentDraft.tasks,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    alert(data.error || "Gagal menyimpan.");
    return;
  }
  currentDraft = null;
  approvalSection.classList.add("hidden");
  await loadTasks();
});

rejectBtn.addEventListener("click", () => {
  currentDraft = null;
  draftList.innerHTML = "";
  approvalSection.classList.add("hidden");
});

taskDashboard.addEventListener("change", async (e) => {
  if (!e.target.classList.contains("status-select")) return;
  const id = e.target.dataset.id;
  const status = e.target.value;
  await fetch(`/api/tasks/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  });
});

refreshBtn.addEventListener("click", loadTasks);
loadTasks();