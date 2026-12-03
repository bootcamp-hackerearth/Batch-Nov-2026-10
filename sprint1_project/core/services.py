"""Wires the business objects together around one Database (simple dependency container)."""
from core.consent import ConsentManager
from core.ingest import Ingestor
from core.merge import IdentityResolver
from core.segments import AudienceExporter, SegmentService
from core.storage import Database


class Services:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.ingestor = Ingestor(db)
        self.resolver = IdentityResolver(db)
        self.consent = ConsentManager(db)
        self.segments = SegmentService(db, self.consent)
        self.exporter = AudienceExporter(self.consent, self.segments)
