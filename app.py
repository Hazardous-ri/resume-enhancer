"""
app.py — Flask backend for the Resume AI chatbot.

Routes:
    GET  /              -> the chat web app
    GET  /api/config    -> is a key connected? which provider/model? (no secrets)
    POST /api/upload    -> extract text from an uploaded resume file
    POST /api/chat      -> stream a reply (Server-Sent Events)
    POST /api/tool      -> stream a one-click tool result (analyze/improve/tailor/...)

The API key lives only on the server (in .env). The browser never sees it.
"""

import json
import os

from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request, stream_with_context

import llm
import prompts
from resume_parser import ALLOWED, extract_text

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB upload cap


def _sse(gen):
    """Wrap a text-chunk generator as a Server-Sent Events response."""

    def event_stream():
        try:
            for chunk in gen():
                yield f"data: {json.dumps({'t': chunk})}\n\n"
        except llm.LLMError as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
        except Exception as e:  # noqa: BLE001 — surface anything else cleanly
            yield f"data: {json.dumps({'error': f'Unexpected error: {e}'})}\n\n"
        yield f"data: {json.dumps({'done': True})}\n\n"

    return Response(stream_with_context(event_stream()), mimetype="text/event-stream")


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/config")
def config():
    return jsonify(llm.status())


@app.post("/api/upload")
def upload():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded."}), 400
    f = request.files["file"]
    if not f.filename:
        return jsonify({"error": "No file selected."}), 400

    ext = f.filename.lower().rsplit(".", 1)[-1] if "." in f.filename else ""
    if ext not in ALLOWED:
        return jsonify({"error": f"Unsupported file type '.{ext}'. Use PDF, DOCX, or TXT."}), 400

    try:
        text = extract_text(f.filename, f.read())
    except Exception as e:  # noqa: BLE001
        return jsonify({"error": str(e)}), 400

    return jsonify({"filename": f.filename, "text": text, "chars": len(text)})


@app.post("/api/chat")
def chat():
    data = request.get_json(force=True, silent=True) or {}
    resume = data.get("resume", "")
    messages = data.get("messages", [])
    if not isinstance(messages, list) or not messages:
        return jsonify({"error": "No messages provided."}), 400

    # Only pass well-formed user/assistant turns on to the LLM. Anything else
    # (non-dict items, "system" or unknown roles) is dropped instead of
    # crashing the request or overriding the server's system prompt.
    clean = [
        {"role": m["role"], "content": str(m["content"])}
        for m in messages
        if isinstance(m, dict)
        and m.get("role") in ("user", "assistant")
        and m.get("content")
    ]
    if not clean or clean[-1]["role"] != "user":
        return jsonify({"error": "The last message must be from the user."}), 400

    system = prompts.build_system(str(resume))

    return _sse(lambda: llm.stream_reply(system, clean))


@app.post("/api/tool")
def tool():
    data = request.get_json(force=True, silent=True) or {}
    resume = data.get("resume", "")
    tool_name = data.get("tool", "")
    extra = data.get("extra", "")

    if not resume or not resume.strip():
        return jsonify({"error": "Upload or paste a resume first."}), 400

    user_msg = prompts.tool_message(tool_name, extra)
    if not user_msg:
        return jsonify({"error": f"Unknown tool '{tool_name}'."}), 400

    system = prompts.build_system(resume)
    messages = [{"role": "user", "content": user_msg}]

    return _sse(lambda: llm.stream_reply(system, messages))


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    print(f"\n  Resume AI running at  http://127.0.0.1:{port}\n")
    # The Werkzeug debugger allows running code from the browser, so keep it
    # opt-in: set FLASK_DEBUG=1 in .env while developing.
    debug = os.getenv("FLASK_DEBUG", "0").lower() in ("1", "true", "yes")
    app.run(host="127.0.0.1", port=port, debug=debug, threaded=True)
