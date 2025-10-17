# wsgi.py
from main import app as telegram_app  # Import the Telegram app from main.py
from flask import Flask
import os
from threading import Thread

app = Flask(__name__)  # WSGI application instance, named 'app' for gunicorn

@app.route('/')
def home():
    return "StudyBot AI is running! 🚀"

def run_telegram():
    telegram_app.run_polling()

if __name__ == "__main__":
    Thread(target=run_telegram).start()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))