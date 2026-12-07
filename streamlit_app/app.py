"""Free hosted analytics edition; reads the reviewed compact export, not the local server."""
import json
import os
from streamlit.components.v1 import iframe
from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title='Kelmarsh | Wind farm intelligence',layout='wide')
st.markdown('''<style>.stApp{background:radial-gradient(ellipse at 90% 0%,#d0dbf7,transparent 55%),#eff5fb;color:#172a44}[data-testid="stMetric"]{background:#ffffffad;border:1px solid white;border-radius:20px;padding:18px;box-shadow:0 9px 32px #57739912} .block-container{max-width:1700px;padding-top:1.2rem} </style>''',unsafe_allow_html=True)
st.title('Kelmarsh — Intelligent Wind Farm Digital Twin')
st.caption('Engineering portfolio · Richard Wanjala Okello · Historical measurements, not live operation')
st.markdown('[GitHub source code](https://github.com/RichWOkello/Kelmarsh_Digital_Twin) · [Interactive 3D browser edition](https://richwokello.github.io/Kelmarsh_Digital_Twin/)')
@st.cache_data
def load(path):
    return json.loads(path.read_text(encoding='utf-8'))
path=Path(__file__).resolve().parents[1]/'docs/data/portfolio.json'
if not path.is_file():
    st.warning('The reviewed portfolio export has not been committed. Run scripts.export_portfolio locally and push docs/data.');st.stop()
data=load(path); df=pd.DataFrame(data['rows']); df['timestamp']=pd.to_datetime(df.timestamp,utc=True)
s=data['summary']; st.info(f"Independent portfolio edition: {data['days']} days of real held-out measurements, {data['start'][:10]} to {data['end_exclusive'][:10]} (exclusive). Evaluation below uses the complete held-out test period.")
a,b,c,d=st.columns(4);a.metric('Installed capacity','12.30 MW');b.metric('Mean power R²',f"{s['power_r2']:.2%}");c.metric('Mean power MAE',f"{s['power_mae']:.2f} kW");d.metric('Candidate events detected',f"{s['detected_events']}/{s['eligible_events']}")
# Share the exact same browser application, not a second Three.js implementation.
# Set KELMARSH_PAGES_URL=http://127.0.0.1:8020/ only for local development.
PAGES_URL=os.environ.get('KELMARSH_PAGES_URL','https://richwokello.github.io/Kelmarsh_Digital_Twin/')
tab3d,tab,evaltab,about=st.tabs(['Digital twin · 3D & assistant','Fleet & historical replay','Scientific evaluation','About the project'])
with tab3d:
    st.caption('The original Engineering Edition interface is embedded below, including its browser-based project assistant. No local Llama or laptop is required. The Pages website must be deployed first.')
    st.markdown(f'[Open the full-screen browser dashboard]({PAGES_URL})')
    iframe(PAGES_URL,height=1120,scrolling=True)
    st.caption('If the embedded window is blocked by your browser, use the full-screen link above. The analytical tabs remain available.')
with tab:
    times=list(pd.date_range(data['start'],data['end_exclusive'],freq='10min',inclusive='left')); stamp=st.select_slider('Historical time (UTC)',options=times,value=times[len(times)//2],format_func=lambda t:str(t)); frame=df[df.timestamp==stamp]; power=frame.power.dropna();st.metric('Farm output (measured subset)',f'{power.sum()/1000:.2f} MW' if len(power) else 'Unavailable',f'{len(power)}/6 turbines reporting');
    for i,col in enumerate(st.columns(3)):
        with col:
            for t in (i+1,i+4):
                r=frame[frame.turbine==t]; val=r.iloc[0] if len(r) else {};p=val.get('power');st.metric(f'WT-{t:02}',f'{p/1000:.2f} MW' if pd.notna(p) else 'Unavailable');st.caption(f"Condition: {val.get('health','Unavailable')} · {val.get('state','No reading')}")
    t=st.selectbox('Inspect turbine',list(range(1,7)),format_func=lambda i:f'Turbine {i:02}')
    st.subheader('Selected interval telemetry');st.dataframe(frame[frame.turbine==t].drop(columns=['timestamp'],errors='ignore'),hide_index=True,use_container_width=True)
    hist=df[df.turbine==t].set_index('timestamp').sort_index(); st.subheader('Measured and expected power (kW)');st.line_chart(hist[[k for k in ['power','expected_power'] if k in hist]])
    st.subheader('Wind speed (m/s)');st.line_chart(hist[['wind_speed']]);st.subheader('Condition score');
    if 'score' in hist:st.line_chart(hist[['score']])
    st.download_button('Download selected turbine example CSV',hist.reset_index().to_csv(index=False),'kelmarsh_turbine_example.csv','text/csv')
with evaltab:
    a,b,c=st.columns(3);a.metric('Unmatched alarm episodes',s['false_alarms']);b.metric('Unassessable candidates',s['unassessable_events']);c.metric('Mean detected lead',f"{s['mean_lead_days']:.2f} days" if s['mean_lead_days'] is not None else 'Unavailable')
    st.caption('Exploratory candidate-event evaluation. A warning is not a confirmed mechanical failure.');st.dataframe(pd.DataFrame(data['evaluation']),hide_index=True,use_container_width=True);st.dataframe(pd.DataFrame(data['model_metrics']),hide_index=True,use_container_width=True)
with about:
    st.write('Richard Wanjala Okello — project owner and developer. Control engineering, data science, machine learning and renewable energy systems.')
    st.write('This edition embeds the shared animated GitHub Pages dashboard and its browser evidence assistant, and adds Python analytics. Both use the compact historical export. New-file model inference and Llama are available only in the full local edition.');st.caption('Data: Charlie Plumley and Roberta Takeuchi, Kelmarsh wind farm data v4 (2025), Cubico Sustainable Investments. CC BY 4.0; derived subset and model outputs.')
    st.markdown('[Open dataset (Zenodo)](https://doi.org/10.5281/zenodo.16807551) · [GitHub profile](https://github.com/RichWOkello)')
