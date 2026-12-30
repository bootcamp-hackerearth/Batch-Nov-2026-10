import os
from flask import Flask, render_template

app = Flask(__name__)
API_BASE = os.getenv("API_BASE", "http://127.0.0.1:5000/api/v1")


@app.get("/")
def home():
    return render_template("home.html", active="home", api_base=API_BASE)


@app.get("/ingest")
def ingest():
    return render_template("ingest.html", active="ingest", api_base=API_BASE)


@app.get("/review-queue")
def review_queue():
    return render_template("review_queue.html", active="review_queue", api_base=API_BASE)


@app.get("/golden-profiles")
def golden_profiles():
    return render_template("golden_profiles.html", active="golden_profiles", api_base=API_BASE)


@app.get("/segments")
def segments():
    return render_template("segments.html", active="segments", api_base=API_BASE)


@app.get("/dashboard")
def dashboard():
    return render_template("dashboard.html", active="dashboard", api_base=API_BASE)


if __name__ == "__main__":
    app.run(port=5001, debug=True)