import os

from dotenv import load_dotenv

load_dotenv()  # reads client/.env

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:5000").rstrip("/")
SECRET_KEY = os.getenv("SECRET_KEY")