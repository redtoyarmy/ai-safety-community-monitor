"""Read-only views over genuine stored reference/correlation data."""
from pathlib import Path
import json
import math
import altair as alt
import pandas as pd
import streamlit as st
from src.stateful_correlation import read_graph,sidecar,sync_graph
from src.threat_reference import read as read_references
from src.covert_context import terms

PAGES=['Coordination Explorer','MITRE ATLAS Threat Map','Historical Incident Comparison','Incident Evolution Timeline']


def render(page,db,safe_link):
    graph=read_graph(sidecar(db));refs=read_references(Path(db).with_name('threat-reference.sqlite3'))
    st.subheader(page)
    st.caption('Stored observations and reference metadata only. Similarity and technique matches do not establish intent, identity or independent objectives.')
    if page=='Coordination Explorer':
        with st.expander('Offline analysis budgets'):
            a,b=st.columns(2)
            k=a.number_input('Human-review workload',1,200,10)
            detail=b.number_input('Detailed analyses',1,200,50)
            pairs=a.number_input('Pair comparisons',1,20000,5000)
            records=b.number_input('Records per run',1,2000,500)
            if st.button('Update correlation from stored observations'):
                sync_graph(db,budget=dict(review_workload=int(k),max_detailed=int(detail),max_pairs=int(pairs),max_records=int(records)));st.rerun()
        if not graph:st.info('No correlation run stored. Use the offline update above.');return
        c1,c2,c3=st.columns(3);c1.metric('Records screened',graph['costs']['records_screened']);c2.metric('Candidate components',len(graph['clusters']));c3.metric('Review slots',len(graph['escalation']))
        st.caption('Components link associations, not actor groups. Detailed analysis can be deferred by budget; all observations remain stored.')
        st.dataframe([{k:r[k] for k in ('title','source','baseline_score','score','priority_boost','consequence','retained','detailed_analysis','review_decision')} for r in graph['rows']],hide_index=True,width='stretch')
        rows=graph['rows']
        if rows:
            chosen=st.selectbox('Explore record',range(len(rows)),format_func=lambda i:rows[i]['title'])
            row=rows[chosen];safe_link(row['url']);edges=[e for e in graph['edges'] if row['id'] in (e['source'],e['target'])]
            kind=st.multiselect('Relationship evidence',['observed','inferred'],default=['observed','inferred'])
            edges=[e for e in edges if e['kind'] in kind]
            st.dataframe([dict(kind=e['kind'],relationship=e['relationship'],source=e['source'],target=e['target'],uncertainty=e['uncertainty']) for e in edges],width='stretch',hide_index=True)
            shown=edges[:30];nodes=[dict(x=0,y=0,label=row['title'],kind='selected observation')];lines=[]
            for i,e in enumerate(shown):
                angle=2*math.pi*i/max(1,len(shown));x,y=math.cos(angle),math.sin(angle)
                target=e['target'] if e['source']==row['id'] else e['source']
                nodes.append(dict(x=x,y=y,label=target,kind=e['kind']));lines.append(dict(x=0,y=0,x2=x,y2=y,kind=e['kind']))
            if lines:
                line=alt.Chart(pd.DataFrame(lines)).mark_rule(opacity=.5).encode(x='x:Q',y='y:Q',x2='x2:Q',y2='y2:Q',color='kind:N',strokeDash='kind:N')
                points=alt.Chart(pd.DataFrame(nodes)).mark_circle(size=130).encode(x=alt.X('x:Q',axis=None),y=alt.Y('y:Q',axis=None),color='kind:N',tooltip=['label','kind'])
                st.altair_chart((line+points).interactive(),width='stretch')
            with st.expander('Exact edge evidence and uncertainty'):st.json(edges)
        st.subheader('Costs and coverage');st.json(dict(costs=graph['costs'],coverage=graph['coverage']))
        evaluation=Path(__file__).resolve().parents[1]/'reports/stateful-correlation-evaluation.json'
        if evaluation.exists():
            with st.expander('Evaluation — experimental, not validated field performance'):st.json(json.loads(evaluation.read_text()))
    elif page=='MITRE ATLAS Threat Map':
        imports=[r for r in refs['imports'] if r['source']=='MITRE ATLAS']
        if not imports:st.info('No versioned ATLAS vocabulary imported.');return
        st.dataframe([{k:r[k] for k in ('source','version','sha256','license','imported_at')} for r in imports],hide_index=True)
        tactics={r['id']:r['payload']['name'] for r in refs['items'] if r['kind']=='tactic'}
        mappings=[dict(title=row['title'],**m) for row in (graph or {}).get('rows',[]) for m in row['atlas']]
        st.caption('Only budget-selected leads have detailed mappings. No match is a coverage gap, not a safety verdict. Counts are descriptive resemblance, not attacks.')
        chart=[]
        for m in mappings:
            for tactic in m['tactics']:chart.append(dict(tactic=tactics.get(tactic,tactic),technique=m['name'],title=m['title']))
        if chart:st.altair_chart(alt.Chart(pd.DataFrame(chart)).mark_rect().encode(x='tactic:N',y='technique:N',color='count():Q',tooltip=['tactic','technique','count()']),width='stretch')
        st.dataframe([dict(title=m['title'],technique=m['technique'],name=m['name'],uncertainty=m['uncertainty'],evidence=m['evidence']) for m in mappings],hide_index=True,width='stretch')
        for m in mappings[:20]:
            with st.expander(m['technique']+' · '+m['title']):
                safe_link(m['citation'],'Official technique');safe_link(m['source_url'],'Observed source');st.json(m)
        with st.expander('Imported vocabulary and original citations'):
            techniques=[r for r in refs['items'] if r['kind']=='technique']
            chosen=st.selectbox('Technique',range(len(techniques)),format_func=lambda i:techniques[i]['id']+' '+techniques[i]['payload']['name'])
            st.json(techniques[chosen])
    elif page=='Historical Incident Comparison':
        st.warning('Historical references are excluded from live lead counts and detector labels. Similarity is an investigative analogy, not corroboration.')
        incidents=[r for r in refs['items'] if r['kind']=='incident']
        if not incidents:st.info('No historical reference metadata imported.');return
        index=st.selectbox('Historical reference',range(len(incidents)),format_func=lambda i:str(incidents[i]['id'])+' · '+incidents[i]['payload']['title'])
        item=incidents[index];r=item['payload'];safe_link(r['url'],'AIID citation and contributors')
        st.write(dict(incident_date=r['incident_date'],earliest_report_date=r['first_publication'],exact_first_publication_timestamp=r['exact_first_publication_timestamp']))
        st.caption(r['first_publication_basis']);st.caption('Responsible AI Collaborative / AIID contributors · CC BY-SA 4.0. Metadata adaptation; protected report text omitted.')
        st.dataframe(r['reports'],hide_index=True,width='stretch')
        classes=[c['payload'] for c in refs['items'] if c['kind']=='classification' and r['id'] in c['payload']['incident_ids']]
        if classes:st.json(classes)
        else:st.info('No publisher classifications supplied for this incident in the retrieved data. None were invented.')
        words=terms(r['title']);similar=[]
        for row in (graph or {}).get('rows',[]):
            overlap=words&terms(row['title'])
            if len(overlap)>=2:similar.append(dict(title=row['title'],shared_title_terms=', '.join(sorted(overlap)),url=row['url']))
        st.subheader('Title-term analogies — not evidence of a shared incident');st.dataframe(similar,hide_index=True,width='stretch')
        with st.expander('Import provenance and licensing'):st.json(refs['imports'])
        st.info('Coverage: three selected official AIID records. Full archive and Excel export returned HTTP 403; bulk coverage is unavailable. Incident 1 is a classification/control reference, not an agent-coordination finding.')
    else:
        scope=st.radio('Timeline scope',['Local observation availability','Historical reference dates'])
        timeline=[]
        if scope=='Local observation availability':
            for r in (graph or {}).get('rows',[]):
                timeline.append(dict(title=r['title'],date=r['available_at'],kind='available to local replay',source=r['url'],uncertainty='Local availability, not behavior occurrence'))
                if r.get('event_at'):timeline.append(dict(title=r['title'],date=r['event_at'],kind='reported event',source=r['url'],uncertainty='Source claim'))
        else:
            for item in refs['items']:
                if item['kind']!='incident':continue
                r=item['payload']
                for key,kind in [('incident_date','reported incident date'),('first_publication','earliest imported report date')]:
                    if r[key]:timeline.append(dict(title=r['title'],date=r[key],kind=kind,source=r['url'],uncertainty='Date-level metadata; exact clock time unknown'))
        if timeline:
            frame=pd.DataFrame(timeline);frame['plot_date']=pd.to_datetime(frame['date'],utc=True,errors='coerce')
            st.altair_chart(alt.Chart(frame.dropna(subset=['plot_date'])).mark_circle(size=75).encode(x='plot_date:T',y=alt.Y('kind:N',title=None),color='kind:N',tooltip=['title','date','kind','source','uncertainty']).interactive(),width='stretch')
            st.dataframe(timeline,hide_index=True,width='stretch')
        else:st.info('No stored dated observations for this scope.')
        st.caption('Dates are not interchangeable. A late discovery of an old incident is not an early-warning success. Date-only references plot at the start of the day for display only.')
