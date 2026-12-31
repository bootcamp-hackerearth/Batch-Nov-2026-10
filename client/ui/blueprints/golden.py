from flask import Blueprint, render_template

golden_bp = Blueprint("golden", __name__, url_prefix="/golden")


@golden_bp.get("")
def page():
    return render_template("golden/index.html")