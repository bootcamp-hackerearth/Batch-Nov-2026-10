from flask import Blueprint, render_template

ingest_bp = Blueprint("ingest", __name__, url_prefix="/ingest")

SOURCES = [
    {"key": "pos", "title": "Point of sale (pos)",
     "help": "Fields: id, mobile, email, name, store, postcode, email_verified. "
             "The sample includes one record with an invalid mobile number on purpose."},
    {"key": "ecom", "title": "E-commerce (ecom)",
     "help": "Fields: account_id, phone, email, name, postcode, email_verified. "
             "The sample shares a verified email with a pos record, so the two merge."},
    {"key": "loyalty", "title": "Loyalty (loyalty)",
     "help": "Fields: member_id, mobile, postcode. "
             "The sample shares a mobile number with a pos record, so the two merge."},
]


@ingest_bp.get("")
def page():
    return render_template("ingest/index.html", sources=SOURCES)