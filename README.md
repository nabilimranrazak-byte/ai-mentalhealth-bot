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

Open **Memory & style** to choose Balanced, Playful, Calm, Direct or Adaptive and set a nickname. Enable **Remember across chats** and save. Pick an Ollama model, tell BOBA a fictional detail, then open New chat and ask about it. Expand **Earlier chats consulted** to see source conversations. The scripted demo does not use memory.

To try **Adaptive**, enable **Remember across chats**, choose Adaptive and save. With a local model selected, repeatedly ask for short answers or concrete examples. The next responses show the selected style under each message. BOBA weights the latest five eligible user turns twice and uses up to 20 eligible turns among the last 80. Repeated cues can shift the style to Direct, Playful, Calm or Teacher. The default is Balanced. Excluding or deleting chats changes future decisions. Choose any fixed style to stop adapting. The app adjusts instructions to the local model without changing model weights.

For semantic memory run \`ollama pull all-minilm\` once (about 45 MB). Keep a chat model like Llama 3.2 selected. BOBA automatically combines local 384-dimensional embeddings with keyword matches and simple English/Malay aliases. For example, try “I commute to university by bicycle every day.” In a new chat ask “How do I travel to campus?” Look for **Matched by meaning** under the reply. English paraphrases work best.

Recall looks at the most recent 500 user messages from other chats and selects at most three excerpts, each up to 360 characters. Vectors stay in a bounded in-process cache and are rebuilt on demand. Disabling memory, excluding a chat or deleting a chat clears that profile’s cache. Without the embedding model, on a failed request, or after a 15-second timeout, keyword recall continues. Similarity scores are estimates. It can miss paraphrases and older details. Try “Where did we leave off?” to resume the latest eligible topic. Use saved notes for lasting preferences. Notes are sent to local AI with every memory-enabled turn. Never store secrets.

Use **Exclude from recall** in an existing chat to keep it out of other chats and prevent it from using saved notes or prior chats. The open chat still uses its own recent context. Turning recall off preserves notes and chat history. Clear notes and save to erase them. Removing a chat cannot erase information already repeated elsewhere. Your nickname and tone apply independently. Mood entries are never searched.

Restart the app after updating. Build the frontend again if using an existing checkout. A new settings table is created on startup alongside existing data.

## Run on Windows

### BOBA Desktop

With Python 3.11, Node.js 22, npm and the Microsoft Edge WebView2 Runtime installed, double-click **Start BOBA Desktop.cmd**. The launcher sets up the local environment and builds the interface on first use. It opens a Windows application using pywebview and WebView2. No external browser tab is needed. This source build still needs the project folder and its dependencies.

* Sign in with your existing local profile. The desktop launcher uses the same backend database as the browser launcher in this checkout. Sign-in cookies, timers and check-in preferences are separate in the local `.desktop-profile` folder. Keep that folder private.
* A separate animated tabby appears in the lower right. Drag the cat to move it, click to pet it or double-click to open Quick chat. Empty pixels let clicks through. Right-click BOBA or the tray icon to hide or show the pet. Closing chat leaves the cat on screen.
* BOBA blinks, watches the pointer, twitches its ears, waves and naps after 90 seconds without pet interaction. Pointer positions are used locally to draw the eyes. The pet uses vector paths rendered with aggdraw and Pillow, installed by the launcher. The chat and tray icons still use the original artwork.
* Select **Desk buddy → Pin on top** for a compact window. Drag its title bar to move it. **Expand** restores the previous window size.
* Closing the Windows window hides BOBA. Double-click the cat in the notification area to reopen it. Right-click the icon and select **Quit BOBA** to stop the window and local server. In-app check-ins stay inside BOBA while hidden.
* The desktop server listens on 127.0.0.1 port 8765. If the port is busy, check the tray for an existing instance. For diagnostic output run `.venv\Scripts\python BOBA\desktop.py` from the project root.

#### Quick chat without the main window

Run **Start BOBA Pet.cmd** to launch with the main window hidden. Double-click the desktop cat or choose **Quick chat** from its right-click menu. Type and press Enter or select **Send**. Escape closes the panel. BOBA pauses walking while you chat.

Quick chat displays the last eight messages of the current conversation, including full replies even when automatic bubbles are disabled. It shares the active mode, model, history and memory settings with the main app. Each window has its own draft. Use **Full chat** for sign-in, older chats or changing models. A fresh launch starts a new conversation. Check the model label to see whether local AI or the scripted demo is active.

#### Start with Windows and stay signed in

After initial setup you can put a shortcut in your Windows account's `shell:startup` folder. Set its target to the absolute path of `.venv\Scripts\pythonw.exe` and pass the quoted absolute path of `BOBA\desktop.py` followed by `--pet`. Set the working directory to the repository root. The shortcut starts the pet after Windows sign-in. Remove the shortcut to stop autostart. Moving the project requires updating the paths.

The desktop app renews a valid session for 90 days when opened, at most once per day. Logging out revokes that session. An expired session or a new profile requires a fresh login. Anyone with access to your unlocked Windows account can use your signed-in BOBA profile. The browser launcher keeps the 24-hour session limit.

#### Desktop actions

Select an installed local chat model in Full chat. The Windows app uses `llama3.2:latest` on local Ollama for natural-language tool selection, including when another model handles your normal conversations. Run `ollama pull llama3.2` if needed. The existing typed shortcuts below also work in demo mode without AI.

**Try a conversation.** Double-click the pet and type, or press **Talk** with an empty draft. Wait for **Listening**, speak in English and pause to send one turn. Quick chat shows the response as text. Use the microphone in Full chat for continuous spoken replies. **Cancel** or Escape stops a Quick chat recording. The maximum is 30 seconds. On another machine run **Setup Voice.cmd** first, including when upgrading from an older voice installation.

* “Could you bring up something to jot down some notes?” can open Notepad.
* “Mind nudging me to get the laundry in fifteen minutes?” schedules a local reminder. If BOBA asks when, answer in the same chat within five minutes.
* “What's on my plate today?” shows your agenda.
* “Mark my portfolio task as done” asks for confirmation when a single item matches. Say yes or no on the next turn. Explicit numbered shortcuts still act immediately.

The model proposes one action per turn. The app checks the name and arguments before acting. It can request a screen selection, open Calculator or Notepad, read the agenda, add a task or set a reminder. It has no arbitrary shell or file tools. Check the displayed action and time, particularly after dictation. Type `/help` for examples.

#### Read a selected screen area

Ask “What does this error on my screen mean?” or type a question in Quick chat and press **Screen**. The desktop dims. Drag a rectangle around the relevant area. Releasing the mouse shares that area once. Escape, right-click or waiting 45 seconds cancels. Keep passwords and private content outside the selection.

On Windows the desktop launcher installs the local OCR packages. Run `ollama pull qwen3-vl:2b` for visual questions. BOBA sends the selected pixels and any extracted text to Qwen on local Ollama. For straightforward text questions such as error messages it can use Windows OCR and Llama 3.2 to avoid loading a second model. Without Qwen, only text reading is available. Run `.venv\Scripts\python tests/vision_check.py` to verify visual recognition with two text-free images. Screen processing and tool selection use `127.0.0.1:11434`. A downloaded project does not include model weights.

BOBA does not save a screenshot file. The question and answer remain in local conversation history, so answers can contain details from the screen. Screen replies do not appear in automatic desktop bubbles. Text and images from the selection go to an analysis request without tools. The next tool decision sees only the user's new request. Never rely on the model to interpret every detail correctly.

#### Typed shortcuts

| Try typing | Result |
| --- | --- |
| Add task: finish my portfolio | Save a task with a number |
| Remind me in 20 minutes to stretch | Schedule a local reminder |
| Remind me to submit my assignment tomorrow at 3 PM | Schedule by local time |
| Brief me | List open tasks and reminders |
| Show tasks / Show reminders | Show one list |
| Done #1 / Cancel reminder #2 | Remove the numbered item |
| Open Calculator / Open Notepad | Request one of two fixed Windows apps |

Keep BOBA running and signed in to receive reminders. It checks approximately every 15 seconds and catches up after restart. The pet shows the reminder and Windows receives a notification request. If reply bubbles are disabled the notification uses a generic prompt. Notifications may be muted by Windows. Use **Show reminders** to review alerts until dismissed with **Done** or **Cancel reminder**. The agenda is stored separately from chat history. Removing a chat does not remove an item and removing an item does not erase past messages. Agenda actions are unavailable in excluded chats.

Run `.venv\Scripts\python tests/restart_check.py` for a two-process test of pet-only startup, profile persistence, reminders and the briefing. The test intercepts app launches.

#### Pet controls

Right-click BOBA or its tray icon. Three switches are on by default and saved locally for this desktop installation.

* **Walk around** lets BOBA take short walks along the bottom of the current display. Dragging interrupts movement. BOBA alternates between 90 seconds awake and 45 seconds resting when undisturbed.
* **Sit on windows** lets BOBA jump onto the active window when it is wide enough and there is room above it. Try moving a restored window down by about 220 pixels and waiting up to 30 seconds. BOBA follows the window and hops off if it closes or loses its ledge. This uses window geometry only.
* **Show reply bubbles** previews the latest assistant reply for 12 seconds, up to four lines. Turn this off before sharing your screen. Full replies remain in chat. Scripted replies carry a demo label. Excluded chats and private support replies do not show previews.

The pet shows thinking dots while waiting for text replies. Reactions use simple English and Malay cues, emoji and conversation mode. Try “I passed my exam!” or “I feel stressed”. These cues can misread sarcasm or complex feelings.

Run `.venv\Scripts\python tests/tools_check.py --speech` for the optional live tool check. This test creates a disposable profile, displays a synthetic error window and selects part of it. Keep the test window unobstructed. App launches are mocked and the spoken request is generated locally with Piper. The test does not use the physical microphone.

After changing frontend code, run `npm --prefix frontend run build` and restart BOBA. To check the Windows host, run `.venv\Scripts\python tests\desktop_check.py` after setup. It opens a temporary profile, tests walking, perching, bubbles, pinning and tray actions, then quits. Add `--pet` to test hidden startup and `--live` to exercise an installed llama3.2:latest model.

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

Chats, moods and profile data are stored locally in BOBA/boba.db without disk encryption. Use fictional data. Keep this prototype on localhost. It is not a medical or emergency service. A phone-sized browser layout is included. Cross-device sync is still planned.
