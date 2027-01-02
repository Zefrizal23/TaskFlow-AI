import json
import os
from google import genai
from google.genai import types

def _get_client():
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY belum diatur di .env")
    return genai.Client(api_key=api_key)

PROPOSE_PLAN_TOOL = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="propose_plan",
            description="Menyusun daftar tugas terstruktur dan jadwal awal dari brief proyek untuk ditinjau pengguna.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "project_name": {"type": "STRING"},
                    "deadline": {"type": "STRING"},
                    "tasks": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "task_name": {"type": "STRING"},
                                "description": {"type": "STRING"},
                                "priority": {"type": "STRING"},
                                "estimated_days": {"type": "INTEGER"},
                                "due_date": {"type": "STRING"},
                            },
                            "required": [
                                "task_name",
                                "description",
                                "priority",
                                "estimated_days",
                                "due_date",
                            ],
                        },
                    },
                },
                "required": ["project_name", "deadline", "tasks"],
            },
        )
    ]
)


def generate_plan_from_brief(brief: str, deadline: str, project_name: str = "Proyek Freelance") -> dict:
    client = _get_client()
    prompt = (
        f"Nama proyek: {project_name}\n"
        f"Deadline: {deadline}\n"
        f"Brief klien/pengguna: {brief}\n"
        "Pecah brief menjadi tugas yang realistis, urutkan prioritas (high/medium/low), "
        "beri estimasi hari, lalu panggil function propose_plan."
    )

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[PROPOSE_PLAN_TOOL],
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(
                    mode="ANY",
                    allowed_function_names=["propose_plan"],
                )
            ),
            temperature=0.2,
        ),
    )

    for part in response.candidates[0].content.parts:
        if part.function_call and part.function_call.name == "propose_plan":
            args = dict(part.function_call.args)
            return {
                "tool_called": "propose_plan",
                "project_name": args.get("project_name", project_name),
                "deadline": args.get("deadline", deadline),
                "tasks": list(args.get("tasks", [])),
            }

    raw_text = response.text or ""
    return {
        "tool_called": None,
        "project_name": project_name,
        "deadline": deadline,
        "tasks": [],
        "raw_note": json.dumps({"fallback_text": raw_text}),
    }