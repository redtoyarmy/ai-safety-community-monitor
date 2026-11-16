"""Fixed-range grouped evidence plot and a separate, explicit unassessed inventory."""
import altair as alt
import pandas as pd
import streamlit as st
from src.evidence_profile import DISPLAY_TYPES,grouped,profile

COLORS=['#68B7FF','#BE9BFF','#62D7BC','#FFB75F','#F2768B','#A5B4CB','#E5CC83','#8B98A8']


def score_chart(groups):
    evaluated=[g for g in groups if g['confidence'] is not None and g['consequence'] is not None]
    frame=pd.DataFrame(evaluated,columns=['group_id','source_type','confidence','consequence','count','titles'])
    color=alt.Color('source_type:N',scale=alt.Scale(domain=list(DISPLAY_TYPES),range=COLORS),legend=None)
    base=alt.Chart(frame).encode(
        x=alt.X('confidence:Q',title='Evidence confidence (0–100)',scale=alt.Scale(domain=[0,100],nice=False,zero=True),axis=alt.Axis(values=[0,20,40,60,80,100])),
        y=alt.Y('consequence:Q',title='Potential consequence if true (0–100)',scale=alt.Scale(domain=[0,100],nice=False,zero=True),axis=alt.Axis(values=[0,20,40,60,80,100])))
    points=base.mark_circle(opacity=.8).encode(color=color,size=alt.Size('count:Q',scale=alt.Scale(range=[150,1100]),legend=alt.Legend(title='Findings at this point')),
        tooltip=['source_type:N','confidence:Q','consequence:Q','count:Q','group_id:N'])
    # No scale-bound selection / .interactive(): scrolling cannot alter 0–100 axes.
    if evaluated:
        return (points+base.mark_text(dy=-15,color='#EDF2F7').encode(text='count:Q')).properties(width=300,height=240).facet(facet=alt.Facet('source_type:N',title=None),columns=2)
    return points.properties(height=250)


def inspect(row,safe_link):
    r,a=row['record'],row['assessment'];p=profile(r,a)
    st.subheader(r['title']);safe_link(p['source_url'],'Original source')
    st.write({'Source type':p['source_type'],'Evidence category':p['display_type'],
              'Publication date':p['published_at'] or 'Not supplied','First observed':row.get('first_seen'),
              'Assessment version':p['assessment_version'],'Evidence context':p['evidence_context']})
    c1,c2=st.columns(2);c1.metric('Evidence confidence',p['confidence_label']);c2.metric('Potential consequence if true',p['consequence_label'])
    st.caption(p['assessment_explanation'])
    st.subheader('Specific supporting evidence')
    if p['supporting_evidence']:
        for evidence in p['supporting_evidence']:
            st.text(evidence['risk']+' — '+evidence['role']);st.text(evidence['quote'])
    else:st.info('No specific behavioral evidence supports a score. The stored excerpt below supports source classification and research relevance only.')
    st.text(r.get('summary') or 'No source excerpt stored.')
    st.caption('Source excerpt is a claim or research description, not independent confirmation. Source classification is heuristic and can be reviewed.')
    st.write('Exploratory retention: '+('retained' if a.get('retained') else 'previously retained')+' · '+row['category'])
    with st.expander('Original assessment — preserved history, may contain legacy defaults'):
        st.json(a)


def render(rows,safe_link):
    st.subheader('Evidence confidence and potential consequence')
    st.caption('Source types are separate. Bubble numbers count overlapping findings; score positions are never jittered. Missing assessments are not plotted at zero.')
    kinds=st.multiselect('Evidence categories',list(DISPLAY_TYPES),default=[],key='plot_types',placeholder='All evidence categories')
    rows=[r for r in rows if not kinds or profile(r['record'],r['assessment'])['display_type'] in kinds]
    groups=grouped(rows)
    st.altair_chart(score_chart(groups),width='stretch')
    missing=[g for g in groups if g['confidence'] is None or g['consequence'] is None]
    if missing:
        st.info(f"{sum(g['count'] for g in missing)} findings have at least one assessment marked Not evaluated. They remain retained below.")
        missing_frame=pd.DataFrame([dict(g,label=f"{g['source_type']} · confidence {g['confidence_label']} · consequence {g['consequence_label']}") for g in missing])
        chart=alt.Chart(missing_frame).mark_bar().encode(
            y=alt.Y('label:N',title=None,axis=alt.Axis(labelLimit=540)),
            x=alt.X('count:Q',title='Number of findings (not a score)',axis=alt.Axis(tickMinStep=1)),
            color=alt.Color('source_type:N',scale=alt.Scale(domain=list(DISPLAY_TYPES),range=COLORS),legend=None),
            tooltip=['source_type:N','confidence_label:N','consequence_label:N','count:Q'])
        st.altair_chart(chart,width='stretch')
    if not groups:st.info('No matching retained findings.');return
    choices=['All findings']+[g['group_id'] for g in groups]
    labels={g['group_id']:f"{g['source_type']} · confidence {g['confidence_label']} · consequence {g['consequence_label']} · {g['count']} findings" for g in groups}
    chosen=st.selectbox('Inspect score group',choices,format_func=lambda key:labels.get(key,key))
    ids=next((g['ids'] for g in groups if g['group_id']==chosen),None)
    members=[r for r in rows if ids is None or r['id'] in ids]
    st.dataframe([dict(Title=r['record']['title'],Category=profile(r['record'],r['assessment'])['display_type'],
                        Confidence=profile(r['record'],r['assessment'])['confidence_label'],
                        Consequence=profile(r['record'],r['assessment'])['consequence_label'],
                        Source=r['record']['url'],Published=r['record'].get('published_at')) for r in members],hide_index=True,width='stretch')
    chosen=st.selectbox('Examine a finding',[r['id'] for r in members],format_func=lambda id:next(r['record']['title'] for r in members if r['id']==id))
    inspect(next(r for r in members if r['id']==chosen),safe_link)
