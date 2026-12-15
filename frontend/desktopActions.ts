import { useEffect } from "react";

const host = window as Window & {
  chrome?: { webview?: EventTarget };
  pywebview?: {
    api?: {
      desktop_token?: () => Promise<string>;
      open_tool?: (name: string) => Promise<boolean>;
      alert_pet?: (text: string) => Promise<boolean>;
    };
  };
};

export async function desktopToken() {
  return (await host.pywebview?.api?.desktop_token?.()) || "";
}

export async function openTool(message: string) {
  const match =
    /^(?:hey )?(?:boba[, ]+)?(?:please )?(?:open|launch|start) (calculator|notepad)[.!]?$/i.exec(
      message.trim(),
    );
  const open = host.pywebview?.api?.open_tool;
  if (!match || !open) return;
  const name = match[1].toLowerCase();
  const title = name === "calculator" ? "Calculator" : "Notepad";
  return (await open(name))
    ? "Opening " + title + "."
    : "I couldn’t open " + title + ".";
}

export function useReminders(email: string) {
  useEffect(() => {
    const bridge = host.chrome?.webview;
    if (!email || !bridge) return;
    let stopped = false,
      checking = false;
    async function check() {
      const notify = host.pywebview?.api?.alert_pet;
      if (checking || !notify || stopped) return;
      checking = true;
      try {
        const r = await fetch("/chat/due");
        if (!r.ok) return;
        const due: { id: number; label: string }[] = await r.json();
        if (!due.length || stopped) return;
        const first = due[0];
        if ((await notify(first.label)) && !stopped) {
          await fetch("/chat/due/" + first.id, { method: "POST" });
        }
      } catch {
        // An unacknowledged reminder will be retried on the next desktop pulse.
      } finally {
        checking = false;
      }
    }
    function pulse(event: Event) {
      if ((event as MessageEvent).data === "boba-reminders") void check();
    }
    bridge.addEventListener("message", pulse);
    void check();
    return () => {
      stopped = true;
      bridge.removeEventListener("message", pulse);
    };
  }, [email]);
}
