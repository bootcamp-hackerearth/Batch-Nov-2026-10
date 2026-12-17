# notes: create the tools here; the app attaches them later (avoids circular imports)
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS

db = SQLAlchemy()
cors = CORS()