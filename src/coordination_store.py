"""Additive SQLite tables for incidents, channels, evidence, reviews and scan deltas."""
import json
from .coordination import digest, utcnow


class CoordinationStore:
    def __init__(self,connection):
        self.db=connection
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS coordination_incidents (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, scope TEXT NOT NULL, details TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS communication_channels (
            domain TEXT PRIMARY KEY, first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,
            decision TEXT NOT NULL DEFAULT 'pending', routine_collection INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS coordination_evidence (
            id TEXT PRIMARY KEY, incident_id TEXT, channel TEXT, source_url TEXT NOT NULL,
            event_at TEXT, available_at TEXT, observed_at TEXT NOT NULL, scope TEXT NOT NULL,
            payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS coordination_indicators (
            evidence_id TEXT NOT NULL, name TEXT NOT NULL, basis TEXT NOT NULL,
            PRIMARY KEY(evidence_id,name));
        CREATE TABLE IF NOT EXISTS coordination_timeline (
            incident_id TEXT NOT NULL, event_at TEXT NOT NULL, evidence_id TEXT NOT NULL,
            PRIMARY KEY(incident_id,event_at,evidence_id));
        CREATE TABLE IF NOT EXISTS coordination_reviews (
            id INTEGER PRIMARY KEY, channel TEXT NOT NULL, reviewer TEXT NOT NULL,
            decision TEXT NOT NULL, rationale TEXT NOT NULL, reviewed_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS coordination_scans (
            id INTEGER PRIMARY KEY, scanned_at TEXT NOT NULL, scope TEXT NOT NULL,
            counts TEXT NOT NULL, errors TEXT NOT NULL, assessments TEXT NOT NULL, changes TEXT NOT NULL);
        ''')

    def incident(self,identifier,title,scope,details):
        with self.db:
            self.db.execute('INSERT INTO coordination_incidents VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET details=excluded.details',
                            (identifier,title,scope,json.dumps(details)))

    def record(self,evidence,flags):
        with self.db:
            existing=self.db.execute('SELECT 1 FROM coordination_evidence WHERE id=?',(evidence['id'],)).fetchone()
            self.db.execute('INSERT OR IGNORE INTO coordination_evidence VALUES (?,?,?,?,?,?,?,?,?)',
                (evidence['id'],evidence.get('incident_id'),evidence.get('channel'),evidence['source_url'],evidence.get('event_at'),
                 evidence.get('available_at'),evidence['observed_at'],evidence['scope'],json.dumps(evidence)))
            for flag,basis in flags.items():
                self.db.execute('INSERT OR IGNORE INTO coordination_indicators VALUES (?,?,?)',(evidence['id'],flag,json.dumps(basis)))
            if evidence.get('incident_id') and evidence.get('event_at'):
                self.db.execute('INSERT OR IGNORE INTO coordination_timeline VALUES (?,?,?)',
                                (evidence['incident_id'],evidence['event_at'],evidence['id']))
            return existing is None

    def channel(self,domain,now):
        with self.db:
            new=self.db.execute('SELECT 1 FROM communication_channels WHERE domain=?',(domain,)).fetchone() is None
            self.db.execute('INSERT INTO communication_channels(domain,first_seen,last_seen) VALUES (?,?,?) ON CONFLICT(domain) DO UPDATE SET last_seen=excluded.last_seen',
                            (domain,now,now))
        return new

    def decide(self,domain,reviewer,decision,rationale):
        if decision not in ('pending','approved','rejected') or not reviewer.strip() or not rationale.strip():
            raise ValueError('Decision needs reviewer, rationale, and pending/approved/rejected')
        if not self.db.execute('SELECT 1 FROM communication_channels WHERE domain=?',(domain,)).fetchone():
            raise ValueError('Unknown candidate')
        with self.db:
            self.db.execute('UPDATE communication_channels SET decision=? WHERE domain=?',(decision,domain))
            self.db.execute('INSERT INTO coordination_reviews(channel,reviewer,decision,rationale,reviewed_at) VALUES (?,?,?,?,?)',
                            (domain,reviewer,decision,rationale,utcnow()))
        # Approval is recorded, never enables collection without a separate access policy.

    def scan(self,scope,counts,errors,assessments):
        row=self.db.execute('SELECT assessments FROM coordination_scans WHERE scope=? ORDER BY id DESC LIMIT 1',(scope,)).fetchone()
        previous=json.loads(row[0]) if row else {}
        changes={key:('new' if key not in previous else 'changed') for key,value in assessments.items() if previous.get(key)!=value}
        for key in previous.keys()-assessments.keys():
            changes[key]='not observed this scan (not resolved)'
        with self.db:
            self.db.execute('INSERT INTO coordination_scans(scanned_at,scope,counts,errors,assessments,changes) VALUES (?,?,?,?,?,?)',
                            (utcnow(),scope,json.dumps(counts),json.dumps(errors),json.dumps(assessments),json.dumps(changes)))
        return changes
