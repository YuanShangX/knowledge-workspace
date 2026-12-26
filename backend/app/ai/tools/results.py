"""Bound context size without cutting JSON, and only link to actual business records."""

import json


def result_link(name: str, result) -> dict | None:
    if name in {"create_note", "update_note", "summarize_wrong_questions", "generate_review"}:
        return {"kind": "note", "id": result["id"]}
    if name in {"generate_questions", "save_questions"}:
        if result["paper_id"]:
            return {"kind": "paper", "id": result["paper_id"]}
        ids = [q["id"] for q in result["questions"]]
        return {"kind": "question", "id": ids[0], "remaining": ids[1:]}
    if name in {"create_task", "complete_task"}:
        return {"kind": "task", "id": result["id"], "date": str(result["scheduled_date"])}
    if name == "create_study_plan":
        return {"kind": "plan", "id": result["id"]}
    if name == "grade_homework":
        return {"kind": "grading", "id": result["id"]}
    destinations = {
        "start_focus_timer": "focus",
        "get_study_record": "focus",
        "get_knowledge_state": "knowledge",
        "update_knowledge_state": "knowledge",
        "save_grading_to_wrong_book": "wrong",
        "list_wrong_questions": "wrong",
        "get_exam_info": "exams",
        "get_school_info": "schools",
        "list_tasks": "tasks",
    }
    if name in destinations:
        return {"kind": destinations[name]}
    return None


def dump(value):
    return json.dumps(value, default=str, ensure_ascii=False, separators=(",", ":"))


def for_model(result, limit: int = 14000) -> str:
    text = dump(result)
    if len(text) <= limit:
        return text
    if isinstance(result, list):
        result = {"items": result}
    if isinstance(result, dict):
        result = result.copy()
        sizes = {}
        for key, value in result.items():
            if isinstance(value, list):
                sizes[key] = len(value)
                result[key] = list(value)
        result["truncated"] = True
        result["original_counts"] = sizes
        for k in sorted(sizes, key=lambda field: len(dump(result[field])), reverse=True):
            values = result[k]
            result[k] = []
            budget = limit - len(dump(result)) - 2
            for entry in values:
                budget -= len(dump(entry)) + 1
                if budget < 0:
                    break
                result[k].append(entry)
            text = dump(result)
            if len(text) <= limit and (result[k] or not values):
                return text
    return dump(
        {
            "truncated": True,
            "preview": text[: max(0, (limit - 80) // 2)],
            "message": "结果过长，请缩小范围或打开对应页面。",
        }
    )
