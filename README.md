# BOBA · Personal AI companion

BOBA is a local web companion for students and workers. Switch between Companion, Study, Work and Listen while keeping one conversation. Check in with a mood or revisit a previous chat.

![BOBA chat screen](docs/desktop.png)

## Desk buddy

Select **Desk buddy** in the header. Pick a 15, 25 or 50 minute focus session, enter an optional task and start the timer. Take a five-minute break between sessions. Click BOBA for a reaction or use **Chat** to continue your current conversation with the same draft and model.

Choose **Float** to keep BOBA above other windows on browsers that support Document Picture-in-Picture. Keep the main tab open and use **Dock** to return. Other browsers can use the in-page panel.

Closing the panel keeps the timer running. The timer and daily focus count are saved per account in this browser when local storage is available. They do not sync between devices. Reloading clears the task label. Breaks do not count as focus sessions.

### Optional check-ins

Open **Desk buddy → Check-ins**. Choose **After sessions** for focus and break endings, or choose **30 min** or **60 min** to add periodic prompts. The default is **Off**. The schedule and snooze setting are saved in this browser per account. Keep BOBA open for in-app prompts.

BOBA waits during active or paused timers, while you have a draft, and while a reply is in progress. Choose **In 15 min** to snooze, **Dismiss** to skip, or **Let’s chat** to prepare an editable draft. The prompts use local templates based on your mode or current session. Your focus goal may appear in the prompt and draft. Only sending the draft adds it to your conversation.

To run the browser check after building the frontend, install Chrome and the Python package `playwright` in the backend environment. Run `python tests/desk_check.py` from the repository root. The check uses a temporary database and demo chat.

## Talk to BOBA

On a fresh Windows checkout or when upgrading from the original Piper version run **Setup Voice.cmd** once before launching. This installs the speech packages, downloads the [Kokoro model and voices](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0) (about 354 MB) and the [Amy medium voice](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/amy/medium) and caches [Faster Whisper base](https://huggingface.co/Systran/faster-whisper-base). These model files are not included in source control. Restart the server and rebuild the frontend if updating an existing checkout.

1. Open the local app in Chrome or Edge, sign in, choose an Ollama model and select a conversation mode. Demo answers are still scripted.
2. Click the microphone beside Send. Preview Heart (default), Bella or Michael and adjust Kokoro speed from 0.85× to 1.15×. Amy uses the original Piper engine. This browser remembers voice and speed across sessions. Preview plays a fixed sample without opening your microphone. Select **Start talking**. Allow microphone access for the local site.
3. Speak English. A pause of about 0.9 seconds sends the turn automatically. BOBA transcribes the audio, produces a short reply and speaks it with the selected local voice. Cold startup may take longer. Each turn is limited to about 44 seconds.
4. Once playback starts you can speak over BOBA or press **Interrupt**. Use headphones to reduce feedback. During transcription and thinking, wait for playback before speaking again.
5. **Mute** disables the microphone track. **End**, Escape or hiding the tab releases it. Voice also stops after 90 seconds waiting in silence.

Audio is processed in memory on localhost. Transcripts and replies are saved like typed messages, including the same opt-in recall behaviour. Ending a call stops capture and playback. A turn already sent may still be saved. Check transcripts for mistakes. The English voice is not a translation service.

## Phase 2 · Memory and personality

Open **Memory & style** to choose Balanced, Playful, Calm or Direct and set a nickname. Enable **Remember across chats** and save. Pick an Ollama model, tell BOBA a fictional detail, then open New chat and ask about it. Expand **Earlier chats consulted** to see source conversations. The scripted demo does not use memory.

For semantic memory run \`ollama pull all-minilm\` once (about 45 MB). Keep a chat model like Llama 3.2 selected. BOBA automatically combines local 384-dimensional embeddings with keyword matches and simple English/Malay aliases. For example, try “I commute to university by bicycle every day.” In a new chat ask “How do I travel to campus?” Look for **Matched by meaning** under the reply. English paraphrases work best.

Recall looks at the most recent 500 user messages from other chats and selects at most three excerpts, each up to 360 characters. Vectors stay in a bounded in-process cache and are rebuilt on demand. Disabling memory, excluding a chat or deleting a chat clears that profile’s cache. Without the embedding model, on a failed request, or after a 15-second timeout, keyword recall continues. Similarity scores are estimates. It can miss paraphrases and older details. Try “Where did we leave off?” to resume the latest eligible topic. Use saved notes for lasting preferences. Notes are sent to local AI with every memory-enabled turn. Never store secrets.

Use **Exclude from recall** in an existing chat to keep it out of other chats and prevent it from using saved notes or prior chats. The open chat still uses its own recent context. Turning recall off preserves notes and chat history. Clear notes and save to erase them. Removing a chat cannot erase information already repeated elsewhere. Your nickname and tone apply independently. Mood entries are never searched.

Restart the app after updating. Build the frontend again if using an existing checkout. A new settings table is created on startup alongside existing data.

## Run on Windows

### BOBA Desktop

With Python 3.11, Node.js 22, npm and the Microsoft Edge WebView2 Runtime installed, double-click **Start BOBA Desktop.cmd**. The launcher sets up the local environment and builds the interface on first use. It opens a Windows application using pywebview and WebView2. No external browser tab is needed. This source build still needs the project folder and its dependencies.

* Sign in with your existing local profile. The desktop launcher uses the same backend database as the browser launcher in this checkout. Sign-in cookies, timers and check-in preferences are separate in the local `.desktop-profile` folder. Keep that folder private.
* A separate animated tabby appears in the lower right. Drag the cat to move it, click to pet it or double-click to open chat. Empty pixels let clicks through. Right-click BOBA or the tray icon to hide or show the pet. Closing chat leaves the cat on screen.
* BOBA blinks, watches the pointer, twitches its ears, waves and naps after 90 seconds without pet interaction. Pointer positions are used locally to draw the eyes. The pet uses vector paths rendered with aggdraw and Pillow, installed by the launcher. The chat and tray icons still use the original artwork.
* Select **Desk buddy → Pin on top** for a compact window. Drag its title bar to move it. **Expand** restores the previous window size.
* Closing the Windows window hides BOBA. Double-click the cat in the notification area to reopen it. Right-click the icon and select **Quit BOBA** to stop the window and local server. In-app check-ins stay inside BOBA while hidden.
* The desktop server listens on 127.0.0.1 port 8765. If the port is busy, check the tray for an existing instance. For diagnostic output run `.venv\Scripts\python BOBA\desktop.py` from the project root.

After changing frontend code, run `npm --prefix frontend run build` and restart BOBA. To check the Windows host, run `.venv\Scripts\python tests\desktop_check.py` after setup. It opens a temporary profile, tests pinning and tray actions, then quits.

### Browser version

Install Python 3.11 and Node.js 22 with npm. Double-click **Start BOBA.cmd**. First launch installs dependencies and builds the UI. Keep the terminal open while using [BOBA](http://127.0.0.1:8000). Press Ctrl+C to stop. If installation is interrupted, use the commands below.

Create a local profile with a fictional address such as student@example.com and a unique password. There is no verification email. Sign in again after 24 hours. The scripted demo uses preset responses and requires no model.

For local generation, start Ollama and install one of the supported models with `ollama pull llama3.2`, `ollama pull llama3` or `ollama pull mistral`. Click the refresh icon and choose an installed model. Model loading may take several minutes. If a model fails, BOBA keeps the draft for retry. No cloud fallback runs.

## Manual setup and development

From the repository root in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r BOBA/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
Set-Location BOBA
..\.venv\Scripts\python run.py
```

Rebuild after frontend changes. For hot reload, run `npm --prefix frontend run dev` from the root in another terminal and use http://127.0.0.1:5173. The API documentation lives at /docs. Copy .env.example to BOBA/.env only for overrides. Keep Ollama on loopback.

## Verification

From the repository root run:

```powershell
.venv\Scripts\python -m pip install pytest
.venv\Scripts\python -m pytest BOBA -q
.venv\Scripts\python benchmark.py
```

The benchmark sends a fictional SQL study prompt to three local models. One run measured 52.2, 8.0 and 9.7 generated tokens per second for Llama 3.2, Llama 3 and Mistral respectively. End-to-end times including loading were 147, 38 and 20 seconds. These are single observations with a 95-token cap, not a quality ranking.

## Scope and privacy

This Phase 2 prototype builds on Nabil Imran's university project. Codex assisted with the React frontend, local inference, session handling and tests. The original FastAPI data models remain. Chat, mood and history routes use cookie sessions instead of accepting a user ID. The old unauthenticated user router, xAI and automatic profile extraction are inactive. Back up any existing database before testing. Start with a fresh SQLite database.

Chats, moods and profile data are stored locally in BOBA/boba.db without disk encryption. Use fictional data. Keep this prototype on localhost. It is not a medical or emergency service. A phone-sized browser layout is included. Native desktop overlays, cross-device sync and long-term memory are later work.
