from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import SessionLocal, get_db
from app.core.errors import AppError
from app.core.rate_limit import rate_limit
from app.modules.ai.models import AIConversation, AIJob, AIMessage, AIUsageDaily
from app.modules.ai.provider import (
    AIProviderError,
    AIUnconfiguredError,
    get_ai_provider,
    parse_json_safely,
)
from app.modules.analytics.models import StudyActivity
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.discovery.models import LearningGoal, Skill, UserSkill

router = APIRouter(prefix="/ai", tags=["AI Learning Assistant"])

JOB_TYPES = (
    "learning_plan",
    "concept_explanation",
    "quiz_generation",
    "session_summary",
    "resource_recommendations",
    "knowledge_gaps",
)

BASE_SYSTEM_PROMPT = (
    "You are Zenex AI, a concise, accurate educational assistant helping peer learners master technical "
    "and academic subjects. Base personalization strictly on the learner context provided. Never invent "
    "past activity stats or claim sessions happened if none are listed."
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _today_str() -> str:
    return _utcnow().strftime("%Y-%m-%d")


def _consume_quota(db: Session, user_id: UUID) -> dict[str, int]:
    today = _today_str()
    usage = db.scalar(
        select(AIUsageDaily).where(AIUsageDaily.user_id == user_id, AIUsageDaily.usage_date == today)
    )
    if not usage:
        usage = AIUsageDaily(user_id=user_id, usage_date=today, request_count=0)
        db.add(usage)
        db.flush()
    if usage.request_count >= settings.ai_daily_quota_per_user:
        raise AppError(
            f"Daily AI quota reached ({settings.ai_daily_quota_per_user} requests/day). Resets at 00:00 UTC.",
            status_code=429,
            code="ai_quota_exceeded",
        )
    usage.request_count += 1
    db.commit()
    return {
        "used_today": usage.request_count,
        "daily_limit": settings.ai_daily_quota_per_user,
        "remaining": max(0, settings.ai_daily_quota_per_user - usage.request_count),
    }


def _build_learner_context(db: Session, user_id: UUID) -> str:
    user_skills = db.scalars(
        select(UserSkill).options(joinedload(UserSkill.skill)).where(UserSkill.user_id == user_id)
    ).all()
    goals = db.scalars(select(LearningGoal).where(LearningGoal.user_id == user_id)).all()
    activities = db.scalars(
        select(StudyActivity)
        .where(StudyActivity.user_id == user_id)
        .order_by(StudyActivity.occurred_at.desc())
        .limit(15)
    ).all()

    skill_ids = {a.skill_id for a in activities if a.skill_id}
    skill_map = (
        {s.id: s.name for s in db.scalars(select(Skill).where(Skill.id.in_(skill_ids))).all()}
        if skill_ids
        else {}
    )

    skills_str = ", ".join(f"{us.skill.name} ({us.kind}/{us.proficiency})" for us in user_skills) or "None recorded"
    goals_str = "; ".join(f"{g.title} [{g.status}, {g.progress_pct}%]" for g in goals) or "None recorded"
    acts_str = (
        "; ".join(
            f"{a.title} ({a.duration_minutes}m, skill={skill_map.get(a.skill_id, 'general')}, date={a.occurred_at.strftime('%Y-%m-%d')})"
            for a in activities
        )
        or "No study sessions logged yet"
    )
    return f"Learner Skills: {skills_str}\nLearning Goals: {goals_str}\nRecent Study Sessions: {acts_str}"


def _job_prompt(job_type: str, inputs: dict, learner_context: str) -> tuple[str, bool]:
    topic = str(inputs.get("topic") or "").strip()
    details = str(inputs.get("details") or "").strip()
    difficulty = str(inputs.get("difficulty") or "intermediate")
    count = int(inputs.get("question_count") or 5)

    if job_type == "learning_plan":
        return (
            f"{learner_context}\n\nCreate a practical multi-week personalized learning plan for: '{topic}'. "
            f"Notes: {details or 'None'}. Return JSON with keys: title, summary, weeks (list of {{week, focus, tasks}}).",
            True,
        )
    if job_type == "concept_explanation":
        return (
            f"{learner_context}\n\nExplain the concept '{topic}' clearly at a {difficulty} level. "
            f"Extra context: {details or 'None'}. Include a concise mental model, example, and common pitfall.",
            False,
        )
    if job_type == "quiz_generation":
        return (
            f"Generate {max(1, min(10, count))} {difficulty} multiple-choice questions on '{topic}'. "
            f"Return JSON with key 'questions', each having: question, options (4 strings), answer, explanation.",
            True,
        )
    if job_type == "session_summary":
        return (
            f"{learner_context}\n\nSummarize the learner's real study sessions above focusing on: '{topic or 'all recent study'}'. "
            f"Notes: {details or 'None'}. Return JSON with keys: summary, highlights (list), next_steps (list).",
            True,
        )
    if job_type == "resource_recommendations":
        return (
            f"{learner_context}\n\nRecommend high-quality free study resources for '{topic}'. "
            f"Return JSON with key 'resources', each having: title, type, description, level.",
            True,
        )
    return (
        f"{learner_context}\n\nIdentify likely knowledge gaps strictly based on the learner's goals vs logged study sessions. "
        f"Focus: '{topic or 'overall progress'}'. Return JSON with keys: gaps (list of {{topic, evidence, recommendation}}), summary.",
        True,
    )


def _execute_ai_job(job_id: UUID, db_override) -> None:
    gen = db_override() if db_override else None
    db = next(gen) if gen else SessionLocal()
    try:
        job = db.get(AIJob, job_id)
        if not job:
            return
        job.status = "running"
        job.started_at = _utcnow()
        db.commit()

        context = _build_learner_context(db, job.user_id)
        prompt, json_mode = _job_prompt(job.job_type, job.input_json or {}, context)
        provider = get_ai_provider()
        completion = provider.generate(
            [{"role": "user", "content": prompt}],
            system_prompt=BASE_SYSTEM_PROMPT,
            json_mode=json_mode,
        )
        job.status = "completed"
        job.provider = completion.provider
        job.model = completion.model
        job.result_json = parse_json_safely(completion.content) if json_mode else {"content": completion.content}
        job.completed_at = _utcnow()
        db.commit()
    except (AIUnconfiguredError, AIProviderError) as exc:
        job = db.get(AIJob, job_id)
        if job:
            job.status = "failed"
            job.error_message = exc.message
            job.completed_at = _utcnow()
            db.commit()
    except Exception as exc:
        job = db.get(AIJob, job_id)
        if job:
            job.status = "failed"
            job.error_message = f"Unexpected AI job failure: {exc.__class__.__name__}"
            job.completed_at = _utcnow()
            db.commit()
    finally:
        if gen is not None:
            try:
                next(gen)
            except StopIteration:
                pass
        else:
            db.close()


class CreateConversationBody(BaseModel):
    title: str = Field(default="New Study Chat", min_length=1, max_length=140)


class SendChatMessageBody(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class CreateAIJobBody(BaseModel):
    job_type: Literal[
        "learning_plan",
        "concept_explanation",
        "quiz_generation",
        "session_summary",
        "resource_recommendations",
        "knowledge_gaps",
    ]
    topic: str = Field(default="", max_length=160)
    details: str | None = Field(default=None, max_length=1000)
    difficulty: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    question_count: int = Field(default=5, ge=1, le=10)


@router.get("/status")
def ai_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    configured = settings.ai_provider != "disabled" and bool(settings.ai_api_key)
    usage = db.scalar(
        select(AIUsageDaily).where(
            AIUsageDaily.user_id == current_user.id,
            AIUsageDaily.usage_date == _today_str(),
        )
    )
    used = usage.request_count if usage else 0
    return {
        "configured": configured,
        "provider": settings.ai_provider,
        "model": settings.ai_model if configured else None,
        "quota": {
            "used_today": used,
            "daily_limit": settings.ai_daily_quota_per_user,
            "remaining": max(0, settings.ai_daily_quota_per_user - used),
        },
    }


@router.get("/conversations")
def list_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    rows = db.scalars(
        select(AIConversation)
        .where(AIConversation.user_id == current_user.id)
        .order_by(AIConversation.updated_at.desc())
    ).all()
    return [
        {
            "id": str(c.id),
            "title": c.title,
            "created_at": c.created_at.isoformat(),
            "updated_at": c.updated_at.isoformat(),
        }
        for c in rows
    ]


@router.post("/conversations", status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: CreateConversationBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    conv = AIConversation(user_id=current_user.id, title=payload.title.strip())
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return {
        "id": str(conv.id),
        "title": conv.title,
        "created_at": conv.created_at.isoformat(),
        "updated_at": conv.updated_at.isoformat(),
    }


@router.get("/conversations/{conversation_id}/messages")
def list_messages(
    conversation_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    conv = db.scalar(
        select(AIConversation).where(
            AIConversation.id == conversation_id,
            AIConversation.user_id == current_user.id,
        )
    )
    if not conv:
        raise AppError("AI conversation not found.", status_code=404, code="conversation_not_found")
    rows = db.scalars(
        select(AIMessage)
        .where(AIMessage.conversation_id == conv.id)
        .order_by(AIMessage.created_at.asc())
    ).all()
    return [
        {
            "id": str(m.id),
            "role": m.role,
            "content": m.content,
            "provider": m.provider,
            "model": m.model,
            "created_at": m.created_at.isoformat(),
        }
        for m in rows
    ]


@router.post(
    "/conversations/{conversation_id}/messages",
    dependencies=[Depends(rate_limit("ai_chat", limit=20, window_seconds=60))],
)
def send_chat_message(
    conversation_id: UUID,
    payload: SendChatMessageBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    conv = db.scalar(
        select(AIConversation).where(
            AIConversation.id == conversation_id,
            AIConversation.user_id == current_user.id,
        )
    )
    if not conv:
        raise AppError("AI conversation not found.", status_code=404, code="conversation_not_found")

    quota = _consume_quota(db, current_user.id)

    user_msg = AIMessage(conversation_id=conv.id, role="user", content=payload.content.strip())
    db.add(user_msg)
    conv.updated_at = _utcnow()
    db.commit()

    history = db.scalars(
        select(AIMessage)
        .where(AIMessage.conversation_id == conv.id)
        .order_by(AIMessage.created_at.asc())
        .limit(20)
    ).all()
    prompt_msgs = [{"role": m.role, "content": m.content} for m in history]
    context = _build_learner_context(db, current_user.id)

    provider = get_ai_provider()
    completion = provider.generate(
        prompt_msgs,
        system_prompt=f"{BASE_SYSTEM_PROMPT}\n\n{context}",
        json_mode=False,
    )

    reply = AIMessage(
        conversation_id=conv.id,
        role="assistant",
        content=completion.content,
        provider=completion.provider,
        model=completion.model,
    )
    db.add(reply)
    conv.updated_at = _utcnow()
    db.commit()
    db.refresh(reply)

    return {
        "user_message": {"id": str(user_msg.id), "role": "user", "content": user_msg.content, "created_at": user_msg.created_at.isoformat()},
        "assistant_message": {
            "id": str(reply.id),
            "role": "assistant",
            "content": reply.content,
            "provider": reply.provider,
            "model": reply.model,
            "created_at": reply.created_at.isoformat(),
        },
        "quota": quota,
    }


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    conv = db.scalar(
        select(AIConversation).where(
            AIConversation.id == conversation_id,
            AIConversation.user_id == current_user.id,
        )
    )
    if not conv:
        raise AppError("AI conversation not found.", status_code=404, code="conversation_not_found")
    db.delete(conv)
    db.commit()


# ---------- Async Background AI Jobs ----------

@router.post(
    "/jobs",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("ai_jobs", limit=10, window_seconds=60))],
)
def create_ai_job(
    payload: CreateAIJobBody,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    quota = _consume_quota(db, current_user.id)
    job = AIJob(
        user_id=current_user.id,
        job_type=payload.job_type,
        status="pending",
        input_json=payload.model_dump(),
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    db_override = request.app.dependency_overrides.get(get_db)
    background_tasks.add_task(_execute_ai_job, job.id, db_override)

    return {
        "id": str(job.id),
        "job_type": job.job_type,
        "status": job.status,
        "quota": quota,
        "created_at": job.created_at.isoformat(),
    }


@router.get("/jobs")
def list_ai_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    rows = db.scalars(
        select(AIJob).where(AIJob.user_id == current_user.id).order_by(AIJob.created_at.desc()).limit(30)
    ).all()
    return [
        {
            "id": str(j.id),
            "job_type": j.job_type,
            "status": j.status,
            "input_json": j.input_json,
            "result_json": j.result_json,
            "error_message": j.error_message,
            "provider": j.provider,
            "model": j.model,
            "created_at": j.created_at.isoformat(),
            "completed_at": j.completed_at.isoformat() if j.completed_at else None,
        }
        for j in rows
    ]


@router.get("/jobs/{job_id}")
def get_ai_job(
    job_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    j = db.scalar(select(AIJob).where(AIJob.id == job_id, AIJob.user_id == current_user.id))
    if not j:
        raise AppError("AI job not found.", status_code=404, code="job_not_found")
    return {
        "id": str(j.id),
        "job_type": j.job_type,
        "status": j.status,
        "input_json": j.input_json,
        "result_json": j.result_json,
        "error_message": j.error_message,
        "provider": j.provider,
        "model": j.model,
        "created_at": j.created_at.isoformat(),
        "started_at": j.started_at.isoformat() if j.started_at else None,
        "completed_at": j.completed_at.isoformat() if j.completed_at else None,
    }
