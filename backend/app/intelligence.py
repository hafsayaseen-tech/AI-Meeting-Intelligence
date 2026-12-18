import json
import os
import re
import urllib.request

GROUPS = (
    "discussion", "decisions", "actions",
    "risks", "questions", "topics"
)

def item(seg):
    return {
        "text": seg["text"],
        "evidence": seg["text"],
        "segment_id": seg["id"],
        "start": seg["start_time"]
    }

def local_extract(segments):
    result = {k: [] for k in GROUPS}

    for seg in segments:
        text = seg["text"].strip()
        row = item(seg)

        if re.search(r"\b(we agreed|we decided|we approved)\b", text, re.I):
            result["decisions"].append(row)

        if re.search(r"\b(i will|i'll|action item|assigned to)\b", text, re.I):
            deadline = re.search(
                r"\b(?:by|before|due)\s+(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|tomorrow|today)",
                text, re.I
            )
            owner = seg["speaker"] if re.search(
                r"\b(i will|i'll)\b", text, re.I
            ) else "Unspecified"

            result["actions"].append({
                **row,
                "owner": owner,
                "deadline": deadline.group(1) if deadline else "Unspecified"
            })

        if re.search(r"\b(risk|concern|blocker|delay)\b", text, re.I):
            result["risks"].append(row)

        if text.endswith("?"):
            result["questions"].append(row)

    result["discussion"] = [item(s) for s in segments[:5]]
    result["summary"] = " ".join(s["text"] for s in segments[:3])
    result["method"] = "Local extractive preview"

    return result

def validate(raw, segments):
    byid = {s["id"]: s for s in segments}
    result = {k: [] for k in GROUPS}

    for group in GROUPS:
        for row in raw.get(group, []):
            seg = byid.get(str(row.get("segment_id", "")))

            if not seg:
                continue

            evidence = str(row.get("evidence", "")).strip()

            if not evidence or evidence.casefold() not in seg["text"].casefold():
                continue

            value = item(seg)
            value["text"] = evidence
            value["evidence"] = evidence

            if group == "actions":
                value["owner"] = seg["speaker"] if re.search(r"\b(i will|i'll)\b", evidence, re.I) else "Unspecified"
                value["deadline"] = "Unspecified"

            result[group].append(value)

    return result
def extract(segments):
    fallback = local_extract(segments)
    key = os.getenv("LLM_API_KEY", "")

    if not key or not segments:
        return fallback

    result = {k: [] for k in GROUPS}

    try:
        for offset in range(0, len(segments), 15):
            batch = segments[offset:offset + 15]

            rows = [
                {
                    "id": i + 1,
                    "speaker": s["speaker"],
                    "text": s["text"]
                }
                for i, s in enumerate(batch)
            ]

            prompt = (
                "Analyze the meeting transcript. "
                "Return only a JSON object with keys: "
                "discussion, decisions, actions, risks, "
                "questions, topics. Each value must be "
                "an array of relevant numeric segment IDs. "
                "Use only provided IDs. Do not invent facts. "
                "Use empty arrays when nothing is identified."
            )

            payload = {
                "model": os.getenv("LLM_MODEL", "qwen2.5:3b"),
                "temperature": 0,
                "max_tokens": 350,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": prompt},
                    {
                        "role": "user",
                        "content": json.dumps(rows)
                    }
                ]
            }

            url = os.getenv(
                "LLM_BASE_URL",
                "http://localhost:11434/v1"
            ).rstrip("/") + "/chat/completions"

            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode(),
                headers={
                    "Authorization": "Bearer " + key,
                    "Content-Type": "application/json"
                }
            )

            with urllib.request.urlopen(req, timeout=180) as r:
                raw = json.loads(
                    json.load(r)["choices"][0]["message"]["content"]
                )

            checked = {k: [] for k in GROUPS}

            for group in GROUPS:
                values = raw.get(group, [])
                if not isinstance(values, list):
                    continue

                for value in values:
                    if not str(value).isdigit():
                        continue

                    index = int(value) - 1

                    if 0 <= index < len(batch):
                        seg = batch[index]
                        checked[group].append({
                            "segment_id": seg["id"],
                            "evidence": seg["text"]
                        })

            validated = validate(checked, batch)

            for group in GROUPS:
                result[group].extend(validated[group])

        model_items = sum(len(result[k]) for k in GROUPS)

        for group in GROUPS:
            if not result[group] or group == "actions":
                existing = {
                    row["segment_id"]: row
                    for row in result[group]
                }
                for row in fallback[group]:
                    existing[row["segment_id"]] = row
                result[group] = list(existing.values())

        result["summary"] = " ".join(
            row["text"] for row in result["discussion"][:5]
        ) or fallback["summary"]
        result["decisions"] = fallback["decisions"]
        result["actions"] = [row for row in result["actions"] if not row["text"].strip().endswith("?")]
        result["method"] = (
            "Ollama AI extraction with evidence validation and local fallback"
            if model_items
            else "Local extraction fallback"
        )

        return result

    except Exception:
        fallback["method"] = "Local extraction fallback - LLM unavailable"
        return fallback