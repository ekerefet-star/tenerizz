
from flask import Flask, request, render_template
from google import genai
import os

app = Flask(__name__)

# Get your Gemini API key from environment variables
client = genai.Client(
    api_key=os.environ.get("GEMINI_API_KEY")
)


@app.route("/", methods=["GET", "POST"])
def home():
    replies = []

    if request.method == "POST":
        message = request.form.get("message", "").strip()

        if message:
            answer = client.models.generate_content(
                model="gemini-3.5-flash",
                contents=(
                    "Write 3 short replies a Nigerian seller could send "
                    "to this customer message. Give only the 3 replies, "
                    "one per line, no numbers.\n\n" + message
                ),
            )

            replies = answer.text.split("\n") if answer.text else []

    return render_template("rizz.html", replies=replies)
