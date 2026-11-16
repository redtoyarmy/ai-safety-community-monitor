"""Additive SQLite ledger. Existing findings are immutable to this workflow."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

from .coordination import utcnow
from .early_warning import assess, CATEGORIES

SCHEMA = '''
CREATE TABLE IF NOT EXISTS early_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS early_leads (
 id TEXT PRIMARY KEY, record TEXT NOT NULL, assessment TEXT NOT NULL,
 first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, decision TEXT NOT NULL DEFAULT 'open',
 reviewer_category TEXT, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS early_history (
 id INTEGER PRIMARY KEY, lead_id TEXT NOT NULL, at TEXT NOT NULL, kind TEXT NOT NULL,
 actor TEXT NOT NULL, note TEXT NOT NULL, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS early_observations (
 id INTEGER PRIMARY KEY, scan_id TEXT, lead_id TEXT NOT NULL, at TEXT NOT NULL, record TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS early_scans (
 id TEXT PRIMARY KEY, started_at TEXT NOT NULL, finished_at TEXT,
 status TEXT NOT NULL, mode TEXT NOT NULL, options TEXT NOT NULL,
 results TEXT NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS early_channels (
 domain TEXT PRIMARY KEY, first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,
 provenance TEXT NOT NULL, chronology TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS early_history_lead ON early_history(lead_id, id);
'''


def connect(path, readonly=False):
    path = Path(path).resolve()
    if not path.exists():
        raise FileNotFoundError('Existing research database required: '+str(path))
    con = sqlite3.connect(path.as_uri()+('?mode=ro' if readonly else '?mode=rw'), uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    return con


def tables(con):
    return {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def migrate(path):
    """Consistent private backup precedes every first additive schema installation."""
    with closing(connect(path, True)) as source:
        if 'early_meta' in tables(source):
            version = source.execute("SELECT value FROM early_meta WHERE key='schema_version'").fetchone()
            if version and version[0] == '1':
                return None
        if 'findings' not in tables(source):
            raise ValueError('Not an existing research database')
        folder = Path(path).resolve().parent/'backups'
        folder.mkdir(exist_ok=True, mode=0o700)
        backup = folder/('before-m3d-'+uuid4().hex+'.sqlite3')
        fd = os.open(backup, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        with closing(sqlite3.connect(backup)) as target:
            source.backup(target)
            if target.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('Backup integrity failed; migration not attempted')
    with closing(connect(path)) as con:
        con.executescript('BEGIN IMMEDIATE;\n'+SCHEMA)
        con.execute("INSERT OR REPLACE INTO early_meta VALUES ('schema_version','1')")
        con.execute("INSERT OR REPLACE INTO early_meta VALUES ('backup',?)",(str(backup),))
        con.commit()
    return str(backup)


def findings(con):
    rows = [dict(r) for r in con.execute('SELECT * FROM findings ORDER BY id')]
    for row in rows:
        for key in ('topics','corroborating','contradictions','related'):
            row[key] = json.loads(row[key])
    return rows


def original_digest(con):
    rows = [tuple(r) for r in con.execute('SELECT * FROM findings ORDER BY id')]
    return hashlib.sha256(json.dumps(rows,ensure_ascii=False).encode()).hexdigest()


def sync(path, records=None, config=None, scan_id=None):
    """Retain all prior leads. Log revisions without replacing reviewed decisions."""
    migrate(path)
    now = utcnow()
    with closing(connect(path)) as con, con:
        corpus = findings(con)
        supplied = corpus if records is None else records
        # Configured collectors and reporter domains are already known to this system.
        from urllib.parse import urlsplit
        root=Path(__file__).resolve().parents[1]
        configured=set()
        for filename in ('live-public.json','coordination-public.json'):
            cfg=json.loads((root/'config'/filename).read_text())
            entries=cfg.get('endpoints',[])+(cfg.get('sources',[]) if isinstance(cfg.get('sources'),list) else [])
            configured.update((urlsplit(e['url']).hostname or '').removeprefix('www.') for e in entries)
            configured.update(cfg.get('reporter_domains',[]))
        # Imported historical/synthetic examples never enter the live queue.
        selected = [r for r in supplied if r.get('scope','public') not in
                    ('synthetic','historical','historical_reference','historical_benchmark','post_publicity_reference')]
        known = {r[0] for r in con.execute('SELECT domain FROM early_channels')}
        if 'communication_channels' in tables(con):
            known |= {r[0] for r in con.execute('SELECT domain FROM communication_channels')}
        counts = dict(processed=len(selected), retained=0, research_retained=0, additional=0,
                      new_leads=0, changed=0, human_review=0, new_domain_references=0, new_channel_candidates=0, likely_benign=0)
        if scan_id:
            con.executemany('INSERT INTO early_observations(scan_id,lead_id,at,record) VALUES (?,?,?,?)',
                            [(scan_id,r['id'],now,json.dumps(r)) for r in supplied])
        # Historical references inform channel inventory, never current incident counts.
        for record in supplied:
            if record.get('scope') not in ('historical_reference','post_publicity_reference'):
                continue
            for candidate in assess(record,config,corpus,known=configured)['candidate_channels']:
                domain=candidate['domain']
                if domain not in known:
                    counts['new_domain_references']+=1;known.add(domain)
                    counts['new_channel_candidates'] += candidate.get('reference_kind') == 'possible communication channel'
                con.execute('INSERT INTO early_channels VALUES (?,?,?,?,?) ON CONFLICT(domain) DO UPDATE SET last_seen=excluded.last_seen',
                            (domain,now,now,json.dumps(dict(source=record['url'],context=candidate['context'],reference_kind=candidate.get('reference_kind'))),
                             record['scope']+'; website creation and current activity unknown; never fetched.'))
        outputs = []
        for record in selected:
            result = assess(record, config, corpus, known=configured)
            for candidate in result['candidate_channels']:
                candidate['new_to_system']=candidate['domain'] not in known
            result['scores']['source_novelty']=70 if any(c['new_to_system'] for c in result['candidate_channels']) else 0
            counts['retained'] += result['retained']
            counts['research_retained'] += result['research_retained']
            counts['additional'] += result['retained'] and not result['research_retained']
            counts['human_review'] += result['retained'] and result['category'] != 'Watch'
            counts['likely_benign'] += result['retained'] and result['likely_benign']
            outputs.append(dict(id=record['id'], title=record['title'], url=record['url'], **result))
            old = con.execute('SELECT * FROM early_leads WHERE id=?',(record['id'],)).fetchone()
            if not result['retained'] and not old:
                continue
            raw, assessed = json.dumps(record,sort_keys=True), json.dumps(result,sort_keys=True)
            if old is None:
                con.execute('INSERT INTO early_leads(id,record,assessment,first_seen,last_seen,updated_at) VALUES (?,?,?,?,?,?)',
                            (record['id'],raw,assessed,record.get('first_seen',record.get('retrieved_at',now)),now,now))
                kind = 'retained'; counts['new_leads'] += 1
            elif ({k:v for k,v in json.loads(old['record']).items() if k!='retrieved_at'} !=
                  {k:v for k,v in record.items() if k!='retrieved_at'} or old['assessment'] != assessed):
                con.execute('UPDATE early_leads SET record=?,assessment=?,last_seen=?,updated_at=? WHERE id=?',
                            (raw,assessed,now,now,record['id']))
                kind = 'changed'; counts['changed'] += 1
            else:
                con.execute('UPDATE early_leads SET record=?,last_seen=? WHERE id=?',(raw,now,record['id']))
                kind = None
            if kind:
                con.execute('INSERT INTO early_history(lead_id,at,kind,actor,note,payload) VALUES (?,?,?,?,?,?)',
                            (record['id'],now,kind,'system','Assessment updated; reviewer decision preserved',
                             json.dumps(dict(record=record,assessment=result,scan_id=scan_id))))
            for channel in result['candidate_channels']:
                domain = channel['domain']
                if domain not in known:
                    counts['new_domain_references'] += 1; known.add(domain)
                    counts['new_channel_candidates'] += channel.get('reference_kind') == 'possible communication channel'
                con.execute('INSERT INTO early_channels VALUES (?,?,?,?,?) ON CONFLICT(domain) DO UPDATE SET last_seen=excluded.last_seen',
                            (domain,now,now,json.dumps(dict(source=record['url'],context=channel['context'],reference_kind=channel.get('reference_kind'))),
                             'New to local queue; creation, activity dates and agent use unknown. Never fetched.'))
        return dict(counts=counts, rows=outputs, at=now)


def review(path, lead_id, action, reviewer, note, category=None):
    if action not in ('note','dismiss','defer','promote','reopen'):
        raise ValueError('Unknown reviewer action')
    if not reviewer.strip() or not note.strip() or len(note)>4000 or len(reviewer)>100:
        raise ValueError('Reviewer and concise rationale required')
    with closing(connect(path)) as con, con:
        row = con.execute('SELECT * FROM early_leads WHERE id=?',(lead_id,)).fetchone()
        if not row:
            raise ValueError('Unknown lead')
        if action == 'promote':
            if category not in CATEGORIES:
                raise ValueError('Select an investigation category')
            if category == 'Evidence-Supported Alert' and not json.loads(row['assessment'])['evidence_supported']:
                raise ValueError('Promotion cannot manufacture corroborated evidence')
        decision = {'dismiss':'dismissed','defer':'deferred','reopen':'open','promote':'open'}.get(action,row['decision'])
        selected = category if action == 'promote' else None if action == 'reopen' else row['reviewer_category']
        now=utcnow()
        con.execute('UPDATE early_leads SET decision=?,reviewer_category=?,updated_at=? WHERE id=?',
                    (decision,selected,now,lead_id))
        con.execute('INSERT INTO early_history(lead_id,at,kind,actor,note,payload) VALUES (?,?,?,?,?,?)',
                    (lead_id,now,action,reviewer.strip(),note.strip(),json.dumps(dict(previous=row['decision'],decision=decision,category=selected))))


def snapshot(path):
    """Read-only dashboard access: no migration, scan, filesystem write or network."""
    with closing(connect(path, True)) as con:
        names=tables(con)
        records=findings(con)
        leads=[]
        if 'early_leads' in names:
            for row in con.execute('SELECT * FROM early_leads ORDER BY updated_at DESC,id'):
                item=dict(row);item['record']=json.loads(item['record']);item['assessment']=json.loads(item['assessment'])
                item['category']=item['reviewer_category'] or item['assessment']['category']
                leads.append(item)
        scans=[dict(r) for r in con.execute('SELECT * FROM early_scans ORDER BY started_at DESC')] if 'early_scans' in names else []
        for scan in scans:
            scan['results']=json.loads(scan['results']);scan['options']=json.loads(scan['options'])
        runs=[dict(r) for r in con.execute('SELECT * FROM runs ORDER BY id DESC')] if 'runs' in names else []
        for run in runs:
            for key in ('sources','counts','errors'):
                run[key]=json.loads(run.get(key,'[]'))
        channels=[dict(r) for r in con.execute('SELECT * FROM early_channels ORDER BY first_seen DESC')] if 'early_channels' in names else []
        legacy=[dict(r) for r in con.execute('SELECT * FROM communication_channels')] if 'communication_channels' in names else []
        historical=con.execute("SELECT assessments FROM coordination_scans WHERE scope='historical_benchmark' ORDER BY id DESC LIMIT 1").fetchone() if 'coordination_scans' in names else None
        return dict(records=records,leads=leads,scans=scans,runs=runs,channels=channels,legacy_channels=legacy,
                    historical_results=json.loads(historical[0]) if historical else None,initialized='early_meta' in names)


def history(path, lead_id):
    with closing(connect(path,True)) as con:
        return [dict(r) for r in con.execute('SELECT * FROM early_history WHERE lead_id=? ORDER BY id DESC',(lead_id,))]


def filter_leads(leads, query='', sources=(), categories=(), confidence=(0,100), risks=(),
                 verification='All', decisions=(), start=None, end=None, sort='urgency'):
    rows=[]
    for row in leads:
        r,a=row['record'],row['assessment']
        if query.casefold() not in (r['title']+' '+r['summary']+' '+r['source']).casefold():continue
        if sources and r['source'] not in sources:continue
        if categories and row['category'] not in categories:continue
        from .evidence_profile import confidence_value
        assessed_confidence=confidence_value(r,a)
        # Unassessed leads remain discoverable regardless of numeric range.
        if assessed_confidence is not None and not confidence[0]<=assessed_confidence<=confidence[1]:continue
        if risks and not set(risks)&set(a['risk_categories']):continue
        if verification=='Evidence supported' and not a['evidence_supported']:continue
        if verification=='Unverified' and a['evidence_supported']:continue
        if decisions and row['decision'] not in decisions:continue
        day=row['first_seen'][:10]
        if start and day<str(start):continue
        if end and day>str(end):continue
        rows.append(row)
    return sorted(rows,key=lambda r:r['first_seen'] if sort=='newest' else r['assessment']['scores']['investigation_urgency'],reverse=True)
