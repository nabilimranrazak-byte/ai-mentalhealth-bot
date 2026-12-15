import { desktopToken } from "./desktopActions";
import { useState, useEffect, useRef } from "react";
import { Mic, MicOff, PhoneOff, AudioLines, X } from "lucide-react";

type Step =
  | "Ready"
  | "Starting"
  | "Listening"
  | "Hearing you"
  | "Transcribing"
  | "Thinking"
  | "Speaking"
  | "Paused"
  | "Stopped";
type Turn = {
  active_style?: string;
  pet_reaction?: string;
  reply: string;
  conversation_id: number;
  source: string;
  references: number[];
  semantic_match: boolean;
};
type Props = {
  id: number | null;
  mode: string;
  model: string;
  close: () => void;
  append: (text: string, turn: Turn) => void;
};

export default function Voice({ id, mode, model, close, append }: Props) {
  const voices = {
    af_heart: "Heart · warm",
    af_bella: "Bella · bright",
    am_michael: "Michael · relaxed",
    amy: "Amy · original Piper",
  };
  const [voice, selectVoice] = useState(() => {
    const v = localStorage.getItem("boba.voice");
    return v && Object.hasOwn(voices, v) ? v : "af_heart";
  });
  const [speed, setSpeed] = useState(() => {
    const n = Number(localStorage.getItem("boba.speed"));
    return n >= 0.85 && n <= 1.15 ? n : 1;
  });
  const [previewing, previewState] = useState(false);
  const previewController = useRef<AbortController | null>(null);
  const sample = useRef<AudioContext | null>(null);
  const [step, display] = useState<Step>("Ready");
  const [problem, error] = useState("");
  const [you, caption] = useState("");
  const [reply, say] = useState("");
  const [muted, mute] = useState(false);
  const phase = useRef<Step>("Ready");
  const cid = useRef(id);
  const audio = useRef<AudioContext | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const node = useRef<AudioWorkletNode | null>(null);
  const playback = useRef<AudioBufferSourceNode | null>(null);
  const controller = useRef(new AbortController());
  const meter = useRef<HTMLMeterElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const silenced = useRef(false);
  const frames = useRef<Int16Array[]>([]);
  const voiced = useRef(0),
    quiet = useRef(0),
    trigger = useRef(0);
  const delay = useRef(0);
  const idle = useRef(0);
  function reset(next: Step) {
    phase.current = next;
    display(next);
    frames.current = [];
    voiced.current = 0;
    quiet.current = 0;
    trigger.current = 0;
    if (meter.current) meter.current.value = 0;
  }
  function listen() {
    reset(silenced.current ? "Paused" : "Listening");
    idle.current = Date.now();
  }
  function interrupt() {
    const current = playback.current;
    if (current) {
      current.onended = null;
      current.stop();
      playback.current = null;
    }
    listen();
  }
  function stopPreview() {
    previewController.current?.abort();
    previewController.current = null;
    if (sample.current) void sample.current.close();
    sample.current = null;
    previewState(false);
  }
  async function preview() {
    if (previewing) {
      stopPreview();
      return;
    }
    const controller = new AbortController();
    previewController.current = controller;
    previewState(true);
    error("");
    try {
      const context = new AudioContext();
      sample.current = context;
      await context.resume();
      const response = await request(
        "/voice/speak",
        JSON.stringify({
          voice,
          speed,
          text: "Hey, I'm Boba. How was your day? We can talk it through, or just take a minute.",
        }),
        controller.signal,
      );
      const clip = await context.decodeAudioData(await response.arrayBuffer());
      if (controller.signal.aborted) return;
      const player = context.createBufferSource();
      player.buffer = clip;
      player.connect(context.destination);
      player.onended = () => {
        if (!controller.signal.aborted) stopPreview();
      };
      player.start();
    } catch (e) {
      if (!controller.signal.aborted) {
        stopPreview();
        error((e as Error).message);
      }
    }
  }
  function stop() {
    stopPreview();
    controller.current.abort();
    if (playback.current) {
      playback.current.onended = null;
      playback.current.stop();
      playback.current = null;
    }
    stream.current?.getTracks().forEach((track) => track.stop());
    stream.current = null;
    node.current?.disconnect();
    node.current = null;
    if (audio.current) void audio.current.close();
    audio.current = null;
    silenced.current = false;
    mute(false);
    reset("Stopped");
  }
  function end() {
    stop();
    close();
  }
  useEffect(() => {
    dialog.current?.showModal();
    function hidden() {
      if (document.hidden) {
        stopPreview();
        if (audio.current) stop();
      }
    }
    document.addEventListener("visibilitychange", hidden);
    window.addEventListener("pagehide", stop);
    return () => {
      document.removeEventListener("visibilitychange", hidden);
      window.removeEventListener("pagehide", stop);
      stop();
    };
  }, []);
  function pause() {
    const off = !silenced.current;
    silenced.current = off;
    mute(off);
    stream.current?.getAudioTracks().forEach((track) => (track.enabled = !off));
    if (["Listening", "Hearing you", "Paused"].includes(phase.current))
      listen();
  }
  async function request(
    path: string,
    body: BodyInit,
    signal: AbortSignal,
    raw = false,
  ) {
    const response = await fetch(path, {
      method: "POST",
      signal,
      body,
      headers: {
        "Content-Type": raw ? "application/octet-stream" : "application/json",
      },
    });
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw Error(
        typeof data.detail === "string"
          ? data.detail
          : "Voice request failed. Please try again.",
      );
    }
    return response;
  }
  async function processTurn(pcm: Int16Array[]) {
    const signal = controller.current.signal;
    reset("Transcribing");
    try {
      const data = new Int16Array(pcm.length * 320);
      pcm.forEach((frame, i) => data.set(frame, i * 320));
      const { text } = await (
        await request("/voice/transcribe", data.buffer, signal, true)
      ).json();
      if (signal.aborted) return;
      if (!text) {
        error("I missed that. Please try again.");
        listen();
        return;
      }
      error("");
      caption(text);
      say("");
      reset("Thinking");
      const turn: Turn = await (
        await request(
          "/chat/text",
          JSON.stringify({
            message: text,
            mode,
            model,
            conversation_id: cid.current,
            spoken: true,
            desktop_token: await desktopToken(),
          }),
          signal,
        )
      ).json();
      if (signal.aborted) return;
      cid.current = turn.conversation_id;
      append(text, turn);
      say(turn.reply);
      const response = await request(
        "/voice/speak",
        JSON.stringify({ text: turn.reply, voice, speed }),
        signal,
      );
      const bytes = await response.arrayBuffer();
      if (signal.aborted) return;
      const buffer = await audio.current!.decodeAudioData(bytes);
      if (signal.aborted) return;
      const output = audio.current!.createBufferSource();
      output.buffer = buffer;
      output.connect(audio.current!.destination);
      playback.current = output;
      output.onended = () => {
        if (!signal.aborted) {
          playback.current = null;
          delay.current = Date.now() + 240;
          listen();
        }
      };
      reset("Speaking");
      delay.current = Date.now() + 280;
      output.start();
    } catch (e) {
      if (!signal.aborted) {
        stop();
        error((e as Error).message);
      }
    }
  }
  function frame(samples: Int16Array) {
    const current = phase.current;
    if (
      silenced.current ||
      Date.now() < delay.current ||
      !["Listening", "Hearing you", "Speaking"].includes(current)
    )
      return;
    if (current === "Listening" && Date.now() - idle.current > 90000) {
      stop();
      error("Voice stopped after 90 seconds of silence.");
      return;
    }
    const level =
      Math.sqrt(
        samples.reduce((total, n) => total + n * n, 0) / samples.length,
      ) / 32768;
    if (meter.current) meter.current.value = Math.min(level * 12, 1);
    const speaking = current === "Speaking";
    frames.current.push(samples);
    if (current !== "Hearing you") {
      if (frames.current.length > 18) frames.current.shift();
      trigger.current =
        level > (speaking ? 0.045 : 0.014)
          ? trigger.current + 1
          : Math.max(0, trigger.current - 1);
      if (trigger.current < (speaking ? 8 : 4)) return;
      if (speaking) {
        const pre = frames.current;
        interrupt();
        frames.current = pre;
      }
      phase.current = "Hearing you";
      display("Hearing you");
      voiced.current = 4;
      error("");
    }
    if (level > 0.009) {
      quiet.current = 0;
      voiced.current++;
    } else quiet.current++;
    if (quiet.current >= 45 || frames.current.length >= 2200) {
      if (voiced.current < 9) {
        listen();
        return;
      }
      void processTurn(frames.current);
    }
  }
  async function start() {
    stopPreview();
    error("");
    reset("Starting");
    controller.current = new AbortController();
    const signal = controller.current.signal;
    try {
      if (!navigator.mediaDevices?.getUserMedia)
        throw Error("Use Chrome or Edge on localhost to talk.");
      const context = new AudioContext({ sampleRate: 16000 });
      audio.current = context;
      await context.resume();
      await request("/voice/ready", JSON.stringify({ voice }), signal);
      await context.audioWorklet.addModule("/microphone.js");
      if (signal.aborted) return;
      const input = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      if (signal.aborted) {
        input.getTracks().forEach((t) => t.stop());
        return;
      }
      stream.current = input;
      const capture = new AudioWorkletNode(context, "boba-microphone");
      node.current = capture;
      input.getAudioTracks()[0].onended = () => {
        if (!signal.aborted) {
          stop();
          error("Microphone disconnected.");
        }
      };
      capture.port.onmessage = (e) => {
        if (!signal.aborted) frame(e.data);
      };
      context.createMediaStreamSource(input).connect(capture);
      capture.connect(context.destination);
      listen();
    } catch (e) {
      if (signal.aborted) return;
      stop();
      error(
        (e as Error).name === "NotAllowedError"
          ? "Microphone access is blocked. Allow it in browser settings, then retry."
          : (e as Error).message,
      );
    }
  }
  const inactive = step === "Ready" || step === "Stopped";
  return (
    <dialog
      ref={dialog}
      className="voice"
      onCancel={(e) => {
        e.preventDefault();
        end();
      }}
      aria-label="Talk to BOBA"
    >
      <button className="closeVoice" aria-label="Close voice" onClick={end}>
        <X />
      </button>
      <h4>
        {mode} · {model === "demo" ? "Scripted demo" : model}
      </h4>
      <img
        alt=""
        src={
          "/boba_" +
          (step === "Speaking"
            ? "happy"
            : step === "Thinking" || step === "Transcribing"
              ? "thinking"
              : step === "Listening" || step === "Hearing you"
                ? "listening"
                : "idle") +
          ".png"
        }
      />
      <h2 aria-live="polite">{inactive ? "Talk to BOBA" : step}</h2>
      {!inactive && (
        <meter
          min={0}
          max={1}
          value={0}
          ref={meter}
          aria-label="Microphone level"
        />
      )}
      {inactive && (
        <p>
          Speak in English and pause to send. I’ll reply aloud and listen again.
          Headphones help prevent echo.
        </p>
      )}
      {inactive && (
        <div className="voicePrefs">
          <div>
            <select
              aria-label="Speaking voice"
              value={voice}
              onChange={(e) => {
                stopPreview();
                selectVoice(e.target.value);
                localStorage.setItem("boba.voice", e.target.value);
              }}
            >
              {Object.entries(voices).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
            <button className="preview" onClick={preview}>
              {previewing ? "Stop" : "Preview"}
            </button>
          </div>
          {voice !== "amy" && (
            <label>
              Speed
              <input
                aria-label="Speaking speed"
                type="range"
                min="0.85"
                max="1.15"
                step="0.05"
                value={speed}
                onChange={(e) => {
                  stopPreview();
                  setSpeed(Number(e.target.value));
                  localStorage.setItem("boba.speed", e.target.value);
                }}
              />
              <span>{speed.toFixed(2)}×</span>
            </label>
          )}
        </div>
      )}
      {problem && <p role="alert">{problem}</p>}
      {!inactive && (
        <div className="captions">
          {you && (
            <p>
              <strong>You</strong> {you}
            </p>
          )}
          {reply && (
            <p>
              <strong>BOBA</strong> {reply}
            </p>
          )}
        </div>
      )}
      {inactive ? (
        <button className="primary" onClick={start}>
          <Mic size={18} />
          Start talking
        </button>
      ) : (
        <div className="callActions">
          <button disabled={!stream.current} onClick={pause}>
            {muted ? <Mic /> : <MicOff />}
            {muted ? "Unmute" : "Mute"}
          </button>
          {step === "Speaking" && (
            <button onClick={interrupt}>
              <AudioLines />
              Interrupt
            </button>
          )}
          <button onClick={end}>
            <PhoneOff />
            End
          </button>
        </div>
      )}
      <footer>Audio stays local. Transcripts are saved in this chat.</footer>
    </dialog>
  );
}
