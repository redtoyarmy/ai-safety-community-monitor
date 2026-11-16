"""Offline, versioned reference import. No network, source execution, or live alerts.

ATLAS: Apache-2.0. AIID selected metadata/classifications: CC-BY-SA-4.0.
Report text, submissions, media and arbitrary unknown fields never persist.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tarfile
from uuid import uuid4

ATLAS_LICENSE = 'Apache-2.0'
AIID_LICENSE = 'CC-BY-SA-4.0'
AIID_TERMS = 'https://incidentdatabase.ai/terms-of-use/'
SCHEMA = '''
CREATE TABLE IF NOT EXISTS ref_imports (
 id TEXT PRIMARY KEY, source TEXT NOT NULL, version TEXT NOT NULL,
 sha256 TEXT NOT NULL, source_url TEXT NOT NULL, license TEXT NOT NULL,
 imported_at TEXT NOT NULL, details TEXT NOT NULL,
 UNIQUE(source,version));
CREATE TABLE IF NOT EXISTS ref_items (
 import_id TEXT NOT NULL, kind TEXT NOT NULL, id TEXT NOT NULL, payload TEXT NOT NULL,
 PRIMARY KEY(import_id,kind,id));
'''


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def backup(path, label):
    """Private, consistent backup before modifying an existing local database."""
    path=Path(path)
    if not path.exists():return None
    folder=path.parent/'backups';folder.mkdir(exist_ok=True,mode=0o700)
    target=folder/(label+'-'+uuid4().hex+'.sqlite3')
    fd=os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as src:
        with closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
            if dst.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Invalid backup')
    return str(target)


def read(path):
    if not Path(path).exists():return dict(imports=[],items=[])
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)) as con:
        con.row_factory=sqlite3.Row
        imports=[dict(r) for r in con.execute('SELECT * FROM ref_imports ORDER BY imported_at,id')]
        for r in imports:r['details']=json.loads(r['details'])
        items=[dict(r, payload=json.loads(r['payload'])) for r in con.execute('SELECT i.* FROM ref_items i JOIN ref_imports r ON r.id=i.import_id ORDER BY i.kind,i.id,r.imported_at,r.id')]
    return dict(imports=imports,items=items)


def save(path,source,version,sha,source_url,license,items,details):
    """Atomic immutable versions; repeated same input is a no-op, conflicts fail."""
    existing=read(path)
    for old in existing['imports']:
        if old['source']==source and old['version']==version:
            if old['sha256']!=sha:raise ValueError('Version already pinned to a different hash')
            return old['id']
    saved_backup=backup(path,'before-reference-import')
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists():
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    ident=hashlib.sha256((source+version+sha).encode()).hexdigest()
    with closing(sqlite3.connect(path)) as con:
        con.executescript('BEGIN IMMEDIATE;'+SCHEMA)
        con.execute('INSERT INTO ref_imports VALUES (?,?,?,?,?,?,?,?)',
                    (ident,source,version,sha,source_url,license,now(),json.dumps(dict(details,backup=saved_backup))))
        con.executemany('INSERT INTO ref_items VALUES (?,?,?,?)',
                        [(ident,kind,str(key),json.dumps(payload,sort_keys=True)) for kind,key,payload in items])
        con.commit()
    return ident


def checked(path,sha,max_bytes):
    if Path(path).stat().st_size>max_bytes:raise ValueError('Input size cap exceeded')
    if not re.fullmatch('[0-9a-f]{64}',sha) or digest(path)!=sha:raise ValueError('Input SHA256 mismatch')


def import_atlas(path,db,sha,revision,source_url):
    checked(path,sha,16*1024*1024)
    if not re.fullmatch('[0-9a-f]{40}',revision):raise ValueError('Pinned Git revision required')
    expected=f'https://raw.githubusercontent.com/mitre-atlas/atlas-data/{revision}/dist/'
    if not source_url.startswith(expected):raise ValueError('Official pinned ATLAS source required')
    import yaml
    data=yaml.safe_load(Path(path).read_text())
    if str(data.get('format-version','')).split('.')[0]!='6':raise ValueError('Unsupported ATLAS format; review schema first')
    version=data['collection']['version'];items=[]
    for kind,key in [('tactic','tactics'),('technique','techniques')]:
        for ident,obj in data[key].items():
            if obj.get('id')!=ident:raise ValueError('ATLAS identifier mismatch')
            payload={k:obj[k] for k in ('id','name','description','references','created-date','modified-date','platforms','maturity') if k in obj}
            payload['url']='https://atlas.mitre.org/'+key+'/'+ident
            payload['tactics']=[r['target'] for r in data['relationships'].get(ident,{}).get('achieves',[])]
            payload['license']=ATLAS_LICENSE;payload['revision']=revision
            items.append((kind,ident,payload))
    return save(db,'MITRE ATLAS',version,sha,source_url,ATLAS_LICENSE,items,
                dict(format_version=data['format-version'],revision=revision,attribution='Copyright 2021–2026 MITRE',
                     license_url=f'https://github.com/mitre-atlas/atlas-data/blob/{revision}/LICENSE',
                     coverage='All tactics and techniques; original references retained. No case-study report text imported.'))


def date_value(value):
    """Keep original date strings too. Date-only values never invent clock precision."""
    if not value:return None
    value=str(value)
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):return value
    if re.match(r'^[A-Z][a-z]{2} [A-Z][a-z]{2} \d\d \d{4}',value):
        return datetime.strptime(value[:15],'%a %b %d %Y').date().isoformat()
    try:return datetime.fromisoformat(value.replace('Z','+00:00')).isoformat()
    except ValueError:return None


def sanitize_incident(row,reports):
    ident=int(row['incident_id']);selected=[]
    ids={int(r['report_number'] if isinstance(r,dict) else r) for r in row.get('reports',[])}
    for report in reports:
        if int(report.get('report_number',-1)) not in ids:continue
        selected.append({k:report.get(k) for k in ('report_number','url','date_published','date_downloaded','date_submitted','epoch_date_submitted','submitters','authors') if k in report})
        selected[-1]['publication_date']=date_value(report.get('date_published'))
    dates=[r['publication_date'] for r in selected if r['publication_date']]
    # Do not retain internal account IDs, protected prose, media or inferred identities.
    editors=[' '.join(str(e.get(k,'')) for k in ('first_name','last_name')).strip() if isinstance(e,dict) else str(e) for e in row.get('editors',[])]
    return dict(id=ident,title=str(row.get('title',''))[:1000],incident_date=date_value(row.get('date')),
                incident_date_original=row.get('date'),reports=selected,report_ids=sorted(ids),editors=editors,
                first_publication=min(dates) if dates else None,first_publication_basis='Earliest report date in this imported subset; exact first public timestamp unverified',
                exact_first_publication_timestamp=None,scope='historical_reference',
                url=f'https://incidentdatabase.ai/cite/{ident}/',license=AIID_LICENSE,
                implicated_systems=row.get('implicated_systems',[]),
                origin_group='dsewiki-investigation-and-derivatives' if ident==1668 else f'aiid-incident-{ident}')


# Exclude narrative attributes even when the classifications collection is licensed.
CLASS_FIELDS={'Intent','Severity','Harm Type','Near Miss','Level of Autonomy','AI Techniques',
              'AI Applications','Relevant AI functions','Sector of Deployment','Location',
              'Risk Domain','Risk Subdomain','Entity','Timing','Domain','Subdomain','Annotation Status'}


def sanitize_classification(row):
    attributes=[]
    for a in row.get('attributes',[]):
        if a.get('short_name') not in CLASS_FIELDS:continue
        try:value=json.loads(a['value_json'])
        except (ValueError,KeyError,TypeError):continue
        if len(json.dumps(value))<=2000:attributes.append(dict(name=a['short_name'],value=value))
    # Legacy snapshots encode categorical attributes as direct keys.
    for key in sorted(CLASS_FIELDS & row.keys()):attributes.append(dict(name=key,value=row[key]))
    ids=[int(r['incident_id'] if isinstance(r,dict) else r) for r in row.get('incidents',[])]
    return dict(incident_ids=ids,namespace=row.get('namespace'),attributes=attributes,license=AIID_LICENSE,
                limitation='Publisher classifications, not independently audited detector labels; narrative and unknown fields omitted.')


def import_aiid_page(path,db,sha,version,source_url):
    checked(path,sha,16*1024*1024)
    data=json.loads(Path(path).read_text())['result']['data'];incident=data['incident']
    ident=int(incident['incident_id'])
    if source_url!=f'https://incidentdatabase.ai/page-data/cite/{ident}/page-data.json':raise ValueError('Official incident data URL required')
    items=[('incident',ident,sanitize_incident(incident,data['allMongodbAiidprodReports']['nodes']))]
    for row in data['allMongodbAiidprodClassifications']['nodes']:
        items.append(('classification',row['id'],sanitize_classification(row)))
    return save(db,f'AIID page {ident}',version,sha,source_url,AIID_LICENSE,items,
                dict(terms=AIID_TERMS,attribution='Responsible AI Collaborative and AIID contributors; see per-incident editors/report submitters',
                     coverage='Selected official page metadata, NOT a complete database snapshot',
                     excluded=['reports.text','report descriptions','submissions','media','internal account IDs','narrative classification attributes']))


def import_aiid_snapshot(path,db,sha,version,source_url):
    """Read JSON exports from an official archive without extracting filesystem paths.

    Unknown collections ignored. Bounded members and total decoded bytes. Schema drift
    fails before any DB mutation. This adapter is contract-tested on authored archives;
    production bulk validation is pending because the official download returned 403.
    """
    checked(path,sha,160*1024*1024)
    if not source_url.startswith('https://pub-72b2b2fc36ec423189843747af98f80e.r2.dev/backup-'):raise ValueError('Official snapshot URL required')
    collections={};total=0
    with tarfile.open(path,'r:bz2') as archive:
        for number,member in enumerate(archive):
            if number>2000:raise ValueError('Archive member budget exceeded')
            name=Path(member.name).name
            kind=next((k for k in ('incidents','reports','classifications') if name in (k+'.json','aiidprod.'+k+'.json')),None)
            if not kind:continue
            if not member.isfile() or member.size>256*1024*1024:raise ValueError('Unsafe or oversized collection')
            total+=member.size
            if total>400*1024*1024:raise ValueError('Decoded byte budget exceeded')
            if kind in collections:raise ValueError('Duplicate collection')
            raw=archive.extractfile(member).read().decode('utf-8')
            try:rows=json.loads(raw)
            except json.JSONDecodeError:rows=[json.loads(line) for line in raw.splitlines() if line.strip()]
            if not isinstance(rows,list):raise ValueError('Unsupported JSON export shape')
            collections[kind]=rows
    if not {'incidents','reports','classifications'}<=collections.keys():raise ValueError('Required JSON collections missing')
    items=[('incident',r['incident_id'],sanitize_incident(r,collections['reports'])) for r in collections['incidents']]
    for n,r in enumerate(collections['classifications']):items.append(('classification',str(r.get('_id',r.get('id',n))),sanitize_classification(r)))
    return save(db,'AIID snapshot',version,sha,source_url,AIID_LICENSE,items,
                dict(terms=AIID_TERMS,attribution='Responsible AI Collaborative and AIID contributors',
                     coverage='Metadata and selected categorical classifications; protected report text excluded',decoded_bytes=total))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('kind',choices=['atlas','aiid-page','aiid-snapshot']);p.add_argument('input');p.add_argument('--db',default='data/threat-reference.sqlite3');p.add_argument('--sha256',required=True);p.add_argument('--version',required=True);p.add_argument('--source-url',required=True)
    a=p.parse_args();fn={'atlas':import_atlas,'aiid-page':import_aiid_page,'aiid-snapshot':import_aiid_snapshot}[a.kind]
    print(fn(a.input,a.db,a.sha256,a.version,a.source_url))


if __name__=='__main__':main()
