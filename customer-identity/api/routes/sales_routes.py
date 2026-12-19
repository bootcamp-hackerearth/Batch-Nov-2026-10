from flask import Blueprint, jsonify, request

from api.clock import now_ist
from api.routes.ingest_routes import parse_ndjson
from api.services.sales_service import save_sales_batch

sales_bp = Blueprint("sales", __name__, url_prefix="/api/v1")


@sales_bp.post("/sales")
def post_sales():
    rows, bad_lines = parse_ndjson(request.get_data(as_text=True))
    result = save_sales_batch(rows, now_ist())
    result["rejected"] += len(bad_lines)
    result["reasons"] = bad_lines + result["reasons"]
    return jsonify(result), 200