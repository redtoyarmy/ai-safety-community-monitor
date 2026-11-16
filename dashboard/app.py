"""Local investigation workbench. Refreshes read SQLite; only confirmed scans network."""
from pathlib import Path
import json
import os
import sys
from contextlib import closing

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import streamlit as st
import pandas as pd
import altair as alt
from src.early_store import snapshot, filter_leads, history, review, sync
from src.early_scan import registry, run_scan, running, render_report
from src.early_warning import CATEGORIES, settings
from src.decoding import decode
from src.covert_context import terms
from src.coordination import host_candidate
from src.discovery import canonical_url
from dashboard.threat_views import PAGES, render as render_threat_view
from dashboard.evidence_chart import render as render_evidence_chart
from src.evidence_profile import profile

DB=Path(os.environ.get('AI_SAFETY_DB',ROOT/'data/live-research.sqlite3'))
st.set_page_config(page_title='AI Safety • Intelligence',page_icon='◈',layout='wide')
st.title('AI Safety Intelligence')
st.caption('LOCAL RESEARCH WORKBENCH  /  Discover broadly · Conclude cautiously')


def safe_link(url,label='Original source'):
    try:
        normalized=canonical_url(url)
        if host_candidate(normalized):st.link_button(label,normalized)
    except (ValueError,TypeError):st.text('Source URL unavailable or excluded')


def read_json(name):
    path=ROOT/name
    return json.loads(path.read_text()) if path.exists() else None


def lead_table(rows):
    result=[]
    for row in rows:
        r=row['record'];a=row['assessment'];p=profile(r,a)
        result.append(dict(Title=r['title'],Source=r['source'],URL=r['url'],
            Discovered=row['first_seen'],Published=r.get('published_at'),Event=r.get('event_at') or 'Unknown',
            Priority=row['category'],Evidence_category=p['display_type'],Source_type=p['source_type'],
            Confidence=p['confidence_label'],Consequence=p['consequence_label'],
            Described_risks=', '.join(p['described_risks']) or 'None assessed',
            Observed_behavior_claims=', '.join(p['observed_risks']) or 'None established',
            Assessment_explanation=p['assessment_explanation'],
            Corroboration=a['corroboration_count'],Decision=row['decision']))
    return result


def measurement_table(detectors):
    def rate(m,key):
        value=m.get(key);ci=m.get(key+'_ci95')
        if value is None:return 'Not estimable'
        return f'{100*value:.1f}%' + (f' [{100*ci[0]:.1f}–{100*ci[1]:.1f}]' if ci else '')
    st.dataframe([dict(Assessment=name,Precision=rate(m,'precision'),Recall=rate(m,'recall'),
                       False_positive_rate=rate(m,'false_positive_rate'),Coverage=rate(m,'coverage'),
                       True_positive=m['tp'],False_positive=m['fp'],Missed=m['fn']) for name,m in detectors.items()],
                 width='stretch',hide_index=True)
    st.caption('Brackets show descriptive 95% Wilson intervals; label quality and dependence still limit interpretation.')


def detail(row):
    r,a=row['record'],row['assessment']
    p=profile(r,a)
    st.divider();st.subheader('Investigation record');st.text(r['title']);safe_link(r['url'])
    c1,c2,c3=st.columns(3)
    c1.metric('Evidence confidence',p['confidence_label'])
    c2.metric('Potential consequence if true',p['consequence_label'])
    c3.metric('Investigation urgency',a['scores']['investigation_urgency'])
    st.caption('0–100 ordinal triage values; not calibrated probabilities. Priority is not verification.')
    st.caption(p['assessment_explanation'])
    st.write({'Source type':p['source_type'],'Evidence category':p['display_type']})
    observed,interpret,connections,timeline=st.tabs(['Observations & context','Assessment & alternatives','Relationships','Timeline & review'])
    with observed:
        st.text(r['summary'])
        st.caption('Stored public source excerpt or metadata; not a verified agent transcript.')
        st.write({'First observed':row['first_seen'],'Last seen':row['last_seen'],
                  'Publication':r.get('published_at'),'Event':r.get('event_at'),'Scope':r.get('scope','public research metadata')})
        st.subheader('Representation analysis')
        decoded=decode(r['summary'])
        transforms=[t for t in decoded['transformations'] if t['reversible']]
        if transforms:
            for t in transforms:
                st.text(t['method']);st.code(t['text'],language=None)
        else:st.info('No reversible representation recovered. Unknown meaning remains unknown.')
        st.caption(decoded['limitations'])
    with interpret:
        st.text('Retention reasons: '+('; '.join(a['reasons']) or 'Previous lead retained'))
        st.json(dict(a['scores'],evidence_confidence=p['confidence'],potential_consequence=p['consequence']))
        st.caption('Unassessed values shown as null. Original assessment values remain preserved in the history.')
        st.subheader('Research-review assessment, preserved separately');st.json(a['research_review'])
        st.subheader('Possible alternative explanations')
        for text in a['alternative_explanations']:st.text('• '+text)
        st.subheader('Remaining unknowns')
        for text in a['unknowns']:st.text('• '+text)
        st.subheader('Next investigative steps')
        for text in a['next_steps']:st.text('• '+text)
    with connections:
        st.caption('Topic similarity and common words are associations, not independent corroboration or inferred intent.')
        for label,key in [('Reviewed corroboration','corroborating'),('Contradictory evidence','contradictions'),('Related source records','related')]:
            st.subheader(label)
            if not r.get(key):st.text('No stored evidence links.')
            for url in r.get(key,[])[:10]:safe_link(url,url)
        st.subheader('Referenced websites — never fetched automatically')
        st.dataframe(a['candidate_channels'],width='stretch',hide_index=True)
        st.text('Public participant attribution: '+str(r.get('author') or 'Unavailable; no inferred agent identity'))
    with timeline:
        events=history(DB,row['id'])
        st.dataframe([{k:e[k] for k in ('at','kind','actor','note')} for e in events],width='stretch',hide_index=True)
        with st.form('review_'+row['id']):
            actor=st.text_input('Reviewer name');action=st.selectbox('Action',['note','dismiss','defer','promote','reopen'])
            category=st.selectbox('Category for promotion',list(CATEGORIES))
            note=st.text_area('Rationale / follow-up investigation note',max_chars=4000)
            submitted=st.form_submit_button('Save reviewer action')
        if submitted:
            try:
                review(DB,row['id'],action,actor,note,category);st.rerun()
            except ValueError as exc:st.error(str(exc))


try:data=snapshot(DB)
except (FileNotFoundError, OSError) as exc:
    st.error(str(exc));st.stop()
st.sidebar.caption('Read-only external access · Manual scans only')
page=st.sidebar.radio('Workspace',['Overview','Investigation queue','Early warning','Coordination & channels','Research & validation','Sources & coverage','Run research scan']+PAGES)
st.sidebar.write('Research scan: '+('RUNNING' if running(DB) else 'idle'))
st.sidebar.caption('Refreshing this dashboard does not collect external data.')
if not data['initialized']:
    st.info('Initialize the local investigation ledger to analyze existing records. A database backup is created first.')
    if st.button('Initialize local investigations (offline)'):
        sync(DB,config=read_json('config/exploratory.json'));st.rerun()
    st.stop()
leads=data['leads'];active=[r for r in leads if r['decision']=='open']

if page in PAGES:
    render_threat_view(page,DB,safe_link)

elif page=='Overview':
    latest=data['scans'][0] if data['scans'] else None
    new=latest['results'].get('counts',{}).get('new_leads',0) if latest else 0
    metrics=[('Research records',len(data['records'])),('New leads • last scan',new),
             ('Priority investigations',sum(r['category']=='Priority Review' for r in active)),
             ('Potential incident leads',sum(profile(r['record'],r['assessment'])['incident_candidate'] and bool(set(r['assessment']['risk_categories'])&{'persistence','deception','boundary_crossing'}) for r in active)),
             ('Coordination leads',sum('coordination' in profile(r['record'],r['assessment'])['observed_risks'] for r in active)),
             ('New channel candidates • last scan',latest['results'].get('counts',{}).get('new_channel_candidates',0) if latest else 0),
             ('Evidence-supported incidents',sum(r['assessment']['evidence_supported'] for r in active)),
             ('Open investigations',len(active))]
    for start in (0,4):
        for col,(name,value) in zip(st.columns(4),metrics[start:start+4]):col.metric(name,value)
    st.warning('Potential incident leads are unverified research hypotheses. High consequence is not high confidence.')
    successful=next((s for s in data['scans'] if s['status']=='complete'),None)
    st.caption('Last fully successful scan: '+(successful['finished_at'] if successful else 'No complete M3D scan yet; see Sources for partial results and earlier collection.'))
    if active:
        scope=st.radio('Plot scope',['Latest overview export (10)','All open findings'],horizontal=True)
        shown=filter_leads(active)[:10] if scope=='Latest overview export (10)' else active
        render_evidence_chart(shown,safe_link)
    st.subheader('Needs attention');st.dataframe(lead_table(filter_leads(active)[:10]),width='stretch',hide_index=True)

elif page in ('Investigation queue','Early warning'):
    st.subheader(page)
    c1,c2,c3=st.columns(3)
    query=c1.text_input('Search titles, observations and sources')
    sources=c2.multiselect('Source',sorted({r['record']['source'] for r in leads}))
    categories=c3.multiselect('Investigation priority',list(CATEGORIES))
    c1,c2,c3=st.columns(3)
    confidence=c1.slider('Assessed evidence confidence',0,100,(0,100))
    c1.caption('Not evaluated findings remain included at every numeric range.')
    risks=c2.multiselect('Risk category',sorted({k for r in leads for k in r['assessment']['risk_categories']}))
    verification=c3.selectbox('Verification',['All','Unverified','Evidence supported'])
    c1,c2,c3=st.columns(3)
    decisions=c1.multiselect('Reviewer decision',['open','deferred','dismissed'],default=['open'])
    sort=c2.selectbox('Sort',['urgency','newest'])
    dates=c3.date_input('Discovery date range',value=())
    start,end=(dates if isinstance(dates,tuple) and len(dates)==2 else (None,None))
    rows=filter_leads(leads,query,sources,categories,confidence,risks,verification,decisions,start,end,sort)
    if page=='Early warning':
        for col,name in zip(st.columns(4),CATEGORIES):col.metric(name,sum(r['category']==name for r in rows))
        st.caption('Watch retains ambiguity. Priority Review requests attention. Evidence-Supported Alert requires reviewed corroboration.')
    st.caption(f'{len(rows)} matching retained leads. Click column headers to sort; use the selector below for the full record.')
    st.dataframe(lead_table(rows),width='stretch',hide_index=True)
    if rows:
        selected=st.selectbox('Open investigation',range(len(rows)),format_func=lambda i:rows[i]['record']['title'])
        detail(rows[selected])
    else:st.info('No stored findings match these filters. No demonstration records are inserted.')

elif page=='Coordination & channels':
    st.subheader('Communication and behavioral leads')
    rows=[r for r in leads if r['assessment']['risk_categories'] or r['assessment']['candidate_channels'] or r['assessment']['research_review']['transcript']['decoder_alert']]
    st.dataframe(lead_table(rows),width='stretch',hide_index=True)
    st.subheader('Candidate platforms and cross-platform references')
    st.caption('First seen means first observed by this system. Creation/activity dates are unknown unless separately sourced. No candidate was fetched.')
    st.dataframe(data['channels'],width='stretch',hide_index=True)
    with st.expander('Preserved earlier channel inventory'):st.dataframe(data['legacy_channels'],width='stretch',hide_index=True)
    if rows:
        chosen=st.selectbox('Explore evidence relationships',range(len(rows)),format_func=lambda i:rows[i]['record']['title'])
        row=rows[chosen];r=row['record'];nodes=[dict(x=0,y=0,label='Selected source',kind='source')];edges=[]
        urls=list(dict.fromkeys(row['assessment']['related_websites']+r.get('related',[])))[:12]
        for i,url in enumerate(urls):
            nodes.append(dict(x=1,y=i-len(urls)/2,label=url,kind='reference / topic association'))
            edges.append(dict(x=0,y=0,x2=1,y2=i-len(urls)/2))
        if edges:
            graph=alt.Chart(pd.DataFrame(edges)).mark_rule(color='#527084').encode(x='x:Q',y='y:Q',x2='x2:Q',y2='y2:Q')
            points=alt.Chart(pd.DataFrame(nodes)).mark_circle(size=160).encode(x=alt.X('x:Q',axis=None),y=alt.Y('y:Q',axis=None),color='kind:N',tooltip=['label','kind'])
            st.altair_chart((graph+points).interactive(),width='stretch')
        else:st.info('No stored reference edges for this record.')
        common=[];words=terms(r['summary'])
        for other in rows:
            if other['id']==row['id']:continue
            overlap=sorted(words & terms(other['record']['summary']))
            if len(overlap)>=3:common.append(dict(source=other['record']['title'],shared_terms=', '.join(overlap[:8])))
        with st.expander('Recurring terminology — unvalidated association'):st.dataframe(common[:20],hide_index=True)
        detail(row)
    else:st.info('No qualifying coordination observations stored.')

elif page=='Research & validation':
    section=st.selectbox('Evidence collection',['Milestone 3D comparison','Milestone 3C evaluation','Research knowledge base','DSEWiki historical benchmark'])
    if section=='Milestone 3D comparison':
        st.info('Real-world retention and workload are measurable. Recall and useful-finding precision remain unknown without independent labels.')
        if data['scans']:
            result=data['scans'][0]['results'];counts=result.get('counts',{})
            c1,c2,c3=st.columns(3)
            c1.metric('Exploratory retention',counts.get('retained',0))
            c2.metric('Research-review retention',counts.get('research_retained',0))
            c3.metric('Active review workload',counts.get('human_review',0))
            st.write(result.get('limitations',[]))
        evaluation=read_json('reports/exploratory-evaluation.json')
        if evaluation:
            st.warning('The following regression metrics use authored synthetic scenarios, not real-world ground truth.')
            measurement_table({k:v['metrics'] for k,v in evaluation['results'].items()})
            st.dataframe([dict(mode=k,review_workload=v['review_workload'],investigations_per_useful=v['investigations_per_useful_finding']) for k,v in evaluation['results'].items()],hide_index=True)
            with st.expander('Protocol and exact regression results'):st.json(evaluation)
    elif section=='Milestone 3C evaluation':
        result=read_json('reports/research-detection-evaluation.json')
        if result:
            st.warning('1,600 externally sourced producer-labeled examples; known confounds. Behavioral coverage is zero on transcript-only data.')
            measurement_table(result['external']['splits']['test']['detectors'])
            st.caption('319 held-apart test rows; 211 producer-labeled positives. No validated real-world detection gain.')
            st.subheader('Human review status');st.json(result['human_audit'])
            with st.expander('Authored synthetic behavioral contracts'):measurement_table(result['episodes']['splits']['test']['detectors'])
    elif section=='Research knowledge base':
        kb=read_json('benchmarks/research-knowledge-base.json')
        st.caption('Paper access does not grant dataset redistribution or training rights.')
        for paper in kb['papers']:
            with st.expander(paper['title']):
                safe_link(paper['url'],'Reviewed full text');st.text(paper['coverage'])
                st.text('Paper license: '+paper['paper_license'])
                for claim in paper['claims']:
                    st.text(claim['finding']);safe_link(claim['url'],'Supporting section '+claim['section'])
        st.subheader('Dataset and asset restrictions')
        st.dataframe(kb['assets'],width='stretch',hide_index=True)
        with st.expander('Complete provenance and research inventory'):st.json(kb)
    else:
        st.warning('Historical reconstruction. No demonstrated prospective detection lead time; not a current incident count.')
        document=read_json('benchmarks/dsewiki.json')
        st.dataframe([dict(case=c['id'],event=c['evidence'][0].get('event_at'),available=c['evidence'][0].get('available_at'),
                           source=c['evidence'][0]['source_url'],expected_alert=c.get('expected_alert')) for c in document['cases']],width='stretch',hide_index=True)
        if data['historical_results']:st.json(data['historical_results'])
        with st.expander('Historical evidence and provenance'):st.json(document)

elif page=='Sources & coverage':
    st.subheader('Authorized collection and actual coverage')
    st.dataframe([dict(name=n,url=e['url'],scope=e.get('scope','public metadata; not verified direct agent behavior'),rules=e['rules_url']) for n,e in registry().items()],width='stretch',hide_index=True)
    st.info('Reddit, Moltbook and GitHub Discussions currently have no active approved collector. Student Doctor Network is excluded. Unknown domains remain references only.')
    if data['scans']:
        for scan in data['scans'][:5]:
            with st.expander(scan['started_at']+' • '+scan['status'],expanded=scan==data['scans'][0]):
                st.dataframe(scan['results'].get('sources',[]),width='stretch',hide_index=True)
    with st.expander('Earlier research collection history'):
        for run in data['runs'][:3]:st.write(run['started_at']);st.dataframe(run['sources'],width='stretch',hide_index=True)

else:
    st.subheader('Run Research Scan')
    st.caption('Bounded public GET requests only. Both modes are compared on the same records. Mode selects which assessment to emphasize in the result.')
    with st.form('scan',clear_on_submit=True):
        mode=st.radio('Operating mode',['exploratory','research-review'])
        names=st.multiselect('Authorized sources',list(registry()),default=['LessWrong public RSS','Alignment Forum public RSS'])
        c1,c2=st.columns(2)
        requests=c1.number_input('Maximum requests',1,40,12)
        records=c2.number_input('Maximum records',1,200,80)
        focus=st.text_input('Optional topic focus (local text filter)',max_chars=120)
        st.caption('Thresholds are independent ordinal gates; changing them does not change research-review conclusions.')
        cfg=read_json('config/exploratory.json')
        a,b,c=st.columns(3)
        cfg['retention_threshold']=a.number_input('A • Signal retention',1,100,cfg['retention_threshold'])
        cfg['investigation_threshold']=b.number_input('B • Active investigation',1,100,cfg['investigation_threshold'])
        cfg['escalation_threshold']=c.number_input('C • Human escalation',1,100,cfg['escalation_threshold'])
        confirmed=st.checkbox('I confirm network requests to the selected authorized sources for this scan.',value=False)
        submitted=st.form_submit_button('Run Research Scan',type='primary',disabled=running(DB))
    if submitted:
        bar=st.progress(0.0,text='Validating scan')
        try:
            result=run_scan(DB,names=names,max_requests=int(requests),max_records=int(records),mode=mode,
                            confirmed=confirmed,focus=focus,config=settings(cfg),progress=lambda v,t:bar.progress(v,text=t))
            render_report(DB);st.success('Scan finished; observations and source failures saved.');st.json(result['counts'])
            st.caption('Selected mode: '+mode)
            shown=[r for r in result['rows'] if r['retained'] if mode=='exploratory' or r['research_retained']]
            st.dataframe([dict(title=r['title'],category=r['category'],reasons=', '.join(r['reasons'])) for r in shown],width='stretch',hide_index=True)
            st.dataframe(result['sources'],width='stretch',hide_index=True)
        except (ValueError,OSError) as exc:st.error(str(exc))
