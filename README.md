# Resume AI — talk to your resume

A web app that reads your whole resume and answers **any** question about it — for
you or for a recruiter. Upload a PDF/DOCX/TXT (or paste text), then chat with it or
use the one-click tools: **Analyze & score**, **Improve bullets**, **Recruiter view**,
**Tailor to a job**.

It works with **whatever AI API key you have** — Anthropic (Claude), OpenAI (GPT),
or any OpenAI-compatible provider (Groq, OpenRouter, Together, a local model…).
Your key stays on your machine in a `.env` file and is never sent to the browser.

---

## 1. Install (one time)

Open a terminal **in this folder** (`E:\ai agent`) and run:

```bash
python -m pip install -r requirements.txt
```

> On this machine use `python` (Anaconda), **not** `python3`.

---

## 2. Connect your API key  ← this is the part you asked about

**Step 1.** Make a copy of the template and name it `.env`:

```bash
copy .env.example .env        # Windows
# cp .env.example .env        # Mac/Linux
```

**Step 2.** Open `.env` in any text editor and fill in three things, depending on
which key you have. Pick ONE of the blocks below.

### If your key is from Anthropic (Claude)
```ini
LLM_PROVIDER=anthropic
LLM_API_KEY=sk-ant-xxxxxxxxxxxxxxxx
LLM_MODEL=claude-opus-5
LLM_BASE_URL=
```

### If your key is from OpenAI (ChatGPT / GPT-4o)
```ini
LLM_PROVIDER=openai
LLM_API_KEY=sk-xxxxxxxxxxxxxxxx
LLM_MODEL=gpt-4o-mini
LLM_BASE_URL=
```

### If your key is from Groq (free & fast)
```ini
LLM_PROVIDER=openai
LLM_API_KEY=gsk_xxxxxxxxxxxxxxxx
LLM_MODEL=llama-3.3-70b-versatile
LLM_BASE_URL=https://api.groq.com/openai/v1
```

### If your key is from OpenRouter (access to many models)
```ini
LLM_PROVIDER=openai
LLM_API_KEY=sk-or-xxxxxxxxxxxxxxxx
LLM_MODEL=meta-llama/llama-3.1-70b-instruct
LLM_BASE_URL=https://openrouter.ai/api/v1
```

That's it — the rule of thumb:
- **Anthropic key** → `LLM_PROVIDER=anthropic`, leave `LLM_BASE_URL` blank.
- **Anything else** → `LLM_PROVIDER=openai`, and set `LLM_BASE_URL` to that
  provider's URL (blank only for real OpenAI).

Save the file. Done — no code changes needed.

---

## 3. Run it

```bash
python app.py
```

Then open **http://127.0.0.1:5000** in your browser.

You can also just double-click **`run.bat`** on Windows.

The bottom-left dot shows the connection: **green** = key detected,
**red** = add your key to `.env`.

---

## Architecture

```mermaid
flowchart LR
  browser["Browser UI<br/>resume + chat state in memory"]
  flask["Flask routes<br/>upload, chat, one-click tools"]
  parser["PDF / DOCX / text parser"]
  prompts["Prompt builder"]
  adapter["Provider adapter<br/>Anthropic or OpenAI-compatible"]
  model["Configured model API"]

  browser -->|upload| flask
  flask --> parser
  parser -->|extracted text| browser
  browser -->|resume + messages| flask
  flask --> prompts
  prompts --> adapter
  adapter --> model
  model -->|streamed response| adapter
  adapter -->|server-sent events| browser
```

Resume text is held in browser memory and sent to the Flask server with chat/tool
requests; the server includes it in the prompt sent to the configured model
provider. The API key stays in the server-side `.env`, but resume content is
shared with that provider. There is no database or persistent resume store.

## Component map

| File | What it does |
|------|--------------|
| `app.py` | Flask server: upload, chat (Server-Sent Events streaming), tools |
| `llm.py` | Provider-flexible AI layer (Anthropic + OpenAI-compatible) with streaming |
| `resume_parser.py` | Extracts text from PDF / DOCX / TXT |
| `prompts.py` | The persona + one-click tool instructions |
| `templates/index.html`, `static/…` | The dark, modern chat UI (vanilla HTML/CSS/JS) |

The resume text is put into the system prompt so the model always answers grounded
in your actual resume, and responses are streamed token-by-token for a live
"typing" feel. Answers are intentionally varied so repeated questions don't repeat.

## Troubleshooting
- **Red dot / "No API key"** → you haven't created `.env` or left `LLM_API_KEY` blank.
- **"model not found"** → the `LLM_MODEL` name doesn't match your provider; use one
  from the blocks above.
- **Scanned PDF won't read** → it's an image; paste the text instead.
