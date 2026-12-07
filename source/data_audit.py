"""Forensic audit: preserve raw files, retain original values, record all decisions."""
import csv
import io
import re
from collections import Counter
import numpy as np
import pandas as pd

INTERVAL = pd.Timedelta(minutes=10)


def read_header(open_stream):
    """Read the export preamble and locate the actual comma-separated header."""
    with open_stream() as binary:
        stream = io.TextIOWrapper(binary, encoding='utf-8-sig', errors='strict')
        preamble = []
        for number, line in enumerate(stream):
            if number > 100:
                break
            fields = next(csv.reader([line]))
            if fields and fields[0].strip().lstrip('#').strip().lower() in {'date and time','timestamp','date/time','datetime','time stamp','time','date and time (utc)','timestamp (utc)'} and len(fields) > 2:
                columns = [x.strip() for x in fields]
                columns[0] = 'timestamp'
                if columns[-1] == '':
                    columns.pop()
                if len(columns) != len(set(columns)) or '' in columns:
                    raise ValueError('Duplicate or blank measurement header; manual review required')
                return number, columns, preamble
            preamble.append(line.rstrip('\r\n'))
    raise ValueError('Timestamp header not recognised; inspect source preamble')


def time_grid(year):
    return pd.date_range(f'{year}-01-01', f'{year+1}-01-01', freq='10min', inclusive='left', tz='UTC', name='timestamp')


def reconstruct(open_stream, year, chunk_size=10000):
    """Keep first occurrence in source order, then test later copies for conflicts.

    Process one turbine-year in chunks. A later populated cell differing from the
    first is never silently merged. Every affected timestamp is flagged.
    """
    header_line, columns, preamble = read_header(open_stream)
    canonical = None
    counts = Counter()
    conflict_counts = Counter()
    populated_counts = Counter()
    invalid_records = []
    blocks = []
    total = 0
    previous = None
    with open_stream() as stream:
        reader = pd.read_csv(stream, skiprows=header_line+1, header=None, names=columns,
                             usecols=range(len(columns)), index_col=False, dtype=str,
                             keep_default_na=False, na_values=['','NaN','nan'], chunksize=chunk_size,
                             encoding='utf-8-sig', on_bad_lines='error')
        for chunk in reader:
            source_rows = np.arange(total+header_line+2, total+header_line+2+len(chunk))
            total += len(chunk)
            raw_time = chunk.pop('timestamp')
            # The published export convention is Coordinated Universal Time.
            timestamps = pd.to_datetime(raw_time, errors='coerce', utc=True, format='mixed')
            invalid = timestamps.isna()
            outside = ~invalid & (timestamps.dt.year != year)
            off_grid = ~invalid & (timestamps.dt.floor('10min') != timestamps)
            bad = invalid | outside | off_grid
            for i in np.flatnonzero(bad.to_numpy()):
                invalid_records.append(dict(source_line=int(source_rows[i]), raw_timestamp=raw_time.iloc[i], reason='unparseable' if invalid.iloc[i] else 'outside_year' if outside.iloc[i] else 'off_grid'))
            chunk.index = pd.DatetimeIndex(timestamps, name='timestamp')
            chunk['source_line'] = source_rows
            chunk = chunk.loc[~bad.to_numpy()]
            if chunk.empty:
                continue
            idx = chunk.index
            if previous is not None and idx[0] < previous:
                blocks.append(int(chunk.source_line.iloc[0]))
            blocks.extend(chunk.source_line.iloc[np.flatnonzero(idx[1:] < idx[:-1])+1].astype(int).tolist())
            previous = idx[-1]
            counts.update(idx.value_counts().to_dict())
            # First rows remain immutable, even when the first contains missing values.
            known = canonical.index if canonical is not None else pd.DatetimeIndex([], tz='UTC')
            is_new = ~idx.isin(known) & ~idx.duplicated(keep='first')
            new = chunk.loc[is_new]
            if len(new):
                canonical = new.copy() if canonical is None else pd.concat([canonical,new])
            later = chunk.loc[~is_new].drop(columns='source_line')
            if len(later):
                first = canonical.loc[later.index, later.columns]
                # Compare raw text, conservatively flagging even different encodings of equal numbers.
                populated = later.notna().any(axis=1)
                difference = (later.notna() & (first.isna() | later.ne(first))).any(axis=1)
                populated_counts.update(later.index[populated].value_counts().to_dict())
                conflict_counts.update(later.index[difference].value_counts().to_dict())
    if canonical is None:
        canonical = pd.DataFrame(columns=columns[1:]+['source_line'], index=pd.DatetimeIndex([],tz='UTC',name='timestamp'))
    canonical = canonical.sort_index()
    grid = time_grid(year)
    multiplicity = pd.Series(counts, dtype='int64').reindex(canonical.index, fill_value=0)
    populated = pd.Series(populated_counts,dtype='int64').reindex(canonical.index,fill_value=0)
    conflicts = pd.Series(conflict_counts,dtype='int64').reindex(canonical.index,fill_value=0)
    missing = grid.difference(canonical.index)
    flags = pd.DataFrame({'source_line':canonical.source_line,'timestamp_copies':multiplicity,'later_populated_copies':populated,'conflicting_copies':conflicts},index=canonical.index)
    expected = len(grid)
    summary = dict(year=year,raw_rows=total,unique_grid_rows=len(canonical),expected_grid_rows=expected,
                   missing_grid_rows=len(missing),invalid_timestamp_rows=len(invalid_records),
                   duplicate_rows=int((multiplicity-1).sum()),duplicate_timestamps=int((multiplicity>1).sum()),
                   later_populated_rows=int(populated.sum()),conflicting_rows=int(conflicts.sum()),
                   blocks=len(blocks)+int(len(canonical)>0),
                   reconstruction_matches_published_pattern=bool(year in (2023,2024) and total==(2174760 if year==2023 else 2174904) and len(canonical)==expected and len(blocks)==80 and populated.sum()==0 and not invalid_records),
                   timestamp_basis='Coordinated Universal Time; published export convention; naive timestamps interpreted accordingly',
                   disposition='first occurrence retained for audit only; conflicts are not resolved; no interpolation')
    return canonical.drop(columns='source_line'), flags, summary, missing, invalid_records, blocks, preamble


def base_unit(name):
    match = re.search(r'\(([^()]*)\)\s*$', name)
    return (name[:match.start()].strip(),match.group(1).strip()) if match else (name.strip(),'')


def rule(name):
    """Broad screening limits, not manufacturer-certified operating limits."""
    base, unit = base_unit(name)
    base, unit = base.lower(), unit.lower().replace('°','')
    if base.startswith('wind speed') and ',' not in base and unit in {'m/s','m s-1'}:
        return (0,40)
    if base=='power' and unit=='kw': return (-100,2300)
    if base=='rotor speed' and unit in {'rpm','r/min'}: return (0,20)
    if base.startswith('pitch angle') and ',' not in base and unit in {'deg','degree','degrees'}: return (-180,180)
    if 'temperature' in base and ',' not in base and unit in {'c','degc','deg c','deg. c','celsius'}: return (-40,180)
    return None


def signal_audit(frame, freeze_length=6):
    """Summarise every source column; record suspected frozen runs and invalid values."""
    summaries, issues = [], []
    for name in frame.columns:
        original = frame[name]
        value = pd.to_numeric(original,errors='coerce')
        finite = value.notna() & np.isfinite(value)
        invalid = original.notna() & ~finite
        valid = value.where(finite)
        first, last = valid.first_valid_index(), valid.last_valid_index()
        inside = (frame.index>=first)&(frame.index<=last) if first is not None else np.zeros(len(frame),dtype=bool)
        same = valid.eq(valid.shift()) & valid.notna() & (frame.index.to_series().diff()==INTERVAL)
        groups = (~same).cumsum()
        frozen = valid.notna() & (valid.groupby(groups).transform('size')>=freeze_length)
        bounds = rule(name)
        range_flag = finite & ~valid.between(*bounds) if bounds else pd.Series(False,index=frame.index)
        for kind, mask in [('non_numeric_or_infinite',invalid),('suspected_frozen_run',frozen),('outside_screening_range',range_flag)]:
            if mask.any():
                # Store contiguous flagged runs, not millions of redundant single-cell rows.
                selected = frame.index[mask]
                starts = np.r_[True, np.diff(selected.asi8)!=INTERVAL.value]
                indices = np.flatnonzero(starts)
                ends = np.r_[indices[1:]-1,len(selected)-1]
                issues.extend(dict(signal=name,flag=kind,start=str(selected[a]),end=str(selected[b]),intervals=int(b-a+1)) for a,b in zip(indices,ends))
        base,unit=base_unit(name)
        summaries.append(dict(signal=name,base=base,header_unit=unit,rows=len(frame),nonmissing_raw=int(original.notna().sum()),finite_numeric=int(finite.sum()),first_finite=str(first) if first is not None else '',last_finite=str(last) if last is not None else '',missing_within_observed_span=int((~finite & inside).sum()),before_first_observation=int((frame.index<first).sum()) if first is not None else len(frame),after_last_observation=int((frame.index>last).sum()) if last is not None else 0,unparseable_or_infinite=int(invalid.sum()),frozen_intervals=int(frozen.sum()),outside_range=int(range_flag.sum()),screening_bounds=str(bounds or ''),minimum=valid.min(),maximum=valid.max()))
    return pd.DataFrame(summaries),pd.DataFrame(issues,columns=['signal','flag','start','end','intervals'])


def exact_signal(frame, base, units):
    matches=[c for c in frame.columns if base_unit(c)[0].casefold()==base.casefold() and base_unit(c)[1].casefold() in units]
    return matches[0] if len(matches)==1 else None


def numeric(frame, col):
    return pd.to_numeric(frame[col],errors='coerce').replace([np.inf,-np.inf],np.nan)


def energy_audit(frame):
    """Provisional diagnostic using export-header units, not a certified mapping."""
    p=exact_signal(frame,'Power',{'kw'}); e=exact_signal(frame,'Energy Export',{'kwh'})
    if not p or not e: return {'status':'not_tested: exact headers not found'},pd.DataFrame()
    pair=pd.DataFrame({'expected_energy':numeric(frame,p)/6,'reported_energy':numeric(frame,e)}).dropna()
    pair['residual']=pair.reported_energy-pair.expected_energy
    daily=pair.resample('D').agg(['sum','count'])
    days=pd.DataFrame({'intervals':daily[('residual','count')],'expected_energy':daily[('expected_energy','sum')],'reported_energy':daily[('reported_energy','sum')]})
    days['complete_day']=days.intervals==144
    days['difference']=days.reported_energy-days.expected_energy
    days['relative_difference_percent']=100*days.difference/days.expected_energy.where(days.expected_energy>1200)
    expected_total=pair.expected_energy.sum()
    return dict(status='provisional: header units; mapping and electrical scope need review',paired_intervals=len(pair),above_rated_energy=int((pair.reported_energy>2050/6).sum()),mean_absolute_residual=float(pair.residual.abs().mean()),residual_standard_deviation=float(pair.residual.std()),annual_paired_difference_percent=float(100*pair.residual.sum()/expected_total) if expected_total>0 else None,complete_days=int(days.complete_day.sum())),days


def wind_audit(frame):
    names=[exact_signal(frame,b,{'m/s'}) for b in ['Wind speed','Wind speed Sensor 1','Wind speed Sensor 2']]
    if not all(names): return pd.DataFrame()
    values=pd.concat([numeric(frame,n) for n in names],axis=1); values.columns=['primary','sensor_one','sensor_two']
    # The three channels must all be finite and physically plausible for the identity test.
    values=values.where((values>=0)&(values<=40)).dropna()
    differences=pd.DataFrame({'primary_minus_average':values.primary-(values.sensor_one+values.sensor_two)/2,'primary_minus_sensor_two':values.primary-values.sensor_two,'sensor_one_minus_two':values.sensor_one-values.sensor_two})
    result=differences.resample('MS').mean(); result['paired_intervals']=differences.resample('MS').size()
    result['near_average']=result.primary_minus_average.abs()<=0.02; result['near_sensor_two']=result.primary_minus_sensor_two.abs()<=0.02
    return result


def mapping_candidates(columns, mapping_rows):
    """Exact token evidence only; never automatically approve a feature or units."""
    records=[]
    for column in columns:
        base,unit=base_unit(column)
        matches=[i+1 for i,row in enumerate(mapping_rows) if any(str(cell).strip().casefold() in {column.casefold(),base.casefold()} for cell in row)]
        records.append(dict(signal=column,header_unit=unit,mapping_candidate_rows=';'.join(map(str,matches)),review_status='manual_review_required' if matches else 'no_exact_mapping_match'))
    return records


def voltage_audit(frame):
    """Find candidate voltage channels without assuming line-to-line equivalence."""
    names=[c for c in frame if 'voltage' in base_unit(c)[0].lower() and base_unit(c)[1].lower()=='v' and ',' not in base_unit(c)[0]]
    primary=exact_signal(frame,'Grid voltage',{'v'})
    candidates=[c for c in names if c!=primary and re.search(r'\b(?:l[123]|phase [123])\b',base_unit(c)[0],re.I)]
    if not primary or len(candidates)!=3: return pd.DataFrame(), {'status':'not_tested: unique grid voltage and three phase candidates required','candidates':names}
    phase=pd.concat([numeric(frame,c) for c in candidates],axis=1)
    mean=phase.mean(axis=1,skipna=False)
    v=numeric(frame,primary)
    ratio=v/mean.where(mean>0)
    output=pd.DataFrame({'ratio':ratio,'near_one':ratio.between(.97,1.03),'near_root_three':ratio.between(1.68,1.78),'near_700_volts':v.between(680,720),'ratio_available':ratio.notna()})
    return output, {'status':'provisional phase comparison; electrical convention requires review','primary':primary,'phases':candidates}


def energy_interval_residuals(frame):
    power=exact_signal(frame,'Power',{'kw'})
    energy=exact_signal(frame,'Energy Export',{'kwh'})
    if not power or not energy: return pd.DataFrame()
    output=pd.DataFrame({'power':numeric(frame,power),'reported_energy':numeric(frame,energy)})
    output['power_integrated_energy']=output.power/6
    output['energy_difference']=output.reported_energy-output.power_integrated_energy
    output['above_rated_interval_energy']=output.reported_energy>2050/6
    return output
