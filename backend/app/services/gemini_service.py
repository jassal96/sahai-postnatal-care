"""Gemini Flash for conversation only. Risk is never assigned here."""

from __future__ import annotations

import json
import os

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.database import Encounter, RiskPrediction, Vital
from app.models.schemas import ChatResponse, EvidenceChunk
from app.services.event_service import append_event
from app.services.rag_service import get_rag
from app.services.usage_meter import BudgetExceeded, estimate_cost, guard_and_meter, summarize_usage

SYSTEM_RULES = """You are SahAI, a guideline-grounded conversational assistant for frontline postnatal workers.
You are NOT a diagnostic engine. A local classifier already produced the risk level. Never override it.
Rules:
- Only use the retrieved WHO guideline evidence for clinical guidance.
- Do not invent medical recommendations, drug doses, or citations.
- If evidence is insufficient, say so clearly.
- Do not diagnose. Do not say the mother is definitely safe or definitely has a disease.
- Do not say no medical attention is required.
- Recommend human clinical review when risk is mid or high, or when symptoms are unclear.
- Speak plainly for ASHA/ANM workers. Hindi/English mix is acceptable if the user writes that way.
- Remind the worker that SahAI is a second opinion and escalation aid, not a replacement for clinical judgment.
"""


def _fallback_reply(risk_level: str | None, evidence: list[dict], reason: str) -> str:
    ev_text = " ".join(c.get("text", "")[:280] for c in evidence[:2]) or (
        "WHO postnatal guidance emphasises prompt assessment of danger signs such as heavy bleeding, "
        "fever, severe headache, convulsions, and fast or difficult breathing."
    )
    risk = (risk_level or "unknown").upper()
    if risk_level == "high":
        action = (
            "The local classifier marked HIGH RISK. Escalate now using your facility protocol. "
            "Do not wait for a cloud explanation. Arrange urgent clinical review."
        )
    elif risk_level == "mid":
        action = (
            "The local classifier marked MID RISK. Continue assessment, watch for danger signs, "
            "and refer according to local protocol if symptoms worsen."
        )
    else:
        action = (
            "The local classifier marked LOW RISK. This does not mean the mother is medically safe. "
            "Continue routine postnatal checks and seek care if danger signs appear."
        )
    return (
        f"{action}\n\nRetrieved WHO-aligned evidence (local fallback; Gemini unavailable: {reason}):\n{ev_text}\n\n"
        "SahAI does not diagnose. Follow human clinical review when needed."
    )


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def chat(db: Session, encounter_id: str, message: str, actor_id: str) -> ChatResponse:
    settings = get_settings()
    encounter = db.get(Encounter, encounter_id)
    if not encounter:
        raise ValueError("Encounter not found")

    pred = (
        db.query(RiskPrediction)
        .filter(RiskPrediction.encounter_id == encounter_id)
        .order_by(RiskPrediction.created_at.desc())
        .first()
    )
    vital = (
        db.query(Vital)
        .filter(Vital.encounter_id == encounter_id)
        .order_by(Vital.captured_at.desc())
        .first()
    )
    risk_level = pred.risk_level if pred else None
    vitals_summary = None
    if vital:
        vitals_summary = {
            "age": vital.age,
            "systolic_bp": vital.systolic_bp,
            "diastolic_bp": vital.diastolic_bp,
            "blood_sugar": vital.blood_sugar,
            "body_temperature": vital.body_temperature,
            "heart_rate": vital.heart_rate,
        }

    query = f"{message} risk {risk_level} bp fever bleeding postnatal"
    chunks = get_rag().retrieve(query, k=4)
    append_event(
        db,
        encounter_id=encounter_id,
        event_type="GUIDELINE_RETRIEVED",
        source="local_rag",
        actor_id=actor_id,
        payload={"chunk_ids": [c["chunk_id"] for c in chunks], "query": message[:200]},
    )
    evidence = [
        EvidenceChunk(
            chunk_id=c["chunk_id"],
            section=c.get("section", ""),
            source=c.get("source", ""),
            snippet=c.get("text", "")[:400],
        )
        for c in chunks
    ]

    usage = summarize_usage(db)
    if usage.circuit_open:
        guard_and_meter(db, input_tokens=0, output_tokens=0, allow=False, reason="circuit_open")
        reply = _fallback_reply(risk_level, chunks, "budget circuit open")
        append_event(
            db,
            encounter_id=encounter_id,
            event_type="CHAT_RESPONDED",
            source="local_fallback",
            actor_id=actor_id,
            payload={"used_gemini": False, "reason": "circuit_open"},
        )
        return ChatResponse(
            reply=reply,
            evidence=evidence,
            used_gemini=False,
            fallback_reason="budget_circuit_open",
            usage_status=usage.status,
        )

    if not settings.gemini_api_key:
        guard_and_meter(db, input_tokens=0, output_tokens=0, allow=False, reason="no_api_key")
        reply = _fallback_reply(risk_level, chunks, "GEMINI_API_KEY not configured")
        append_event(
            db,
            encounter_id=encounter_id,
            event_type="CHAT_RESPONDED",
            source="local_fallback",
            actor_id=actor_id,
            payload={"used_gemini": False, "reason": "no_api_key"},
        )
        return ChatResponse(
            reply=reply,
            evidence=evidence,
            used_gemini=False,
            fallback_reason="gemini_unconfigured",
            usage_status=usage.status,
        )

    prompt = {
        "risk_level_from_local_classifier": risk_level,
        "structured_vitals": vitals_summary,
        "worker_question": message,
        "retrieved_who_passages": [
            {"id": c["chunk_id"], "section": c.get("section"), "text": c.get("text")} for c in chunks
        ],
    }
    user_content = json.dumps(prompt, ensure_ascii=False)
    in_tok = _estimate_tokens(SYSTEM_RULES + user_content)
    try:
        import urllib.request

        body = json.dumps(
            {
                "contents": [
                    {
                        "role": "user",
                        "parts": [{"text": SYSTEM_RULES + "\n\nINPUT:\n" + user_content}],
                    }
                ],
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 512},
            }
        ).encode()
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gemini_model}:generateContent"
        )
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "x-goog-api-key": settings.gemini_api_key})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode())
        text = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
            .strip()
        )
        if not text:
            raise RuntimeError("empty gemini response")
        out_tok = _estimate_tokens(text)
        usage = guard_and_meter(db, input_tokens=in_tok, output_tokens=out_tok, allow=True)
        append_event(
            db,
            encounter_id=encounter_id,
            event_type="CHAT_RESPONDED",
            source="gemini_flash",
            actor_id=actor_id,
            payload={"used_gemini": True, "model": settings.gemini_model, "latency_note": "cloud"},
        )
        return ChatResponse(
            reply=text,
            evidence=evidence,
            used_gemini=True,
            fallback_reason=None,
            usage_status=usage.status,
        )
    except BudgetExceeded as exc:
        reply = _fallback_reply(risk_level, chunks, str(exc.reason))
        append_event(
            db,
            encounter_id=encounter_id,
            event_type="CHAT_RESPONDED",
            source="local_fallback",
            actor_id=actor_id,
            payload={"used_gemini": False, "reason": "budget"},
        )
        return ChatResponse(
            reply=reply,
            evidence=evidence,
            used_gemini=False,
            fallback_reason="budget_exceeded",
            usage_status=exc.usage.status,
        )
    except Exception as exc:
        guard_and_meter(db, input_tokens=0, output_tokens=0, allow=False, reason="gemini_error")
        reply = _fallback_reply(risk_level, chunks, "Gemini request failed")
        append_event(
            db,
            encounter_id=encounter_id,
            event_type="CHAT_RESPONDED",
            source="local_fallback",
            actor_id=actor_id,
            payload={"used_gemini": False, "reason": type(exc).__name__},
        )
        return ChatResponse(
            reply=reply,
            evidence=evidence,
            used_gemini=False,
            fallback_reason="gemini_unavailable",
            usage_status=summarize_usage(db).status,
        )
