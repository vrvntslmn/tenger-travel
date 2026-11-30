# =====================================================
# Тэнгэр Трайвэл: энгийн вэб сервер (Python)
# Ажиллуулах: терминалд  python3 server.py  гэж бичнэ.
# Нэмэлт сан суулгах шаардлагагүй.
# =====================================================

import html
import json
import os
import time
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import admin
import ai_assistant
from config import BASE_DIR, CHIMEGE_TOKEN, OPENAI_API_KEY as OPENAI_KEY, open_https, supabase  # 1. .env-ээс тохиргоо уншина

PUBLIC_DIR = BASE_DIR / "public"
# Өөрийн компьютер дээр: http://localhost:3000
# Интернетийн сервер дээр: платформ PORT-ыг өөрөө өгнө, тэгээд гаднаас хандах боломжтой болгоно
PORT = int(os.environ.get("PORT", 3000))
# Сервер дээр гаднаас хандах ёстой тул "" (бүх сүлжээ), өөрийн компьютер дээр зөвхөн localhost
HOST = "" if "PORT" in os.environ else "127.0.0.1"


# 2. Supabase-ээс аяллын жагсаалт авах (түлхүүр зөвхөн сервер дээр үлдэнэ)
def get_trips():
    return supabase("GET", "trips?select=id,name,days,price,description&order=id")


# 3. Нэг аяллыг карт болгох
def trip_card(trip):
    price = f"{int(float(trip['price'])):,}".replace(",", " ")
    return f"""
          <article class="card trip-card">
            <div class="band"></div>
            <div class="body">
              <span class="pill">{int(trip['days'])} хоног</span>
              <h3>{html.escape(trip['name'])}</h3>
              <p class="desc">{html.escape(trip.get('description') or '')}</p>
              <div class="foot">
                <div class="price"><small>Үнэ</small><strong>{price}₮</strong></div>
                <a class="btn btn-primary" href="#contact">Захиалах</a>
              </div>
            </div>
          </article>"""


def render_home():
    try:
        trips = get_trips()
        cards = "".join(trip_card(t) for t in trips) or \
            '<p class="status">Одоогоор аялал бүртгэгдээгүй байна.</p>'
    except Exception as error:
        print("Supabase алдаа:", error)
        cards = '<p class="status">Аяллын мэдээллийг ачаалж чадсангүй. Түр хүлээгээд дахин оролдоно уу.</p>'
    page = (PUBLIC_DIR / "index.html").read_text(encoding="utf-8")
    return page.replace("{{TRIPS}}", cards)


# 4. «AI туслах» чатын хуудас (баруун доод буланд цонх дотор харагдана)
WELCOME = "Сайн байна уу! Би Тэнгэр Трайвэлийн AI туслах. Аяллын үнэ, хугацаа, хөтөлбөрийн талаар асуугаарай."
MAX_HISTORY_KEEP = 20  # Чатад хадгалах мессежийн дээд тоо


def render_message(msg):
    css = "msg-user" if msg["role"] == "user" else "msg-bot"
    sources = ""
    if msg.get("sources"):
        pills = "".join(f'<span class="pill">{html.escape(s)}</span>' for s in msg["sources"])
        sources = f'<div class="sources">Эх сурвалж: {pills}</div>'
    return f'<div class="msg {css}"><p>{html.escape(msg["text"])}</p>{sources}</div>'


def render_chat(history):
    messages = [{"role": "assistant", "text": WELCOME}] + history
    # Шинэ мессеж доор харагдахын тулд урвуу дарааллаар зурна (CSS: column-reverse)
    items = "".join(render_message(m) for m in reversed(messages))
    history_json = html.escape(json.dumps(history, ensure_ascii=False))
    return f"""<!doctype html>
<html lang="mn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="/styles/brand.css">
<link rel="stylesheet" href="/styles/chat.css">
<script src="/scripts/chat.js" defer></script>
</head><body class="chat-page">
  <div class="messages">{items}</div>
  <form method="post" action="/chat" class="chat-form">
    <input type="hidden" name="history" value="{history_json}">
    <input id="chat-question" type="text" name="question" maxlength="{ai_assistant.MAX_QUESTION}" required
           placeholder="Асуултаа бичнэ үү…" autocomplete="off" aria-label="Асуулт" autofocus>
    <button class="voice-button" type="button" aria-label="Яриа бичих" title="Яриа бичих">🎙</button>
    <button class="btn btn-primary" type="submit">Илгээх</button>
  </form>
  <p class="voice-status" role="status" aria-live="polite"></p>
</body></html>"""


def read_history(raw):
    """Хуудаснаас ирсэн чатын түүхийг шалгаж уншина."""
    try:
        items = json.loads(raw or "[]")
        clean = [
            {"role": m["role"], "text": str(m["text"])[:2000],
             "sources": [str(s) for s in m.get("sources", [])][:5]}
            for m in items if m.get("role") in ("user", "assistant")
        ]
        return clean[-MAX_HISTORY_KEEP:]
    except (ValueError, TypeError, KeyError, AttributeError):
        return []


def content_length(handler, limit):
    """Хүсэлтийн хэмжээг аюулгүйгээр уншина (буруу утга ирвэл 0)."""
    try:
        return max(0, min(int(handler.headers.get("Content-Length") or 0), limit))
    except ValueError:
        return 0


# Гадны API-ийн зардлыг хамгаалах: нэг хүн 10 минутад 20-оос олон хүсэлт явуулахгүй
CHAT_LIMIT, CHAT_WINDOW = 20, 10 * 60
CHAT_LOG = {}  # ip -> асуусан цагуудын жагсаалт
MAX_AUDIO_BYTES = 3 * 1024 * 1024
MIN_WAV_BYTES = 50_000


def too_many_questions(ip):
    now = time.time()
    recent = [t for t in CHAT_LOG.get(ip, []) if now - t < CHAT_WINDOW]
    if len(recent) >= CHAT_LIMIT:
        CHAT_LOG[ip] = recent
        return True
    CHAT_LOG[ip] = recent + [now]
    return False


def answer_question(question, history):
    try:
        trips = get_trips()
        text, sources = ai_assistant.ask(question, history, trips, OPENAI_KEY)
    except Exception as error:
        print("AI туслахын алдаа:", error)
        text, sources = "Уучлаарай, түр алдаа гарлаа. Хэсэг хугацааны дараа дахин оролдоно уу.", []
    return {"role": "assistant", "text": text, "sources": sources}


def transcribe_audio(audio):
    """Chimege-ийн яриа таних үйлчилгээнд WAV аудио илгээнэ."""
    if not CHIMEGE_TOKEN:
        raise RuntimeError("CHIMEGE_TOKEN тохируулаагүй байна.")
    request = urllib.request.Request(
        "https://api.chimege.com/v1.2/transcribe",
        data=audio,
        headers={
            "Content-Type": "application/octet-stream",
            "token": CHIMEGE_TOKEN,
            "punctuate": "true",
        },
        method="POST",
    )
    with open_https(request, timeout=30) as response:
        return response.read().decode("utf-8").strip()


# 5. Хүсэлт хүлээн авч хариулах.
# Зөвхөн public хавтасны файлуудыг үзүүлнэ (.env хэзээ ч гарахгүй).
class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PUBLIC_DIR), **kwargs)

    def send_html(self, text):
        body = text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def list_directory(self, path):
        # Хавтасны доторх файлын жагсаалтыг гаднаас харуулахгүй
        self.send_error(404)
        return None

    @staticmethod
    def is_admin(path):
        return path == "/admin" or path.startswith("/admin/")

    def do_GET(self):
        path = self.path.split("?")[0]
        if self.is_admin(path):
            admin.handle(self, "GET")
        elif path in ("/", "/index.html"):
            self.send_html(render_home())
        elif path == "/chat":
            self.send_html(render_chat([]))
        else:
            super().do_GET()

    def do_POST(self):
        if self.is_admin(self.path.split("?")[0]):
            admin.handle(self, "POST")
            return
        if self.path.split("?")[0] == "/transcribe":
            self.handle_transcription()
            return
        if self.path.split("?")[0] != "/chat":
            self.send_error(404)
            return
        form = parse_qs(self.rfile.read(content_length(self, 100_000)).decode("utf-8", "replace"))
        history = read_history(form.get("history", [""])[0])
        question = form.get("question", [""])[0].strip()[:ai_assistant.MAX_QUESTION]
        if question and too_many_questions(self.client_address[0]):
            history.append({"role": "user", "text": question, "sources": []})
            history.append({"role": "assistant", "sources": [],
                            "text": "Та богино хугацаанд олон асуулт илгээлээ. Хэдэн минутын дараа дахин асуугаарай."})
        elif question:
            history.append({"role": "user", "text": question, "sources": []})
            history.append(answer_question(question, history[:-1]))
        self.send_html(render_chat(history[-MAX_HISTORY_KEEP:]))

    def handle_transcription(self):
        if not CHIMEGE_TOKEN:
            return self.send_json({"error": "Яриа таних үйлчилгээ тохируулаагүй байна."}, 503)
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return self.send_json({"error": "Аудио хүсэлтийн хэмжээ буруу байна."}, 400)
        if length > MAX_AUDIO_BYTES:
            return self.send_json({"error": "Бичлэг 3 МБ-аас бага байх ёстой."}, 413)
        if length < MIN_WAV_BYTES:
            return self.send_json({"error": "Бичлэг хэт богино байна. Жаахан удаан яриад дахин оролдоно уу."}, 400)
        if self.headers.get_content_type() != "application/octet-stream":
            return self.send_json({"error": "WAV аудио хүлээн авна."}, 415)
        audio = self.rfile.read(length)
        if len(audio) != length:
            return self.send_json({"error": "Аудио бүрэн ирсэнгүй. Дахин бичнэ үү."}, 400)
        if too_many_questions(self.client_address[0]):
            return self.send_json({"error": "Та богино хугацаанд олон бичлэг илгээлээ. Хэдэн минутын дараа дахин оролдоно уу."}, 429)
        try:
            text = transcribe_audio(audio)
        except urllib.error.HTTPError as error:
            print(f"Chimege API алдаа: HTTP {error.code}")
            return self.send_json({"error": "Яриаг текст болгож чадсангүй. Түр хүлээгээд дахин оролдоно уу."}, 502)
        except (urllib.error.URLError, TimeoutError, RuntimeError) as error:
            print("Chimege холболтын алдаа:", error)
            return self.send_json({"error": "Яриаг текст болгож чадсангүй. Холболтоо шалгаад дахин оролдоно уу."}, 502)
        if not text:
            return self.send_json({"error": "Ярианаас текст таньсангүй. Дахин тод хэлж оролдоно уу."}, 422)
        self.send_json({"text": text})


if __name__ == "__main__":
    print(f"Сайт ажиллаж байна: http://localhost:{PORT}  (зогсоох: Ctrl+C)")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
