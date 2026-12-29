from flask import Blueprint, render_template

ingest_bp = Blueprint("ingest", __name__, url_prefix="/ingest")

SOURCES = [
    {"key": "pos", "title": "Point of sale (pos)",
     "help": "Fields: id, mobile, email, name, store, postcode, email_verified. "
             "The sample has one record with an invalid mobile number on purpose, and a "
             "Priya Menon record that pairs with the ecom sample for the review queue."},
    {"key": "ecom", "title": "E-commerce (ecom)",
     "help": "Fields: account_id, phone, email, name, postcode, email_verified. "
             "One sample record shares a verified email with a pos record, so the two merge. "
             "The other has the same name and address as a pos record, so the pair goes to the review queue."},
    {"key": "loyalty", "title": "Loyalty (loyalty)",
     "help": "Fields: member_id, mobile, postcode. "
             "The sample shares a mobile number with a pos record, so the two merge."},
]


@ingest_bp.get("")
def page():
    return render_template("ingest/index.html", sources=SOURCES)