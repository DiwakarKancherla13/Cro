from flask import Flask, request, jsonify
from flask_cors import CORS
import requests

app = Flask(__name__)
CORS(app, origins=["http://localhost:5173"])  # allow React frontend

RASA_URL = "http://localhost:5005/webhooks/rest/webhook"  # Rasa server

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    message = data.get("message", "")

    try:
        # Send message to Rasa
        response = requests.post(RASA_URL, json={"sender": "user", "message": message})
        rasa_replies = response.json()

        # ✅ Ensure response is always a list
        if isinstance(rasa_replies, dict):
            rasa_replies = [rasa_replies]
        elif not isinstance(rasa_replies, list):
            rasa_replies = []

    except Exception as e:
        print("Error contacting Rasa:", e)
        rasa_replies = [{"text": "⚠️ Sorry, something went wrong. Please try again later."}]

    return jsonify(rasa_replies)


if __name__ == "__main__":
    app.run(debug=True, port=8000)
