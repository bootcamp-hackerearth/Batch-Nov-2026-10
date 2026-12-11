from sqlalchemy import inspect

from api import create_app
from api.extensions import db

app = create_app()

with app.app_context():
    db.create_all()
    print("Tables in the database:", inspect(db.engine).get_table_names())