"""Pick a few past user messages on demand. No second copy of chat text."""

import re
from collections import Counter
from ..models import Conversation, Message
from . import semantic

GROUPS = [
    "name named call nama panggil",
    "color colour warna",
    "study studying learn learning studying course belajar",
    "interview interviews temuduga",
    "work working job kerja",
    "cat cats kitten kittens kucing",
    "dog dogs puppy anjing",
    "project projects building build built projek",
    "favorite favourite like love prefer suka kegemaran",
    "exam exams test peperiksaan",
]
ALIASES = {word: group.split()[0] for group in GROUPS for word in group.split()}
STOP = set(
    """a an the i i'm im my me myself your you you're yours we us our it its this that these those what did do does where when how who why which should would could can is was were are be have has had to for of and in on about so by from at with just am want need any really today tomorrow yesterday hi hey hello boba please remember recall told tell said know earlier last whats what's previous before talk talked chat chats conversation time again help saya awak apa saya yang pernah kita tak ingat dah ada ni tu nak aku kau boleh""".split()
)
RESUME = re.compile(
    r"\b(last (chat|time|conversation)|where (were we|did we)|pick up where|left off|what (were we|did we) (discuss|talk)|continue (our|from)|chat terakhir|sambung)\b",
    re.I,
)
SECRET = re.compile(
    r"\b(password|passcode|api key|access token|credit card|kata laluan)\b", re.I
)


def terms(value):
    words = re.findall(r"[\w']+", value.casefold().replace("’", "'"))
    words = [w.removesuffix("'s") for w in words]
    return {ALIASES.get(w, w) for w in words if len(w) > 1 and w not in STOP}


async def retrieve(db, uid, cid, prompt):
    query = terms(prompt)
    if re.search(r"my name|call me|nama saya", prompt, re.I):
        query = {"name"}
    if "name" in query and query - {"name"}:
        query.discard("name")
    resume = bool(RESUME.search(prompt))
    recap = bool(
        re.search(
            r"\b(?:know|remember|recall) about me\b|ingat tentang saya", prompt, re.I
        )
    )
    if not query and not resume and not recap:
        return []
    rows = (
        db.query(Message, Conversation.meta)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .filter(
            Conversation.user_id_fk == uid,
            Message.role == "user",
            Conversation.id != cid,
        )
        .order_by(Message.id.desc())
        .limit(500)
        .all()
    )
    pool = []
    for msg, meta in rows:
        if (
            (meta or {}).get("excluded")
            or (msg.annotations or {}).get("private")
            or SECRET.search(msg.content)
        ):
            continue
        text = msg.content[:360]
        if RESUME.search(text) or text.casefold() == prompt.casefold():
            continue
        words = terms(text)
        if query == {"name"} and not re.search(
            r"my name|call me|nama saya", text, re.I
        ):
            continue
        if not words or (not resume and text.rstrip().endswith("?")):
            continue
        pool.append((msg, text, words))
    if not pool:
        return []
    similarities = {}
    if not (resume or recap or query == {"name"} or SECRET.search(prompt)):
        similarities = await semantic.scores(
            uid, prompt, [(msg.id, text) for msg, text, _ in pool]
        )
    best = max(similarities.values(), default=0)
    cutoff = max(semantic.MIN_SIMILARITY, best - 0.09)
    counts = Counter(w for _, _, words in pool for w in words)
    ranked = []
    for msg, text, words in pool:
        common = words & query
        if recap:
            if not re.search(r"\b(i|my|saya|aku)\b", text, re.I):
                continue
        elif resume:
            if msg.conversation_id != pool[0][0].conversation_id:
                continue
        elif not common and similarities.get(msg.id, 0) < cutoff:
            continue
        score = sum(1 / counts[w] ** 0.5 for w in common)
        similarity = similarities.get(msg.id, 0)
        if (
            similarities
            and similarity < 0.18
            and len(common) == 1
            and not common.intersection(ALIASES.values())
        ):
            continue
        score = similarity + min(score, 2) * 0.25
        ranked.append((score, msg, text, similarity >= cutoff))
    ranked.sort(key=lambda x: x[0], reverse=True)
    hits = []
    for _, msg, text, by_meaning in ranked:
        if any(h["text"] == text for h in hits):
            continue
        hits.append(
            dict(
                semantic=by_meaning,
                chat=msg.conversation_id,
                date=msg.created_at.date().isoformat(),
                text=text,
            )
        )
        if len(hits) == 3:
            break
    return sorted(hits, key=lambda hit: hit["date"], reverse=True)
