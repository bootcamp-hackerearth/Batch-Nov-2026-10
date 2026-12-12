from api import create_app
from api.extensions import db

app = create_app()

if input("This deletes ALL tables and data. Type YES to continue: ") == "YES":
    with app.app_context():
        db.drop_all()
    print("All tables dropped. Now run: python create_tables.py")
else:
    print("Cancelled.")