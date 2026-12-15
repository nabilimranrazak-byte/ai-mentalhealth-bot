import { useEffect, useRef, useState } from "react";

type Entry = { role: string; content: string };
type State = {
  email: string;
  id: number | null;
  entries: Entry[];
  busy: boolean;
  blocked: boolean;
  mode: string;
  model: string;
  excluded: boolean;
  send: (message: string, spoken: boolean) => Promise<string>;
};
type Request = {
  channel: string;
  action: string;
  spoken: boolean;
  session: number;
  context: string;
  text: string;
};

export function useQuickChat(s: State) {
  const [session, setSession] = useState<number | null>(null);
  const [refresh, refreshNow] = useState(0);
  const [result, finish] = useState("");
  const version = useRef(0);
  const sending = useRef(false);
  const host = window as Window & {
    chrome?: { webview?: EventTarget };
    pywebview?: { api?: { quick_state?: (data: object) => Promise<void> } };
  };
  const context = JSON.stringify([s.email, s.id]);
  useEffect(() => {
    const bridge = host.chrome?.webview;
    if (!bridge) return;
    function receive(e: Event) {
      const data = (e as MessageEvent<Request>).data;
      if (data?.channel !== "boba-quick") return;
      if (data.action === "close") {
        setSession(null);
      } else if (data.action === "open") {
        setSession(data.session);
        refreshNow((n) => n + 1);
        if (!sending.current) finish("");
      } else if (
        data.action === "send" &&
        !sending.current &&
        data.session === session
      ) {
        if (!s.email || s.busy || s.blocked || data.context !== context) {
          finish("Chat changed. Please try again.");
          return;
        }
        sending.current = true;
        finish("");
        void s.send(data.text, !!data.spoken).then((error) => {
          sending.current = false;
          finish(error || "sent");
        });
      }
    }
    bridge.addEventListener("message", receive);
    return () => bridge.removeEventListener("message", receive);
  });

  useEffect(() => {
    if (session === null) return;
    const publish = () => {
      const label = !s.email
        ? "Sign in via Full chat"
        : s.blocked
          ? "Finish voice or settings first"
          : s.busy
            ? "Thinking…"
            : s.mode +
              " · " +
              (s.model === "demo" ? "Scripted demo" : s.model) +
              (s.excluded ? " · Excluded" : "");
      const entries = s.entries
        .slice(-8)
        .map((m) => [m.role === "user" ? "You" : "BOBA", m.content]);
      if (result && result !== "sent") entries.push(["", result]);
      const history = !s.email
        ? [["", "Open Full chat to sign in to BOBA."]]
        : entries.length
          ? entries
          : [["", "What’s on your mind? Type /help for desktop actions."]];
      void host.pywebview?.api
        ?.quick_state?.({
          session,
          version: ++version.current,
          context,
          label,
          history,
          blocked: !s.email || s.busy || s.blocked,
          result,
        })
        .catch(() => {});
    };
    publish();
    window.addEventListener("pywebviewready", publish);
    return () => window.removeEventListener("pywebviewready", publish);
  }, [
    session,
    refresh,
    context,
    s.entries,
    s.mode,
    s.model,
    s.busy,
    s.blocked,
    s.excluded,
    result,
  ]);
}
