"""Produce publication-ready figures only from a completed real-data release."""
from pathlib import Path
import argparse
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
from source.acquisition import ROOT

def make_figures(release,output):
    if not (release/'manifest.json').exists(): raise ValueError('No reviewed fitted release; figures not generated')
    output.mkdir(parents=True,exist_ok=True); data=pd.read_csv(release/'model_metrics.csv'); val=data[(data.partition=='validation')&(data.target=='power')].copy(); val['candidate']=val.model+' / pitch '+val.pitch.astype(str)
    pivot=val.pivot_table(index='turbine',columns='candidate',values='mean_absolute_error'); ax=pivot.plot.bar(figsize=(11,5)); ax.set(ylabel='Mean absolute error (kilowatts)',title='Validation comparison: electrical power'); ax.legend(fontsize=8); plt.tight_layout(); plt.savefig(output/'power_model_comparison.png',dpi=180); plt.close()
    evaluation=pd.read_csv(release/'evaluation.csv');ax=evaluation.plot.bar(x='turbine',y='false_alarms_per_30_monitored_days',legend=False,figsize=(8,4),color='#176e65');ax.set(ylabel='False alarm episodes per 30 monitored days',title='Held-out apparent healthy operation');plt.tight_layout();plt.savefig(output/'false_alarm_rate.png',dpi=180);plt.close()
    failure=pd.read_csv(release/'failures.csv');fig,ax=plt.subplots(figsize=(8,4));det=failure[failure.detected.eq(True)] if len(failure) else failure
    if len(det): ax.scatter(det.turbine,det.lead_days,alpha=.65);ax.set(xlabel='Turbine',ylabel='Warning lead time in days')
    else: ax.text(.5,.5,'No detected eligible recorded fault episodes',transform=ax.transAxes,ha='center');ax.set_axis_off()
    ax.set_title('Held-out warning lead time');fig.tight_layout();fig.savefig(output/'warning_lead_time.png',dpi=180);plt.close(fig)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--release',type=Path,default=ROOT/'public/release');p.add_argument('--output',type=Path,default=ROOT/'reports/figures');a=p.parse_args();make_figures(a.release,a.output)
