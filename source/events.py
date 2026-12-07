"""Conservative event alignment with half-open ten-minute measurement intervals."""
import numpy as np
import pandas as pd

CATEGORIES={'normal','curtailment','maintenance','standby','forced_stop','fault','unknown','notice'}
PRIORITY=['normal','standby','curtailment','maintenance','unknown','forced_stop','fault']
STEP=pd.Timedelta(minutes=10)

def reviewed_event_categories(raw, schema):
    """Use the recorded status and performance category, not code alone."""
    status = raw['Status'].fillna('').str.strip()
    category = raw['IEC category'].fillna('').str.strip()
    service = raw['Service contract category'].fillna('').str.strip()
    code = raw[schema['code']].astype(str).str.strip()
    result = pd.Series('unknown', index=raw.index, dtype=object)
    result.loc[status.isin(['Informational', 'Warning'])] = 'notice'
    result.loc[category.isin(['Technical Standby', 'Out of Environmental Specification'])] = 'standby'
    result.loc[category.eq('Out of Electrical Specification')] = 'forced_stop'
    result.loc[category.eq('Requested Shutdown')] = 'forced_stop'
    result.loc[category.eq('Scheduled Maintenance')] = 'maintenance'
    result.loc[status.eq('Curtailment') | category.eq('Partial Performance')] = 'curtailment'
    result.loc[status.eq('Stop') & category.eq('Forced outage')] = 'forced_stop'
    # These recorded component fault categories are investigation targets, not confirmed damage.
    component = service.str.contains(
        r'Controller error|Electrical error|Generator and Converter errors|Mechanical error|Pitch errors|Sensor error|Temperature error|Overspeed',
        regex=True,
    )
    result.loc[status.eq('Stop') & category.eq('Forced outage') & component] = 'fault'
    result.loc[status.eq('Informational') & category.eq('Full Performance') & code.isin(['0', '100210'])] = 'normal'
    result.loc[status.eq('Communication')] = 'unknown'
    return result



# This exception applies only to the exact record independently reviewed.
REVIEWED_REVERSED_SOURCE = (
    'Kelmarsh_SCADA_2016_3082.zip/'
    'Status_Kelmarsh_2_2016-01-03_-_2017-01-01_229.csv'
)
REVIEWED_REVERSED_BASIS = (
    'reviewed reversed maintenance timestamps; exclusion bounds only; '
    'recorded duration unknown; source data row 1623'
)


def quarantine_reviewed_reversed_event(
    raw, schema, turbine, source, start, end, category, endpoint_basis
):
    """Exclude the reviewed interval without claiming to repair its timestamps."""
    if source != REVIEWED_REVERSED_SOURCE or turbine != 2:
        return
    if schema.get('classification_policy') != 'recorded_status_and_category':
        return
    expected = {
        schema['start']: '2016-10-10 13:43:49',
        schema['end']: '2016-10-10 13:07:00',
        'Duration': '-01:-36:-49',
        'Status': 'Stop',
        schema['code']: '20',
        schema['description']: 'Manual stop - on site',
        'Service contract category': 'Manual stop (service)  (9)',
        'IEC category': 'Scheduled Maintenance',
    }
    if not set(expected).issubset(raw.columns):
        return
    match = pd.Series(raw.index == 1622, index=raw.index)
    for column, value in expected.items():
        match &= raw[column].eq(value).fillna(False)
    match &= end.lt(start) & category.eq('maintenance')
    if int(match.sum()) != 1:
        return
    # These bounds describe uncertainty, not a corrected maintenance duration.
    recorded_start = start.loc[match].copy()
    start.loc[match] = end.loc[match]
    end.loc[match] = recorded_start
    category.loc[match] = 'unknown'
    endpoint_basis.loc[match] = REVIEWED_REVERSED_BASIS


def normalize_events(raw, schema, turbine, source):
    """Retain incomplete event evidence without pretending its duration is known."""
    start = pd.to_datetime(raw[schema['start']], utc=True, errors='coerce', format='mixed')
    end = pd.to_datetime(raw[schema['end']], utc=True, errors='coerce', format='mixed') if schema['end'] else start.copy()
    codes = raw[schema['code']].astype(str).str.strip()
    description = raw[schema['description']].fillna('').astype(str) if schema['description'] else codes
    category = codes.map(schema['code_categories']).fillna('unknown')
    endpoint_basis = pd.Series('recorded', index=raw.index, dtype=object)
    if schema.get('classification_policy') == 'recorded_status_and_category':
        category = reviewed_event_categories(raw, schema)
        source_end = raw[schema['end']].fillna('').str.strip()
        missing = source_end.str.lower().isin(['', '-', 'nan', 'nat'])
        if (end.isna() & ~missing).any():
            raise ValueError(f'Unparseable nonempty event end: {source}')
        recovery = start[category.eq('normal') & start.notna()].sort_values()
        recovery_index = pd.DatetimeIndex(recovery)
        coverage_end = pd.Timestamp(schema['coverage_end'])
        informational = raw['Status'].fillna('').str.strip().eq('Informational')
        point = missing & informational
        end.loc[point] = start.loc[point]
        endpoint_basis.loc[point] = 'point notice; duration unknown'
        category.loc[point & category.eq('normal')] = 'notice'
        for index in raw.index[missing & ~informational]:
            # Exclude uncertain time until a subsequent explicit recovery marker.
            next_position = recovery_index.searchsorted(start.loc[index], side='right')
            if next_position < len(recovery_index):
                end.loc[index] = min(recovery_index[next_position], coverage_end)
            else:
                end.loc[index] = coverage_end
            endpoint_basis.loc[index] = 'conservative exclusion; actual end unknown'
            category.loc[index] = 'unknown'
    elif schema.get('point_events'):
        endpoint_basis.loc[end.isna()] = 'point event'
        end = end.fillna(start)
    quarantine_reviewed_reversed_event(
        raw, schema, turbine, source, start, end, category, endpoint_basis
    )
    if (start.isna() | end.isna() | (end < start)).any():
        raise ValueError(f'Invalid event intervals: {source}; review before alignment')
    if not set(category) <= CATEGORIES:
        raise ValueError('Unrecognised category in reviewed mapping')
    return pd.DataFrame({
        'turbine': turbine, 'start': start, 'end': end, 'code': codes,
        'category': category, 'description': description, 'source': source,
        'endpoint_basis': endpoint_basis,
    })


def align(frame, events, coverage_confirmed=False, unlogged_normal=False, timestamp_convention="start"):
    """Align using the reviewed start or end convention; retain source timestamps."""
    frame=frame.sort_index().copy(); times=frame.index
    if timestamp_convention not in {"start","end"}: raise ValueError("Unknown timestamp convention")
    if timestamp_convention=="end": times=times-STEP
    base='normal' if coverage_confirmed and unlogged_normal else 'unknown'
    state=np.full(len(times),base,dtype=object)
    for category in PRIORITY:
        difference=np.zeros(len(times)+1,dtype=int)
        for row in events.loc[events.category==category].itertuples():
            # Event overlaps [measurement start, measurement start + ten minutes).
            left=times.searchsorted(row.start-STEP,side='right')
            right=times.searchsorted(max(row.end,row.start+pd.Timedelta(nanoseconds=1)),side='left')
            if right>left: difference[left]+=1; difference[right]-=1
        active=np.cumsum(difference[:-1])>0
        state[active]=category
    frame['state']=state
    # Monitor during normal-status winds even if power or rotor speed falls abnormally.
    frame['eligible']=frame.state.eq('normal') & frame.wind_speed.between(3.5,25)
    return frame

def training_guard(frame, events, days=14):
    """Retrospective exclusion only for model fitting, not alarm inference."""
    allowed=frame.eligible & frame.power.gt(100) & frame.rotor_speed.gt(0)
    guarded = events.category.isin(['fault', 'forced_stop', 'maintenance'])
    if 'endpoint_basis' in events:
        # Keep the existing maintenance fitting buffer for the reviewed defect.
        guarded |= events.endpoint_basis.eq(REVIEWED_REVERSED_BASIS)
    for row in events[guarded].itertuples():
        allowed.loc[(frame.index>=row.start-pd.Timedelta(days=days))&(frame.index<row.end+pd.Timedelta(days=1))]=False
    return allowed
