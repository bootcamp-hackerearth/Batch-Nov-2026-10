from flask import Blueprint

api_bp = Blueprint("api", __name__)

from app.api import ingest
from app.api import review_queue
from app.api import customer
from app.api import segments