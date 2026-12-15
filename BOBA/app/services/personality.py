"""Small, reversible style signals. Never copy chat text into the system prompt."""

import re
from collections import Counter

from ..models import Conversation, Message

CUES = {
    "Direct": r"\b(concise|briefly|shorter|keep it short|just the answer|straight to the point|tldr|ringkas)\b",
    "Playful": r"\b(haha+|lol|joke|funny|playful|kelakar)\b|😂|🤣",
    "Calm": r"\b(be gentle|just listen|no advice|slow down|take it slow|calm)\b",
    "Teacher": r"\b(examples?|step by step|explain|teach me|walk me through|contoh)\b",
}


def reaction(prompt, mode):
    text = prompt.casefold()
    if re.search(
        r"\b(sad|upset|stressed|anxious|worried|lonely|overwhelmed|failed|scared|miss them|not happy|didn['’]t get the job|did not get the job|not excited|bad day|sedih|penat|risau|kecewa)\b|😢|😭",
        text,
    ):
        return "gentle"
    if re.search(
        r"\b(i passed|i won|got the job|i did it|finished|succeeded|excited|happy|finally worked|berjaya|lulus|gembira)\b|🎉|🥳",
        text,
    ):
        return "celebrate"
    if mode == "Listen":
        return "gentle"
    if re.search(r"\b(thanks|thank you|love you|terima kasih)\b|❤", text):
        return "warm"
    return "curious" if "?" in prompt or mode in ("Study", "Work") else "idle"


def learned_tone(db, uid):
    rows = (
        db.query(Message.content, Message.annotations, Conversation.meta)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .filter(Conversation.user_id_fk == uid, Message.role == "user")
        .order_by(Message.id.desc())
        .limit(80)
    )
    votes = Counter()
    count = 0
    for text, tags, meta in rows:
        if (tags or {}).get("private") or (meta or {}).get("excluded"):
            continue
        count += 1
        for tone, pattern in CUES.items():
            if re.search(pattern, text.casefold()):
                votes[tone] += 2 if count <= 5 else 1
                break
        if count == 20:
            break
    if votes:
        tone, score = votes.most_common(1)[0]
        if score >= 3:
            return tone
    return "Balanced"
