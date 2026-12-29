from flask import Blueprint, render_template

review_bp = Blueprint("review", __name__, url_prefix="/review-queue")


@review_bp.get("")
def page():
    return render_template("review_queue/index.html")