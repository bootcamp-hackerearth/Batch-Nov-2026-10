from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from flask_migrate import Migrate

db = SQLAlchemy()         # talks to the database
cors = CORS()             # decides which websites may call the API from a browser
migrate = Migrate()       # tracks table