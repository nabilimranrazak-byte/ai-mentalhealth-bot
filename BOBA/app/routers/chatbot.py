import time
import secrets
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from typing import Literal
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import Conversation, Message, CompanionSettings, AgendaItem
from ..services.agenda import action
from ..services.recall import retrieve
from ..services import local, semantic, tools
from ..services.personality import learned_tone, reaction
from .auth import current

router = APIRouter(prefix="/chat")


def _is_crisis_like(text: str) -> bool:
    """
    Non-clinical keyword screen. This is a SAFETY TRIGGER, not a diagnosis.
    We use it to decide whether to bypass the LLM and show crisis resources.
    """
    t = (text or "").lower()

    keywords = [
        "suicide",
        "kill myself",
        "end my life",
        "want to die",
        "i want to die",
        "self harm",
        "self-harm",
        "hurt myself",
        "cut myself",
        "cutting",
        "overdose",
        "hang myself",
        "jump off",
        "take my life",
        "can't go on",
        "no reason to live",
    ]

    return any(k in t for k in keywords)


class Turn(BaseModel):
    spoken: bool = False
    desktop_token: str = Field(default="", max_length=96, repr=False)
    message: str = Field(min_length=1, max_length=3000)
    conversation_id: int | None = None
    mode: Literal["Companion", "Study", "Work", "Listen"] = "Companion"
    model: str = Field(default="demo", max_length=120)


def owned(db, user, cid):
    row = db.query(Conversation).filter_by(id=cid, user_id_fk=user.id).first()
    if not row:
        raise HTTPException(404, "Chat not found.")
    return row


@router.get("/models")
async def models():
    return await local.available()


@router.get("/history")
def history(db: Session = Depends(get_db), user=Depends(current)):
    return [
        {
            "id": c.id,
            "excluded": bool((c.meta or {}).get("excluded")),
            "title": (c.meta or {}).get("title", "Conversation"),
        }
        for c in db.query(Conversation)
        .filter_by(user_id_fk=user.id)
        .order_by(Conversation.id.desc())
        .all()
    ]


@router.get("/history/{cid}")
def messages(cid: int, db: Session = Depends(get_db), user=Depends(current)):
    return [
        dict(
            role=m.role,
            content=m.content,
            source=(m.annotations or {}).get("source"),
            active_style=(m.annotations or {}).get("active_style"),
            references=(m.annotations or {}).get("references", []),
            semantic_match=(m.annotations or {}).get("semantic_match", False),
        )
        for m in sorted(owned(db, user, cid).messages, key=lambda x: x.id)
    ]


@router.delete("/history/{cid}")
def remove(cid: int, db: Session = Depends(get_db), user=Depends(current)):
    db.delete(owned(db, user, cid))
    semantic.purge(user.id)
    db.commit()
    return {"ok": True}


class Preferences(BaseModel):
    recall: bool = False
    tone: Literal["Balanced", "Playful", "Calm", "Direct", "Adaptive"] = "Balanced"
    nickname: str = Field(default="", max_length=40)
    notes: str = Field(default="", max_length=600)


def preferences(db, user):
    saved = db.get(CompanionSettings, user.id)
    return (
        Preferences.model_validate(saved, from_attributes=True)
        if saved
        else Preferences()
    )


@router.get("/preferences")
def get_preferences(db: Session = Depends(get_db), user=Depends(current)):
    return preferences(db, user)


@router.put("/preferences")
def update_preferences(
    data: Preferences, db: Session = Depends(get_db), user=Depends(current)
):
    if not data.recall:
        semantic.purge(user.id)
    db.merge(CompanionSettings(user_id_fk=user.id, **data.model_dump()))
    db.commit()
    return data


class Visibility(BaseModel):
    excluded: bool


@router.put("/history/{cid}/privacy")
def visibility(
    cid: int, data: Visibility, db: Session = Depends(get_db), user=Depends(current)
):
    row = owned(db, user, cid)
    if data.excluded:
        semantic.purge(user.id)
    row.meta = {**(row.meta or {}), "excluded": data.excluded}
    db.commit()
    return data


@router.get("/due")
def due(db: Session = Depends(get_db), user=Depends(current)):
    return [
        dict(id=item.id, label=item.label)
        for item in db.query(AgendaItem)
        .filter_by(owner=user.id, notified=False)
        .filter(AgendaItem.due <= int(time.time()))
        .order_by(AgendaItem.due)
        .limit(5)
    ]


@router.post("/due/{item_id}")
def acknowledge(item_id: int, db: Session = Depends(get_db), user=Depends(current)):
    db.query(AgendaItem).filter_by(owner=user.id, id=item_id).filter(
        AgendaItem.due <= int(time.time())
    ).update({"notified": True})
    db.commit()
    return {"ok": True}


@router.post("/text")
async def chat_text(
    data: Turn, request: Request, db: Session = Depends(get_db), user=Depends(current)
):
    prompt = data.message.strip()
    if not prompt:
        raise HTTPException(422, "Enter a message.")
    uid = user.id
    conv = (
        owned(db, user, data.conversation_id)
        if data.conversation_id is not None
        else None
    )
    context = (
        []
        if conv is None
        else db.query(Message)
        .filter_by(conversation_id=conv.id)
        .order_by(Message.id.desc())
        .limit(8)
        .all()[::-1]
    )
    preferences_data = preferences(db, user)
    adaptive = preferences_data.tone == "Adaptive"
    references = []
    semantic_match = False
    private = _is_crisis_like(prompt)
    tool_reply = None
    if not private and not data.spoken and getattr(request.app.state, "desktop", False):
        tool_reply = action(
            db, uid, prompt, bool(conv and (conv.meta or {}).get("excluded"))
        )
    pending = None
    tool_source = "BOBA agenda"
    host = getattr(request.app.state, "native", None)
    if (
        not private
        and data.model != "demo"
        and host
        and data.desktop_token.isascii()
        and secrets.compare_digest(data.desktop_token, host.token)
        and (not tool_reply or tool_reply.startswith("No reminder saved."))
    ):
        result = await tools.route(
            db,
            uid,
            prompt,
            bool(conv and (conv.meta or {}).get("excluded")),
            host,
            data.spoken,
            context[-1] if context else None,
        )
        if result:
            tool_reply, tool_source = result[:2]
            pending = result[2] if len(result) > 2 else None
    if (
        data.model == "demo"
        and host
        and prompt.startswith("Look at my screen.")
        and not private
    ):
        tool_reply, tool_source = (
            "Choose a local AI model in Full chat before sharing a screen area.",
            "Screen",
        )
    if tool_reply:
        reply, source = tool_reply, tool_source
    elif private:
        reply = "I’m sorry this is so hard. If you might act on these thoughts or are in immediate danger, contact local emergency services now. Please reach out to someone you trust to stay with you. I can’t provide emergency care."
        source = "Support message"
    else:
        hits = []
        if conv and (conv.meta or {}).get("excluded"):
            preferences_data.recall = False
        if preferences_data.tone == "Adaptive":
            preferences_data = preferences_data.model_copy(
                update={
                    "tone": learned_tone(db, uid)
                    if preferences_data.recall
                    else "Balanced"
                }
            )
        if preferences_data.recall and data.model != "demo":
            hits = await retrieve(db, uid, data.conversation_id, prompt)
            semantic_match = any(h["semantic"] for h in hits)
            references = list(dict.fromkeys(hit["chat"] for hit in hits))
        reply = await local.respond(
            data.model,
            data.mode,
            prompt,
            context,
            preferences_data,
            hits,
            **({"spoken": True} if data.spoken else {}),
        )
        source = data.model
    style = (
        preferences_data.tone
        if adaptive and not private and not tool_reply and data.model != "demo"
        else None
    )
    if conv is None:
        conv = Conversation(user_id_fk=uid, meta={"title": prompt[:54]})
        db.add(conv)
        db.flush()
    db.add_all(
        [
            Message(
                conversation_id=conv.id,
                role="user",
                content=prompt,
                annotations={"private": private},
            ),
            Message(
                conversation_id=conv.id,
                role="assistant",
                content=reply,
                annotations={
                    "references": references,
                    "semantic_match": semantic_match,
                    "source": source,
                    "mode": data.mode,
                    "active_style": style,
                    "pending_tool": pending,
                },
            ),
        ]
    )
    db.commit()
    return dict(
        semantic_match=semantic_match,
        references=references,
        reply=reply,
        pet_reaction=None
        if private or source.startswith("Screen") or (conv.meta or {}).get("excluded")
        else reaction(prompt, data.mode),
        active_style=style,
        source=source,
        conversation_id=conv.id,
    )
