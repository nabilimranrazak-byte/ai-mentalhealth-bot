import { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Brain,
  Mic,
  PawPrint,
  ArrowUp,
  Plus,
  BookOpen,
  Headphones,
  BriefcaseBusiness,
  MessageCircle,
  LogOut,
  Trash2,
  Menu,
  X,
  Heart,
  ChevronRight,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import Voice from "./Voice";
import "./style.css";
import Companion from "./Companion";
import { useQuickChat } from "./useQuickChat";
import { desktopToken, openTool, useReminders } from "./desktopActions";

const modes = [
  ["Companion", MessageCircle, "Just chat", "What’s on your mind?"],
  ["Study", BookOpen, "Learn together", "What are you studying?"],
  ["Work", BriefcaseBusiness, "Plan a task", "What are you working on?"],
  ["Listen", Headphones, "Talk it out", "I’m all ears."],
] as const;
type Entry = {
  active_style?: string;
  references?: number[];
  semantic_match?: boolean;
  role: string;
  content: string;
  source?: string;
};
type Chat = { excluded: boolean; id: number; title: string };
async function api(
  path: string,
  body?: object,
  method = body ? "POST" : "GET",
) {
  const r = await fetch(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const result = await r.json();
  if (!r.ok) {
    if (r.status === 401 && !path.startsWith("/auth")) window.location.reload();
    throw Error(
      typeof result.detail === "string"
        ? result.detail
        : "Please check your details.",
    );
  }
  return result;
}
function Brand() {
  return (
    <div className="brand flex items-center gap-2">
      <PawPrint fill="currentColor" />
      BOBA
    </div>
  );
}
function Login({ enter }: { enter: (email: string) => void }) {
  const [signup, set] = useState(true),
    [err, error] = useState(""),
    [busy, wait] = useState(false);
  return (
    <main className="login">
      <section className="poster">
        <Brand />
        <div className="sun">
          <img src="/boba_happy.png" />
        </div>
        <h1>Good to see you.</h1>
        <p>A little company for your next big idea.</p>
      </section>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          wait(true);
          error("");
          try {
            const user = await api(
              "/auth/" + (signup ? "register" : "login"),
              Object.fromEntries(new FormData(e.currentTarget)),
            );
            enter(user.email);
          } catch (e) {
            error(String(e));
            wait(false);
          }
        }}
      >
        <h2>{signup ? "Meet BOBA" : "Welcome back"}</h2>
        <p>
          {signup
            ? "Create a profile on this computer to get started."
            : "Sign in to your local profile."}
        </p>
        <label>
          Email
          <input
            type="email"
            name="email"
            placeholder="you@example.com"
            required
            autoComplete="email"
          />
        </label>
        <label>
          Password
          <input
            type="password"
            name="password"
            placeholder="At least 6 characters"
            minLength={6}
            required
            autoComplete={signup ? "new-password" : "current-password"}
          />
        </label>
        {err && <small role="alert">{err}</small>}
        <button className="primary" disabled={busy}>
          {signup ? "Create local profile" : "Sign in"}{" "}
          <ChevronRight size={18} />
        </button>
        <button
          className="switch"
          type="button"
          onClick={() => {
            set(!signup);
            error("");
          }}
        >
          {signup
            ? "Already have a profile? Sign in"
            : "Create a local profile"}
        </button>
        <footer>
          <ShieldCheck size={16} /> Local storage · No cloud account
        </footer>
      </form>
    </main>
  );
}

function petSignal(face = "idle", message = "") {
  const host = window as Window & {
    pywebview?: {
      api?: { react_pet?: (face: string, message: string) => Promise<void> };
    };
  };
  void host.pywebview?.api
    ?.react_pet?.(face, message.slice(0, 320))
    .catch(() => {});
}
function petReply(result: {
  pet_reaction?: string;
  reply: string;
  source: string;
}) {
  if (!result.pet_reaction) return petSignal();
  petSignal(
    result.pet_reaction,
    (result.source === "demo" ? "Demo · " : "") + result.reply,
  );
}

type Prefs = { recall: boolean; nickname: string; notes: string; tone: string };
function Preferences({
  initial,
  close,
  save,
  busy,
}: {
  initial: Prefs;
  close: () => void;
  save: (p: Prefs) => Promise<void>;
  busy: boolean;
}) {
  const [p, set] = useState(initial),
    [err, error] = useState("");
  return (
    <div className="veil">
      <form
        className="preferences"
        role="dialog"
        aria-modal="true"
        aria-label="Memory and personality"
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            await save(p);
          } catch (e) {
            error(String(e));
          }
        }}
        onKeyDown={(e) => {
          if (e.key === "Escape") close();
        }}
      >
        <button
          type="button"
          className="float-right"
          aria-label="Close"
          onClick={close}
        >
          <X />
        </button>
        <h2>Make BOBA yours</h2>
        <label>
          What should I call you?
          <input
            autoFocus
            maxLength={40}
            placeholder="Nickname (optional)"
            value={p.nickname}
            onChange={(e) => set({ ...p, nickname: e.target.value })}
          />
        </label>
        <label>
          Conversation style
          <select
            value={p.tone}
            onChange={(e) => set({ ...p, tone: e.target.value })}
          >
            {["Balanced", "Playful", "Calm", "Direct", "Adaptive"].map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
        </label>
        <label className="check">
          <input
            type="checkbox"
            checked={p.recall}
            onChange={(e) => set({ ...p, recall: e.target.checked })}
          />
          Remember across chats
        </label>
        {p.tone === "Adaptive" && (
          <p>
            {p.recall
              ? "BOBA adjusts to repeated cues in recent chats, such as requests for examples, shorter answers or a gentler tone. Choose a fixed style to stop adapting."
              : "Enable memory to adapt. Otherwise BOBA uses Balanced."}
          </p>
        )}
        <p>
          Search earlier chats by meaning with local All-MiniLM, or by keyword
          if unavailable. BOBA can also use your saved notes. Mood check-ins
          stay separate. You can exclude a chat from its menu.
        </p>
        <label>
          Saved notes
          <textarea
            rows={3}
            maxLength={600}
            placeholder="I’m learning Python. Examples about cats help me learn."
            value={p.notes}
            onChange={(e) => set({ ...p, notes: e.target.value })}
          />
        </label>
        <p>
          Clear this box and save to erase notes. Turning memory off pauses
          recall. It keeps notes and chat history on this computer.
        </p>
        {err && <small role="alert">{err}</small>}
        <button disabled={busy} className="primary">
          Save preferences
        </button>
      </form>
    </div>
  );
}
function App() {
  const [voice, talk] = useState(false);
  const [email, enter] = useState(""),
    [ready, setReady] = useState(false),
    [chats, list] = useState<Chat[]>([]),
    [id, choose] = useState<number | null>(null),
    [entries, show] = useState<Entry[]>([]),
    [mode, pick] = useState(0),
    [models, options] = useState<string[]>([]),
    [model, select] = useState("demo"),
    [draft, write] = useState(""),
    [busy, wait] = useState(false),
    [err, error] = useState(""),
    [open, toggle] = useState(false),
    [moods, log] = useState<{ mood: string; day: string }[]>([]),
    [journal, view] = useState(false);
  const [prefs, setPrefs] = useState<Prefs>({
    recall: false,
    tone: "Balanced",
    notes: "",
    nickname: "",
  });
  const [settings, configure] = useState(false);
  const excluded = chats.find((c) => c.id === id)?.excluded;
  const bottom = useRef<HTMLDivElement>(null);
  const userModel = useRef("");
  async function refresh() {
    const m = await api("/chat/models");
    options(m);
    select(
      userModel.current === "demo" || m.includes(userModel.current)
        ? userModel.current
        : m[0] || "demo",
    );
  }
  // On Windows login BOBA and Ollama may launch in either order.
  useEffect(() => {
    if (
      !email ||
      !(
        "pywebview" in window ||
        ("chrome" in window && "webview" in (window.chrome as object))
      )
    )
      return;
    const timers = [5000, 15000, 45000].map((delay) =>
      window.setTimeout(() => {
        if (!userModel.current && !models.length)
          void refresh().catch(() => {});
      }, delay),
    );
    return () => timers.forEach((id) => clearTimeout(id));
  }, [email, models.length]);
  function load() {
    return api("/chat/history").then(list);
  }
  useEffect(() => {
    api("/auth/me")
      .then((u) => enter(u.email))
      .catch(() => {})
      .finally(() => setReady(true));
  }, []);
  useEffect(() => {
    if (email)
      Promise.all([
        api("/chat/preferences").then(setPrefs),
        load(),
        refresh(),
        api("/mood/recent").then(log),
      ]).catch((e) => error(String(e)));
  }, [email]);
  useEffect(() => {
    bottom.current?.scrollIntoView();
  }, [entries, busy]);
  useReminders(email);
  useQuickChat({
    email,
    id,
    entries,
    busy,
    blocked: voice || settings,
    mode: modes[mode][0],
    model,
    excluded: !!excluded,
    send: (message, spoken) => submit(message, true, spoken),
  });
  if (!ready) return null;
  if (!email) return <Login enter={enter} />;
  async function change(cid: number | null) {
    if (busy) return;
    petSignal();
    wait(true);
    error("");
    try {
      show(cid ? await api("/chat/history/" + cid) : []);
      choose(cid);
      write("");
      toggle(false);
      view(false);
    } catch (e) {
      error(String(e));
    } finally {
      wait(false);
    }
  }
  async function send() {
    await submit(draft, false);
  }
  async function submit(message: string, quick: boolean, spoken = false) {
    if (busy || !message.trim()) return "Please wait and try again.";
    wait(true);
    error("");
    try {
      petSignal("thinking");
      const launched = !spoken && (await openTool(message));
      if (launched) {
        show([
          ...entries,
          { role: "user", content: message },
          { role: "assistant", content: launched, source: "Windows" },
        ]);
        petSignal("curious", launched);
        if (!quick) write("");
        return "";
      }
      const r = await api("/chat/text", {
        desktop_token: await desktopToken(),
        spoken,
        message,
        mode: modes[mode][0],
        model,
        conversation_id: id,
      });
      petReply(r);
      show([
        ...entries,
        { role: "user", content: message },
        {
          role: "assistant",
          content: r.reply,
          source: r.source,
          active_style: r.active_style,
          references: r.references,
          semantic_match: r.semantic_match,
        },
      ]);
      choose(r.conversation_id);
      if (!quick) write("");
      await load().catch((e) => error(String(e)));
      return "";
    } catch (e) {
      petSignal();
      error(String(e));
      return String(e);
    } finally {
      wait(false);
    }
  }
  return (
    <div className="shell">
      {voice && (
        <Voice
          id={id}
          mode={modes[mode][0]}
          model={model}
          close={() => talk(false)}
          append={(text, r) => {
            petReply(r);
            show((previous) => [
              ...previous,
              { role: "user", content: text },
              {
                role: "assistant",
                content: r.reply,
                source: r.source,
                active_style: r.active_style,
                references: r.references,
                semantic_match: r.semantic_match,
              },
            ]);
            choose(r.conversation_id);
            load().catch((e) => error(String(e)));
          }}
        />
      )}
      {settings && (
        <Preferences
          busy={busy}
          initial={prefs}
          close={() => configure(false)}
          save={async (p) => {
            wait(true);
            try {
              setPrefs(await api("/chat/preferences", p, "PUT"));
              configure(false);
            } finally {
              wait(false);
            }
          }}
        />
      )}
      {open && (
        <button
          className="shade"
          aria-label="Close navigation"
          onClick={() => toggle(false)}
        />
      )}
      <aside className={open ? "open" : ""}>
        <Brand />
        <button
          className="primary"
          disabled={busy}
          onClick={() => change(null)}
        >
          <Plus size={18} />
          New chat
        </button>
        <button
          className="journal"
          disabled={busy}
          onClick={() => {
            view(true);
            toggle(false);
          }}
        >
          <Heart size={18} />
          Mood journal
        </button>
        <button
          className="journal preferencesLink"
          disabled={busy}
          onClick={() => {
            toggle(false);
            configure(true);
          }}
        >
          <Brain size={18} />
          Memory & style
        </button>
        <h4>Conversations</h4>
        <nav>
          {chats.length === 0 && <p>Your chats will appear here.</p>}
          {chats.map((c) => (
            <button
              key={c.id}
              disabled={busy}
              className={id === c.id && !journal ? "active" : ""}
              onClick={() => change(c.id)}
            >
              {c.title}
            </button>
          ))}
        </nav>
        <div className="account">
          <span>{email}</span>
          <button
            aria-label="Sign out"
            onClick={async () => {
              petSignal();
              await api("/auth/logout", {});
              location.reload();
            }}
          >
            <LogOut size={18} />
          </button>
        </div>
      </aside>
      <main className="workspace">
        <header>
          <button
            className="hamburger"
            aria-label="Menu"
            onClick={() => toggle(true)}
          >
            <Menu />
          </button>
          <Companion
            key={email}
            account={email}
            model={model}
            mode={modes[mode][0]}
            draft={draft}
            write={write}
            busy={busy}
            problem={err}
            send={send}
            blocked={voice || settings}
            reply={entries.at(-1)?.content}
          />{" "}
          <span className="status">
            {model === "demo" ? "Scripted demo" : "Local AI"}
          </span>
          <button
            className="memoryStatus"
            disabled={busy}
            onClick={() => configure(true)}
          >
            <Brain size={16} />
            {model === "demo"
              ? "Style"
              : excluded
                ? "Excluded"
                : prefs.recall
                  ? "Memory on"
                  : "Memory off"}
          </button>
          <select
            aria-label="Model"
            value={model}
            disabled={busy}
            onChange={(e) => {
              userModel.current = e.target.value;
              select(e.target.value);
            }}
          >
            {models.map((m) => (
              <option key={m}>{m}</option>
            ))}
            <option value="demo">Scripted demo</option>
          </select>
          <button
            aria-label="Refresh models"
            disabled={busy}
            onClick={() => refresh().catch((e) => error(String(e)))}
          >
            <RefreshCw size={16} />
          </button>
        </header>
        {journal ? (
          <section className="journalPage">
            <button
              className="float-right"
              aria-label="Close"
              onClick={() => view(false)}
            >
              <X />
            </button>
            <h2>How do you feel?</h2>
            <p>Only you choose what to record.</p>
            <div className="flex flex-wrap gap-2 my-6">
              {[
                "happy",
                "neutral",
                "anxious",
                "sad",
                "stressed",
                "tired",
                "angry",
              ].map((m) => (
                <button
                  disabled={busy}
                  key={m}
                  onClick={async () => {
                    wait(true);
                    try {
                      await api("/mood/log", { mood: m });
                      log(await api("/mood/recent"));
                    } catch (e) {
                      error(String(e));
                    } finally {
                      wait(false);
                    }
                  }}
                >
                  {m}
                </button>
              ))}
            </div>
            <h4>Recent check-ins</h4>
            {moods.map((m, i) => (
              <p key={i}>
                {m.day}　·　{m.mood}
              </p>
            ))}
          </section>
        ) : (
          <>
            <section className="scroll">
              {!entries.length && !busy ? (
                <div className="welcome">
                  <img
                    alt="BOBA"
                    src={
                      mode === 3
                        ? "/boba_listening.png"
                        : mode === 0
                          ? "/boba_happy.png"
                          : "/boba_idle.png"
                    }
                  />
                  <h1>
                    {prefs.nickname.trim()
                      ? "Hey, " + prefs.nickname.trim() + "."
                      : "Hey, I’m BOBA."}
                  </h1>
                  <p>What shall we do together?</p>
                </div>
              ) : (
                <div className="messages">
                  {id && (
                    <div className="flex flex-wrap gap-2 justify-end">
                      <button
                        className="privacy"
                        disabled={busy}
                        onClick={async () => {
                          wait(true);
                          try {
                            await api(
                              "/chat/history/" + id + "/privacy",
                              { excluded: !excluded },
                              "PUT",
                            );
                            petSignal();
                            await load();
                          } catch (e) {
                            error(String(e));
                          } finally {
                            wait(false);
                          }
                        }}
                      >
                        {excluded
                          ? "Allow cross-chat recall"
                          : "Exclude from recall"}
                      </button>
                      <button
                        className="delete"
                        aria-label="Delete conversation"
                        disabled={busy}
                        onClick={async () => {
                          if (confirm("Delete this chat permanently?")) {
                            await api(
                              "/chat/history/" + id,
                              undefined,
                              "DELETE",
                            );
                            await change(null);
                            await load();
                          }
                        }}
                      >
                        <Trash2 size={16} /> Delete chat
                      </button>
                    </div>
                  )}
                  {entries.map((m, i) => (
                    <article key={i} className={m.role}>
                      {m.role === "assistant" && <img src="/boba_idle.png" />}
                      <div>
                        {m.content}
                        {m.source && (
                          <footer>
                            BOBA · {m.source}
                            {m.active_style &&
                              " · Adaptive / " + m.active_style}
                          </footer>
                        )}
                        {m.references?.some((cid) =>
                          chats.some((c) => c.id === cid && !c.excluded),
                        ) && (
                          <details>
                            <summary>
                              Earlier chats consulted
                              {m.semantic_match ? " · Matched by meaning" : ""}
                            </summary>
                            {m.references.map((cid) => {
                              const c = chats.find(
                                (c) => c.id === cid && !c.excluded,
                              );
                              return (
                                c && (
                                  <button
                                    key={cid}
                                    disabled={busy}
                                    onClick={() => change(cid)}
                                  >
                                    {c.title}
                                  </button>
                                )
                              );
                            })}
                          </details>
                        )}
                      </div>
                    </article>
                  ))}
                  {busy && (
                    <article role="status">
                      <img src="/boba_thinking.png" />
                      Thinking…
                    </article>
                  )}
                  <div ref={bottom} />
                </div>
              )}
            </section>
            <div className="compose">
              <div className="modes">
                {modes.map(([title, Icon, desc], i) => (
                  <button
                    key={title}
                    disabled={busy}
                    aria-pressed={mode === i}
                    onClick={() => pick(i)}
                  >
                    <Icon size={19} />
                    {title}
                    <small>{desc}</small>
                  </button>
                ))}
              </div>
              {err && <small role="alert">{err}</small>}
              <div className="box">
                <textarea
                  rows={2}
                  maxLength={3000}
                  value={draft}
                  disabled={busy}
                  aria-label="Message"
                  placeholder={modes[mode][3]}
                  onKeyDown={(e) => {
                    if (
                      e.key === "Enter" &&
                      !e.shiftKey &&
                      !e.nativeEvent.isComposing
                    ) {
                      e.preventDefault();
                      send();
                    }
                  }}
                  onChange={(e) => write(e.target.value)}
                />
                <button
                  aria-label="Talk to BOBA"
                  className="talk"
                  title="Talk to BOBA"
                  disabled={busy}
                  onClick={() => talk(true)}
                >
                  <Mic size={23} />
                </button>
                <button
                  aria-label="Send"
                  disabled={busy || !draft.trim()}
                  onClick={send}
                >
                  <ArrowUp />
                </button>
              </div>
              <footer>
                {model === "demo"
                  ? "Preset replies · No AI model in use"
                  : "Local AI can make mistakes"}{" "}
                · BOBA is not a medical service.
              </footer>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
