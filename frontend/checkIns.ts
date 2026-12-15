import { useEffect, useRef, useState } from "react";

const minute = 60_000;
export const frequencies = [
  "Off",
  "After sessions",
  "30 min",
  "60 min",
] as const;
type Frequency = (typeof frequencies)[number];
type Schedule = {
  frequency: Frequency;
  due: number;
  session: boolean;
  snoozed: boolean;
};

function schedule(frequency: Frequency): Schedule {
  const interval = parseInt(frequency);
  return {
    frequency,
    due: interval ? Date.now() + interval * minute : 0,
    session: false,
    snoozed: false,
  };
}

function restore(key: string) {
  try {
    const saved = JSON.parse(localStorage.getItem(key) || "null");
    if (
      saved &&
      frequencies.includes(saved.frequency) &&
      Number.isFinite(saved.due) &&
      typeof saved.snoozed === "boolean"
    )
      return saved as Schedule;
  } catch {}
  return schedule("Off");
}

export function useCheckIns(
  account: string,
  now: number,
  end: number,
  done: boolean,
) {
  const key = "boba.checkIns." + account;
  const [plan, update] = useState(() => restore(key));
  const previousEnd = useRef(end);
  useEffect(() => {
    const finished = previousEnd.current && !end && done;
    previousEnd.current = end;
    if (finished && plan.frequency !== "Off" && !plan.snoozed) {
      update({ ...plan, session: true, due: now });
    }
  }, [end, done, plan, now]);
  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(plan));
    } catch {}
  }, [key, plan]);
  return {
    ...plan,
    ready: plan.frequency !== "Off" && plan.due > 0 && now >= plan.due,
    select: (frequency: Frequency) => update(schedule(frequency)),
    dismiss: () => update(schedule(plan.frequency)),
    later: () =>
      update({ ...plan, due: Date.now() + 15 * minute, snoozed: true }),
  };
}

export function promptFor(
  mode: string,
  goal: string,
  finished: boolean,
  rest: boolean,
) {
  if (finished && rest)
    return [
      "Ready to ease back in?",
      "Help me pick a small task to start after my break.",
    ];
  if (finished)
    return goal
      ? [
          "How did “" + goal + "” go?",
          "I just worked on “" + goal + "”. Help me decide what to do next.",
        ]
      : ["How did that session go?", "Help me reflect on my focus session."];
  switch (mode) {
    case "Study":
      return [
        "Anything you’d like to practise?",
        "Quiz me on what I’m studying. Ask me for the topic first.",
      ];
    case "Work":
      return [
        "Want to sort out your next step?",
        "Help me choose my next priority.",
      ];
    case "Listen":
      return [
        "How are you feeling right now?",
        "I’d like to talk for a bit. Just listen for now.",
      ];
    default:
      return ["Hey, how’s your day going?", "Let’s check in about my day."];
  }
}
