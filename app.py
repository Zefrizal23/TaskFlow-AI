import os
from datetime import datetime
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from supabase import create_client
from services.gemini_agent import generate_plan_from_brief

load_dotenv()
app = Flask(__name__)
ALLOWED_PRIORITIES = {"high", "medium", "low"}
ALLOWED_STATUSES = {"todo", "in_progress", "done"}

def get_supabase():
    url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_KEY", "").strip()
    if not url or not key:
        return None
    return create_client(url, key)

@app.get("/")
def index():
    return render_template("index.html")

@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "service": "taskflow-ai"})

@app.get("/api/tasks")
def read_tasks():
    sb = get_supabase()
    if sb is None:
        return jsonify({"tasks": [], "warning": "Supabase belum dikonfigurasi"}), 200

    project_id = request.args.get("project_id") or os.getenv("DEMO_PROJECT_ID", "")
    query = sb.table("tasks").select("*").order("due_date", desc=False)
    if project_id:
        query = query.eq("project_id", project_id)

    result = query.execute()
    return jsonify({"tasks": result.data or []})

@app.post("/api/plan/draft")
def draft_plan():
    data = request.get_json(silent=True) or {}
    brief = str(data.get("brief", "")).strip()
    deadline = str(data.get("deadline", "")).strip()
    project_name = str(data.get("project_name", "Proyek Freelance")).strip() or "Proyek Freelance"

    if not brief:
        return jsonify({"error": "Brief wajib diisi."}), 400

    try:
        datetime.strptime(deadline, "%Y-%m-%d")
    except ValueError:
        return jsonify({"error": "Format deadline harus YYYY-MM-DD."}), 400

    try:
        plan = generate_plan_from_brief(brief=brief, deadline=deadline, project_name=project_name)
        return jsonify({"draft": plan, "requires_approval": True})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

@app.post("/api/plan/approve-save")
def approve_and_save():
    data = request.get_json(silent=True) or {}
    if data.get("approved") is not True:
        return jsonify({"error": "Penyimpanan ditolak: human approval belum diberikan."}), 400

    project_name = str(data.get("project_name", "")).strip()
    project_brief = str(data.get("project_brief", "")).strip()
    deadline = str(data.get("deadline", "")).strip()
    tasks = data.get("tasks")

    if not project_name or not project_brief or not isinstance(tasks, list) or len(tasks) == 0:
        return jsonify({"error": "Data proyek atau daftar tugas tidak valid."}), 400

    validated_tasks = []
    for item in tasks:
        task_name = str(item.get("task_name", "")).strip()
        if not task_name:
            return jsonify({"error": "Setiap tugas wajib memiliki task_name."}), 400

        priority = str(item.get("priority", "medium")).lower()
        if priority not in ALLOWED_PRIORITIES:
            priority = "medium"

        try:
            estimated_days = max(1, int(item.get("estimated_days", 1)))
        except (TypeError, ValueError):
            estimated_days = 1

        validated_tasks.append({
            "task_name": task_name,
            "description": str(item.get("description", "")).strip(),
            "priority": priority,
            "estimated_days": estimated_days,
            "due_date": str(item.get("due_date", deadline)).strip() or deadline,
            "status": "todo",
        })

    sb = get_supabase()
    if sb is None:
        return jsonify({"error": "SUPABASE_URL / SUPABASE_KEY belum diatur."}), 500

    project_resp = sb.table("projects").insert({
        "project_name": project_name,
        "project_brief": project_brief,
        "deadline": deadline,
        "status": "active",
    }).execute()

    project_id = project_resp.data[0]["id"]
    for t in validated_tasks:
        t["project_id"] = project_id

    tasks_resp = sb.table("tasks").insert(validated_tasks).execute()
    return jsonify({
        "saved": True,
        "project_id": project_id,
        "tasks_count": len(tasks_resp.data or []),
    }), 201

@app.patch("/api/tasks/<task_id>")
def update_task_status(task_id):
    data = request.get_json(silent=True) or {}
    status = str(data.get("status", "")).lower()
    if status not in ALLOWED_STATUSES:
        return jsonify({"error": "Status tidak valid."}), 400

    sb = get_supabase()
    if sb is None:
        return jsonify({"error": "Supabase belum dikonfigurasi."}), 500

    resp = sb.table("tasks").update({"status": status}).eq("id", task_id).execute()
    return jsonify({"task": resp.data[0] if resp.data else None})

if __name__ == "__main__":
    app.run(debug=True, port=5000)