from flask import Blueprint, render_template

segments_bp = Blueprint("segments", __name__, url_prefix="/segments")


@segments_bp.get("")
def page():
    return render_template("segments/index.html")