from flask import Flask, request, render_template_string, session, redirect, url_for
import sqlite3
import datetime
import re
import nltk
from nltk.stem import WordNetLemmatizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Download required NLTK data automatically on first run
nltk.download("punkt", quiet=True)
nltk.download("punkt_tab", quiet=True)
nltk.download("wordnet", quiet=True)

app = Flask(__name__)
app.secret_key = "customer_support_chatbot_secret_key"
DB_NAME = "support_chatbot.db"

lemmatizer = WordNetLemmatizer()

# Customer Support & FAQ Knowledge Base
INTENTS = {
    "greeting": {
        "patterns": [
            "hello", "hi", "hey", "good morning", "good evening", "is anyone there"
        ],
        "response": "Hello! Welcome to Customer Support. How can I help you today? You can ask about orders, refunds, shipping, payments, or account issues."
    },
    "order_status": {
        "patterns": [
            "where is my order", "track my order", "order status", "check my delivery",
            "when will my package arrive", "track package"
        ],
        "response": "I can help you track your order! Please enter your 5-digit Order ID (for example: 12345).",
        "set_context": "awaiting_order_id"
    },
    "refund_policy": {
        "patterns": [
            "how do I get a refund", "return policy", "can I return my item",
            "refund status", "money back", "exchange product"
        ],
        "response": "We offer a 30-day hassle-free return and refund policy. Refunds are processed within 5–7 business days after we receive the returned item."
    },
    "shipping_info": {
        "patterns": [
            "shipping time", "how long does delivery take", "shipping charges",
            "free delivery", "international shipping", "express shipping"
        ],
        "response": "Standard shipping takes 3–5 business days (free on orders over $50). Express shipping takes 1–2 business days."
    },
    "payment_methods": {
        "patterns": [
            "payment options", "how can I pay", "do you accept credit cards",
            "upi payment", "cash on delivery", "payment failed"
        ],
        "response": "We accept Credit/Debit Cards, UPI, Net Banking, PayPal, and Cash on Delivery (COD)."
    },
    "password_reset": {
        "patterns": [
            "forgot password", "reset my password", "can't login",
            "account locked", "change password"
        ],
        "response": "To reset your password, click 'Forgot Password' on the login page and follow the verification link sent to your registered email."
    },
    "business_hours": {
        "patterns": [
            "what are your working hours", "when are you open", "support hours",
            "customer care timing", "are you open on weekends"
        ],
        "response": "Our support team is available Monday to Saturday, 9:00 AM – 7:00 PM IST. This AI chatbot is available 24/7!"
    },
    "human_agent": {
        "patterns": [
            "talk to a human", "connect to agent", "customer care number",
            "contact support", "email support"
        ],
        "response": "You can reach a human agent at support@example.com or call +91-1800-123-4567 during business hours."
    },
    "goodbye": {
        "patterns": [
            "bye", "goodbye", "thanks", "thank you", "see you later", "exit"
        ],
        "response": "Thank you for contacting support! Have a great day."
    }
}


# --- NLP Preprocessing (NLTK) ---
def preprocess_text(text):
    tokens = nltk.word_tokenize(text.lower())
    lemmatized = [lemmatizer.lemmatize(word) for word in tokens if word.isalnum()]
    return " ".join(lemmatized)


# Prepare training corpus for TF-IDF
corpus_sentences = []
corpus_intents = []

for intent_name, data in INTENTS.items():
    for pattern in data["patterns"]:
        corpus_sentences.append(preprocess_text(pattern))
        corpus_intents.append(intent_name)

vectorizer = TfidfVectorizer()
X_train = vectorizer.fit_transform(corpus_sentences)


# --- Database Setup (SQLite) ---
def create_database():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS interaction_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            user_message TEXT,
            bot_reply TEXT,
            detected_intent TEXT,
            confidence REAL
        )
    """)
    conn.commit()
    conn.close()


def save_interaction(user_msg, bot_reply, intent, confidence):
    conn = sqlite3.connect(DB_NAME)
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """
        INSERT INTO interaction_logs (timestamp, user_message, bot_reply, detected_intent, confidence)
        VALUES (?, ?, ?, ?, ?)
        """,
        (timestamp, user_msg, bot_reply, intent, round(confidence, 2))
    )
    conn.commit()
    conn.close()


def get_all_logs():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.execute(
        "SELECT id, timestamp, user_message, bot_reply, detected_intent, confidence FROM interaction_logs ORDER BY id DESC"
    )
    logs = cursor.fetchall()
    conn.close()
    return logs


# --- NLP & Contextual Response Engine ---
def get_chatbot_response(user_message):
    # 1. Check active conversation context
    if session.get("context") == "awaiting_order_id":
        match = re.search(r"\b\d{5}\b", user_message)
        if match:
            order_id = match.group()
            session.pop("context", None)
            return f"Order #{order_id} is currently Out for Delivery and should arrive by 6:00 PM today.", "order_lookup", 1.0
        else:
            session.pop("context", None)

    # 2. NLP Matching using NLTK + TF-IDF Cosine Similarity
    processed_input = preprocess_text(user_message)
    if not processed_input:
        return "Could you please type a valid question?", "fallback", 0.0

    user_vector = vectorizer.transform([processed_input])
    similarities = cosine_similarity(user_vector, X_train)[0]
    best_idx = similarities.argmax()
    best_score = float(similarities[best_idx])

    if best_score >= 0.30:
        matched_intent = corpus_intents[best_idx]
        intent_data = INTENTS[matched_intent]
        if "set_context" in intent_data:
            session["context"] = intent_data["set_context"]
        return intent_data["response"], matched_intent, best_score

    return (
        "I'm not sure I understood that. You can ask me about order tracking, refunds, shipping, payments, or password resets.",
        "fallback",
        best_score
    )


# --- HTML Templates ---
CHAT_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>AI-Powered Customer Support Chatbot</title>
    <style>
        body { font-family: 'Segoe UI', Tahoma, sans-serif; background: #f0f2f5; margin: 0; padding: 20px; display: flex; justify-content: center; }
        .chat-container { width: 100%; max-width: 600px; background: #fff; border-radius: 12px; box-shadow: 0 4px 15px rgba(0,0,0,0.1); overflow: hidden; display: flex; flex-direction: column; height: 85vh; }
        .header { background: #2563eb; color: #fff; padding: 16px 20px; display: flex; justify-content: space-between; align-items: center; }
        .header h2 { margin: 0; font-size: 18px; }
        .header a { color: #dbeafe; text-decoration: none; font-size: 13px; margin-left: 12px; }
        .header a:hover { text-decoration: underline; }
        .chat-box { flex: 1; padding: 20px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px; }
        .msg { max-width: 78%; padding: 10px 14px; border-radius: 12px; font-size: 14px; line-height: 1.4; }
        .user { align-self: flex-end; background: #2563eb; color: #fff; border-bottom-right-radius: 2px; }
        .bot { align-self: flex-start; background: #e5e7eb; color: #111827; border-bottom-left-radius: 2px; }
        .meta { font-size: 11px; color: #6b7280; margin-top: 4px; }
        form { display: flex; padding: 14px; border-top: 1px solid #e5e7eb; background: #f9fafb; }
        input[type="text"] { flex: 1; padding: 10px 14px; border: 1px solid #d1d5db; border-radius: 8px; outline: none; font-size: 14px; }
        button { margin-left: 10px; padding: 10px 18px; background: #2563eb; color: #fff; border: none; border-radius: 8px; cursor: pointer; font-weight: 600; }
        button:hover { background: #1d4ed8; }
    </style>
</head>
<body>
    <div class="chat-container">
        <div class="header">
            <h2>AI Customer Support Chatbot</h2>
            <div>
                <a href="/logs" target="_blank">View Logs</a>
                <a href="/clear">Clear Chat</a>
            </div>
        </div>
        <div class="chat-box" id="chat-box">
            <div class="msg bot">Hi! I'm your AI Support Assistant. Ask me about order tracking, refunds, shipping, payments, or account help.</div>
            {% for item in history %}
                <div class="msg user">{{ item.user }}</div>
                <div class="msg bot">
                    {{ item.bot }}
                    <div class="meta">Intent: {{ item.intent }} | Confidence: {{ item.confidence }}</div>
                </div>
            {% endfor %}
        </div>
        <form method="POST">
            <input type="text" name="message" placeholder="Type your question here..." autocomplete="off" required autofocus>
            <button type="submit">Send</button>
        </form>
    </div>
    <script>
        const box = document.getElementById("chat-box");
        box.scrollTop = box.scrollHeight;
    </script>
</body>
</html>
"""

LOGS_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Chatbot Interaction Logs</title>
    <style>
        body { font-family: 'Segoe UI', Tahoma, sans-serif; background: #f9fafb; padding: 30px; }
        h2 { color: #111827; }
        a { color: #2563eb; text-decoration: none; font-size: 14px; }
        table { width: 100%; border-collapse: collapse; margin-top: 20px; background: #fff; box-shadow: 0 2px 8px rgba(0,0,0,0.05); }
        th, td { padding: 12px; border: 1px solid #e5e7eb; text-align: left; font-size: 14px; }
        th { background: #2563eb; color: #fff; }
        tr:nth-child(even) { background: #f3f4f6; }
    </style>
</head>
<body>
    <h2>SQLite User Interaction Logs</h2>
    <a href="/">&larr; Back to Chatbot</a>
    <table>
        <tr>
            <th>ID</th>
            <th>Timestamp</th>
            <th>User Message</th>
            <th>Bot Reply</th>
            <th>Detected Intent</th>
            <th>Confidence</th>
        </tr>
        {% for row in logs %}
        <tr>
            <td>{{ row[0] }}</td>
            <td>{{ row[1] }}</td>
            <td>{{ row[2] }}</td>
            <td>{{ row[3] }}</td>
            <td>{{ row[4] }}</td>
            <td>{{ row[5] }}</td>
        </tr>
        {% endfor %}
    </table>
</body>
</html>
"""


@app.route("/", methods=["GET", "POST"])
def home():
    if "history" not in session:
        session["history"] = []

    if request.method == "POST":
        user_msg = request.form.get("message", "").strip()
        if user_msg:
            bot_reply, intent, confidence = get_chatbot_response(user_msg)
            save_interaction(user_msg, bot_reply, intent, confidence)

            history = session["history"]
            history.append({
                "user": user_msg,
                "bot": bot_reply,
                "intent": intent,
                "confidence": round(confidence, 2)
            })
            session["history"] = history
            session.modified = True

    return render_template_string(CHAT_HTML, history=session.get("history", []))


@app.route("/logs")
def view_logs():
    logs = get_all_logs()
    return render_template_string(LOGS_HTML, logs=logs)


@app.route("/clear")
def clear_chat():
    session.pop("history", None)
    session.pop("context", None)
    return redirect(url_for("home"))


if __name__ == "__main__":
    create_database()
    app.run(debug=True, use_reloader=False)
