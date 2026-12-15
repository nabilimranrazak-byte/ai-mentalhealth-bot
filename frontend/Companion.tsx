import { useEffect, useState, useRef } from "react";
import { createPortal } from "react-dom";
import {
  ArrowUp,
  Timer,
  PawPrint,
  X,
  Maximize2,
  Minimize2,
  Play,
  Pause,
  RotateCcw,
  Sparkles,
  Coffee,
} from "lucide-react";
import "./companion.css";
import { frequencies, promptFor, useCheckIns } from "./checkIns";
type Props = {
  account: string;
  model: string;
  mode: string;
  draft: string;
  write: (s: string) => void;
  busy: boolean;
  reply?: string;
  problem: string;
  send: () => Promise<void>;
  blocked: boolean;
};
const day = (n: number) => new Date(n).toDateString();
const fresh = () => ({
  minutes: 25,
  left: 1500,
  end: 0,
  date: day(Date.now()),
  done: false,
  total: 0,
});
type Session = ReturnType<typeof fresh>;
function tick(s: Session, t: number) {
  const date = day(t),
    finished = s.end > 0 && t >= s.end;
  const total =
    (date === s.date ? s.total : 0) +
    (finished && s.minutes !== 5 && day(s.end) === date ? 1 : 0);
  if (finished) return { ...s, total, date, end: 0, left: 0, done: true };
  return date === s.date ? s : { ...s, date, total };
}
function restore(key: string) {
  try {
    const s = JSON.parse(localStorage.getItem(key) || "null");
    if (
      s &&
      [5, 15, 25, 50].includes(s.minutes) &&
      Number.isFinite(s.end) &&
      Number.isFinite(s.left) &&
      Number.isInteger(s.total)
    )
      return tick(s, Date.now());
  } catch {}
  return fresh();
}
function Mascot({ face, floating }: { face: string; floating: boolean }) {
  const [assets, setAssets] = useState<Record<string, string>>({});
  useEffect(() => {
    if (!floating) return;
    let live = true;
    for (const state of ["idle", "happy", "listening", "thinking"]) {
      fetch("/boba_" + state + ".png")
        .then((r) => r.blob())
        .then((blob) => {
          const reader = new FileReader();
          reader.onload = () => {
            if (live)
              setAssets((previous) => ({
                ...previous,
                [state]: String(reader.result),
              }));
          };
          reader.readAsDataURL(blob);
        })
        .catch(() => {});
    }
    return () => {
      live = false;
    };
  }, [floating]);
  return (
    <img
      alt=""
      src={assets[face] || location.origin + "/boba_" + face + ".png"}
    />
  );
}
export default function Companion(p: Props) {
  const key = "boba.focus." + p.account;
  const [s, set] = useState(() => restore(key)),
    [now, time] = useState(Date.now);
  const [visible, show] = useState(false),
    [view, tab] = useState("Focus"),
    [task, label] = useState(""),
    [pet, pat] = useState(0);
  const [win, move] = useState<Window | null>(null),
    [failed, fail] = useState(false);
  const desktop = (
    window as Window & {
      pywebview?: { api?: { compact?: (enabled: boolean) => Promise<void> } };
    }
  ).pywebview?.api?.compact;
  const [pinned, pin] = useState(false);
  useEffect(() => {
    if (!desktop || !visible || !pinned) return;
    void desktop(true);
    return () => {
      void desktop(false);
    };
  }, [desktop, visible, pinned]);
  const modal = useRef<HTMLDialogElement>(null);
  const pip = (
    window as Window & {
      documentPictureInPicture?: {
        requestWindow: (o: {
          width: number;
          height: number;
        }) => Promise<Window>;
      };
    }
  ).documentPictureInPicture;
  const chat = view === "Chat";
  const running = !!s.end,
    rest = s.minutes === 5,
    paused = !running && !s.done && s.left < s.minutes * 60;
  const left = running ? Math.max(0, Math.ceil((s.end - now) / 1000)) : s.left;
  const clock = [Math.floor(left / 60), left % 60]
    .map((n) => String(n).padStart(2, "0"))
    .join(":");
  useEffect(() => {
    const update = () => {
      const t = Date.now();
      time(t);
      set((old) => tick(old, t));
    };
    const id = window.setInterval(update, running ? 500 : 5000);
    document.addEventListener("visibilitychange", update);
    return () => {
      clearInterval(id);
      document.removeEventListener("visibilitychange", update);
    };
  }, [running]);
  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(s));
    } catch {}
  }, [s, key]);
  useEffect(() => {
    if (!pet) return;
    const id = setTimeout(() => pat(0), 2000);
    return () => clearTimeout(id);
  }, [pet]);
  useEffect(() => {
    if (!win) return;
    const back = () => {
      show(false);
      move(null);
    };
    win.addEventListener("pagehide", back);
    return () => {
      win.removeEventListener("pagehide", back);
      win.close();
    };
  }, [win]);
  useEffect(() => {
    if (visible && !win) modal.current?.showModal();
  }, [visible, win]);
  async function float() {
    if (!pip) return;
    try {
      const next = await pip.requestWindow({ width: 372, height: 556 });
      next.document.title = "BOBA · Desk buddy";
      for (const sheet of Array.from(document.styleSheets)) {
        const style = next.document.createElement("style");
        style.textContent = Array.from(
          sheet.cssRules,
          (rule) => rule.cssText,
        ).join("\n");
        next.document.head.append(style);
      }
      next.document.body.className = "deskWindow";
      fail(false);
      move(next);
    } catch {
      fail(true);
    }
  }
  function choose(minutes: number) {
    set({ ...s, minutes, left: minutes * 60, end: 0, done: false });
  }
  function toggle() {
    const t = Date.now();
    time(t);
    if (running)
      set(
        t >= s.end
          ? tick(s, t)
          : { ...s, left: Math.ceil((s.end - t) / 1000), end: 0 },
      );
    else
      set({
        ...s,
        end: t + 1000 * (s.done ? s.minutes * 60 : s.left),
        done: false,
      });
  }
  const message = pet
    ? "Purr… right here with you."
    : s.done
      ? rest
        ? "Ready for another round?"
        : "Nice work. Time for a stretch?"
      : running
        ? rest
          ? "Let’s take a breather."
          : "I’ll keep you company."
        : paused
          ? "Take your time."
          : chat
            ? "What’s on your mind?"
            : "What are we working on?";
  const face =
    pet || s.done ? "happy" : p.busy ? "thinking" : chat ? "listening" : "idle";
  const checks = useCheckIns(p.account, now, s.end, s.done);
  const [question, suggestion] = promptFor(
    p.mode,
    task.trim(),
    checks.session && s.done,
    rest,
  );
  const offer =
    checks.ready &&
    !running &&
    !paused &&
    !p.busy &&
    !p.blocked &&
    !p.draft &&
    !(visible && view === "Check-ins");
  const card = offer && (
    <div
      className={visible ? "checkCard" : "checkCard checkPopup"}
      role="region"
      aria-label="BOBA check-in"
    >
      <div role="status">
        <Mascot face="happy" floating={!!win} />
        <strong>{question}</strong>
      </div>
      <div className="checkActions">
        <button
          onClick={() => {
            checks.dismiss();
            p.write(suggestion);
            tab("Chat");
            show(true);
          }}
        >
          Let’s chat
        </button>
        <button onClick={checks.later}>In 15 min</button>
        <button onClick={checks.dismiss}>Dismiss</button>
      </div>
    </div>
  );
  const panel = (
    <section className="desk" aria-label="BOBA desk buddy">
      <div className="deskTop">
        <span>
          <PawPrint size={18} />
          Desk buddy
        </span>
        {desktop && (
          <button onClick={() => pin(!pinned)}>
            {pinned ? "Expand" : "Pin on top"}
          </button>
        )}
        {!desktop && pip && (
          <button onClick={() => (win ? move(null) : float())}>
            {win ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
            {win ? "Dock" : "Float"}
          </button>
        )}
        <button
          aria-label="Close desk buddy"
          onClick={() => {
            pin(false);
            show(false);
            move(null);
          }}
        >
          <X size={20} />
        </button>
      </div>
      {failed && <small>Pop-out unavailable. Use this panel instead.</small>}
      {card || (
        <div className="deskHero">
          <button
            className="pet"
            aria-label="Pet BOBA"
            onClick={() => pat((n) => n + 1)}
          >
            <Sparkles size={21} />
            <Mascot face={face} floating={!!win} />
          </button>
          <div role="status">{message}</div>
        </div>
      )}
      <div className="deskTabs">
        {["Focus", "Chat", "Check-ins"].map((name) => (
          <button
            key={name}
            aria-pressed={view === name}
            onClick={() => tab(name)}
          >
            {name}
          </button>
        ))}
      </div>
      {view === "Check-ins" ? (
        <div className="checkSettings">
          <strong>When should I check in?</strong>
          <div className="choices">
            {frequencies.map((name) => (
              <button
                key={name}
                aria-pressed={checks.frequency === name}
                onClick={() => checks.select(name)}
              >
                {name}
              </button>
            ))}
          </div>
          <small>
            Timed check-ins also appear after focus sessions and breaks. I’ll
            wait while your timer is active or you’re writing.
          </small>
          <small>Local prompts only. You decide what to send.</small>
          {checks.frequency !== "Off" && (
            <div className="choices">
              {checks.snoozed && !checks.ready ? (
                <button onClick={checks.dismiss}>Cancel snooze</button>
              ) : (
                <button onClick={checks.later}>Snooze 15 min</button>
              )}
            </div>
          )}
        </div>
      ) : chat ? (
        <div className="quickChat">
          <small>
            {p.mode} · {p.model === "demo" ? "Scripted demo" : p.model}
          </small>
          <div className="lastReply" aria-live="polite">
            {p.problem ||
              (p.busy
                ? "Thinking…"
                : p.reply || "Send a message to start our chat.")}
          </div>
          <div className="chatLine">
            <input
              aria-label="Desk message"
              placeholder="Message BOBA"
              disabled={p.busy || p.blocked}
              value={p.draft}
              maxLength={3000}
              onChange={(e) => p.write(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.nativeEvent.isComposing)
                  void p.send();
              }}
            />
            <button
              aria-label="Send desk message"
              disabled={p.busy || p.blocked || !p.draft.trim()}
              onClick={() => void p.send()}
            >
              <ArrowUp size={20} />
            </button>
          </div>
          <small>
            {p.blocked
              ? "Close the other dialog first."
              : "Shares your current chat and draft."}{" "}
            {running && clock}
          </small>
        </div>
      ) : (
        <>
          <div className="choices">
            {[15, 25, 50, 5].map((n) => (
              <button
                key={n}
                aria-pressed={s.minutes === n}
                disabled={running || paused}
                onClick={() => choose(n)}
              >
                {n === 5 && <Coffee size={15} />}
                {n} min
              </button>
            ))}
          </div>
          <input
            aria-label="Focus task"
            className="deskTask"
            placeholder="Give this session a goal"
            value={task}
            maxLength={80}
            onChange={(e) => label(e.target.value)}
          />
          <div className="digits" role="timer">
            {clock}
          </div>
          <progress
            aria-label="Progress"
            value={s.minutes * 60 - left}
            max={s.minutes * 60}
          />
          <div className="deskActions">
            <button className="startTimer" onClick={toggle}>
              {running ? <Pause size={17} /> : <Play size={17} />}
              {running
                ? "Pause"
                : paused
                  ? "Resume"
                  : s.done
                    ? "Start again"
                    : rest
                      ? "Start break"
                      : "Start focus"}
            </button>
            <button aria-label="Reset timer" onClick={() => choose(s.minutes)}>
              <RotateCcw size={18} />
            </button>
          </div>
          <small>
            {s.total} focus {s.total === 1 ? "session" : "sessions"} today
          </small>
        </>
      )}
    </section>
  );
  return (
    <>
      <button
        className="deskButton"
        aria-label="Desk buddy"
        title="Desk buddy"
        onClick={() => (win ? win.focus() : show(true))}
      >
        <Timer size={18} />
        <span>
          {running || paused ? clock : s.done ? "Done!" : "Desk buddy"}
        </span>
      </button>
      {!visible && card && createPortal(card, document.body)}
      {visible &&
        (win ? (
          createPortal(panel, win.document.body)
        ) : (
          <dialog
            ref={modal}
            className="deskDialog"
            onCancel={() => {
              pin(false);
              show(false);
            }}
          >
            {panel}
          </dialog>
        ))}
    </>
  );
}
