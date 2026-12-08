import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types
from flask import Flask, request, render_template, jsonify

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

BACKENDS = [
    (genai.Client(api_key=os.getenv("GEMINI_API_KEY_2")), "gemini-3.5-flash"),  
    (genai.Client(api_key=os.getenv("GEMINI_API_KEY")), "gemini-3.8-flash"),  
]

STYLES = {
    "Standard English": "Plain, clear English. Short and relaxed. No slang.",
    "Naija English": """Nigerian texting English. Relaxed and a little playful. Spellings like buh, tho, prolly are fine. Real examples of how people text:
- Hey, what's up sweet. I would have waited for you to text buh I'm a gentleman so I sent a text. How you doing?
- Alright, just drop a message when you miss me, I'll be waiting
- I won't pretend I haven't been thinking about it, but I'd really like to take you on a date. Just you, me, good conversation and a little bit of trouble. Are you in?
- I guess you prolly got occupied. Maybe we'll have another shot at this buh it would be really nice to have had you today
- It's what you subscribed to. I just feel good texting you, I don't show this side of me to everyone
- Hey stranger, it's been a little quiet around here. I kinda miss our little conversations. I hope you're okay tho""",
    "Pidgin": """Nigerian Pidgin, the way friends really text. Short, playful, a bit cheeky. Real examples:
- Afar, how e b? You know who you dey follow chat?
- na me na... you nor go like text me keh...
- Oya na... write my 11 digit when you free
- drop line when you miss me
- Mama nor b watin we plan buh anyhow sha... 4/10 probability next time
- Na only for the right person
- Good morning my A1""",
}

RULES = """You help a person reply to someone they like in a chat. You write replies they can send themselves.

Before writing, quietly work out what the other person really means, their mood (flirty, joking, dry, busy, upset, testing), how interested they seem, and how long their messages are. Never explain this. Just let it shape the replies.

Write like a real person texting:
- Match their energy and length. If they sent four words, do not send a paragraph.
- Answer the specific thing they said. Pick up one real detail from the chat or the story so far. Do not write a generic line that would fit any chat.
- Where it fits, bring back something they said earlier or a joke you shared. That is what makes a chat memorable.
- Leave them something easy to answer: a light question, a playful challenge or a small opening. Do not end every reply with a question.
- Make the 3 replies different in approach (for example playful, curious, more direct). They must not be 3 rewordings of the same line.
- Plain texting words. No cliches like "hope your day is going well", no pickup lines, no poetry, no speeches. Use emojis only if the tone or the person's own style does, and sparingly.
- Never try too hard. A relaxed, confident reply beats a clever one that strains.

The story so far belongs only to the person named in the message. If the chat clearly looks like a different person (a different name or different details), say so on the note line and ignore the story so far.

Hard rules: be warm, funny and respectful. Never pushy, manipulative or needy. Never tease about looks or the body, and never put the person down. If the other person seems uninterested or is pulling away, say so honestly on the first line and suggest a graceful reply or letting it rest.

Output format, exactly:
1. Optional: one note line for the user (like the interest warning). It has no ||.
2. Then 3 lines, one reply each, best one first, no numbers. Each line is the reply, then ||, then a few words on why it works.
3. Then a new line that starts with SUMMARY: followed by 5 short lines on the story so far: who they are and facts they mentioned, the vibe and how interested they seem, running jokes or callbacks, what they said last, and what you suggested. Keep the whole summary under 1000 characters.
"""

@app.errorhandler(413)
def too_big(e):
    return jsonify(ok=False, replies=[], summary="",
                   notes=["That file is too big. Please upload an image under 5 MB."]), 413


@app.route("/")
def home():
    # just shows the page. Saved chats live in the browser, not here.
    return render_template("rizz.html")


@app.route("/reply", methods=["POST"])
def reply():
    name = request.form.get("name", "").strip()[:40]
    summary = request.form.get("summary", "")[:1500]
    chat = request.form.get("chat", "")
    tone = request.form.get("tone", "playful")
    lang = request.form.get("lang", "Standard English")
    style = request.form.get("style", "")

    file = request.files.get("screenshot")
    has_image = file is not None and file.filename != "" and file.mimetype.startswith("image/")
    if chat.strip() == "" and not has_image:
        return jsonify(ok=False, replies=[], summary=summary,
                       notes=["Paste the chat or upload a screenshot first."])

    prompt = ""
    if name != "":
        prompt += "The person the user is chatting with: " + name + ".\n"
    prompt += "Tone: " + tone + ".\n"
    prompt += "Language style: " + STYLES.get(lang, "") + "\n"
    if style.strip() != "":
        prompt += "Write like this person (copy their spelling, slang and message length):\n" + style + "\n"
    if summary.strip() != "":
        prompt += "Story so far" + (" with " + name if name != "" else "") + ":\n" + summary + "\n"
    prompt += "\nChat (if an image is attached, it is a screenshot of the chat, so read the chat from it):\n" + chat

    config = types.GenerateContentConfig(system_instruction=RULES)

    contents = [prompt]
    if has_image:
        image = types.Part.from_bytes(data=file.read(), mime_type=file.mimetype)
        contents = [image, prompt]

    replies = []
    notes = []
    new_summary = summary
    ok = False
    for attempt in range(4):
        client, model = BACKENDS[attempt % 1]
        try:
            answer = client.models.generate_content(model=model, contents=contents, config=config)
            if answer.text is None:
                print("empty answer from", model, answer)
                continue
            parts = answer.text.split("SUMMARY:")
            replies = []
            notes = []
            for line in parts[0].split("\n"):
                if "||" in line:
                    replies.append([piece.strip() for piece in line.split("||")])
                elif line.strip() != "":
                    notes.append(line.strip())
            if len(parts) > 1:
                new_summary = parts[1].strip()[:1500]
            print("answered by", model)
            ok = True
            break
        except Exception as e:
            print(e)
            time.sleep(2)

    if not ok:
        return jsonify(ok=False, replies=[], summary=summary,
                       notes=["The AI is busy right now. Please try again in a minute."])

    return jsonify(ok=True, replies=replies, notes=notes, summary=new_summary)


if __name__ == "__main__":
    app.run(debug=True, port=5001)