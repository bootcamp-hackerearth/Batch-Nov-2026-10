from api import create_app
from api.clock import now_ist
from api.services.refresh_service import refresh_due

app = create_app()

with app.app_context():
    results = refresh_due(now_ist())

print(f"Segments refreshed: {len(results)}")
for item in results:
    print(f"  {item['segment_id']}: {item['member_count']} members")