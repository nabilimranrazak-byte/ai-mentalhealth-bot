from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import Conversation, Message
from ..services import local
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
        {"id": c.id, "title": (c.meta or {}).get("title", "Conversation")}
        for c in db.query(Conversation)
        .filter_by(user_id_fk=user.id)
        .order_by(Conversation.id.desc())
        .all()
    ]


@router.get("/history/{cid}")
def messages(cid: int, db: Session = Depends(get_db), user=Depends(current)):
    return [
        dict(role=m.role, content=m.content, source=(m.annotations or {}).get("source"))
        for m in sorted(owned(db, user, cid).messages, key=lambda x: x.id)
    ]


@router.delete("/history/{cid}")
def remove(cid: int, db: Session = Depends(get_db), user=Depends(current)):
    db.delete(owned(db, user, cid))
    db.commit()
    return {"ok": True}


@router.post("/text")
async def chat_text(data: Turn, db: Session = Depends(get_db), user=Depends(current)):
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
    if _is_crisis_like(prompt):
        reply = "I’m sorry this is so hard. If you might act on these thoughts or are in immediate danger, contact local emergency services now. Please reach out to someone you trust to stay with you. I can’t provide emergency care."
        source = "Support message"
    else:
        reply = await local.respond(data.model, data.mode, prompt, context)
        source = data.model
    if conv is None:
        conv = Conversation(user_id_fk=uid, meta={"title": prompt[:54]})
        db.add(conv)
        db.flush()
    db.add_all(
        [
            Message(conversation_id=conv.id, role="user", content=prompt),
            Message(
                conversation_id=conv.id,
                role="assistant",
                content=reply,
                annotations={"source": source, "mode": data.mode},
            ),
        ]
    )
    db.commit()
    return dict(reply=reply, source=source, conversation_id=conv.id)
