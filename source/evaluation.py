"""Measure eligible recorded failure episodes without conflating stops and component failures."""
import pandas as pd
from source.model_training import TEST_START,metrics

def failure_episodes(events):
    faults=events[events.category.eq('fault')].sort_values('start'); episodes=[]
    for e in faults.itertuples():
        if episodes and e.start<=episodes[-1]['end']+pd.Timedelta(days=1):
            episodes[-1]['end']=max(e.end,episodes[-1]['end']); episodes[-1]['descriptions']+='; '+e.description
        else: episodes.append(dict(start=e.start,end=e.end,descriptions=e.description))
    return episodes

def evaluate(frame,events,turbine,targets,window_days=30):
    test=frame[frame.index>=TEST_START]; starts=test.index[test.alarm_start]; claimed=set(); details=[]
    apparent=test.eligible.copy(); episodes=failure_episodes(events)
    for e in episodes:
        start=e['start']; lower=start-pd.Timedelta(days=window_days)
        apparent.loc[(test.index>=lower)&(test.index<=e['end'])]=False
        if start<TEST_START: continue
        before=test.loc[(test.index>=lower)&(test.index<start)]
        covered=int(before.score.notna().sum())
        eligible=lower>=TEST_START and covered>=144
        matches=[a for a in starts if lower<=a<start and a not in claimed]
        alarm=matches[0] if eligible and matches else None
        if alarm is not None: claimed.add(alarm)
        details.append(dict(turbine=turbine,failure_start=start,description=e['descriptions'],eligible=eligible,monitored_intervals=covered,alarm_time=alarm,lead_days=(start-alarm).total_seconds()/86400 if alarm is not None else None,detected=bool(alarm is not None),window_days=window_days))
    monitored=apparent & test.score.notna(); false_count=int((test.alarm_start & monitored).sum()); hours=monitored.sum()/6
    summary=dict(turbine=turbine,window_days=window_days,eligible_failures=sum(x['eligible'] for x in details),detected_failures=sum(x['detected'] for x in details),unassessable_failures=sum(not x['eligible'] for x in details),false_alarm_episodes=false_count,healthy_monitored_hours=float(hours),false_alarms_per_30_monitored_days=float(false_count/(hours/720)) if hours else None,monitoring_coverage=float(test.score.notna().mean()) if len(test) else None)
    prediction=[dict(turbine=turbine,target=t,partition='test',**metrics(test.loc[apparent,t],test.loc[apparent,'expected_'+t])) for t in targets]
    return summary,details,prediction
