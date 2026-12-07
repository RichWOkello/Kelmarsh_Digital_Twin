# Reviewed reversed event interval

The original diagnostic record and summary are included without modification. Across fifty-four event sources, there are 504,180 entries and one rejected interval. The entry describes a manual on-site stop classified as scheduled maintenance. The recorded timestamps differ by thirty-six minutes and forty-nine seconds in reverse order. The negative duration field is not used to infer the true duration.

The new exception requires the exact archive member, turbine, source data row, recorded timestamp strings, duration, event code, status, description and recorded categories. It does not generally swap reversed timestamps. The matching record is retained with the category unknown and a labelled exclusion interval between the two recorded times. With the existing interval-end convention, the five ten-minute measurement timestamps from 13:10 through 13:50 on 10 October 2016 overlap the exclusion. A higher-priority stop or fault event may still supply a different non-normal label for these measurements. The existing retrospective maintenance fitting buffer is also preserved for the reviewed record. The record is not counted as a confirmed fault. The true maintenance duration and cause cannot be established from the provided record.

The full automated software suite was executed in this environment. Full historical readiness and real-data training remain written but not executed here. After extracting this patch into the existing project, run the following commands from the activated environment in PowerShell or Git Bash:

```
python -m pytest -q
python -m scripts.check_training_readiness
```

If either fails, retain the complete traceback. If readiness succeeds, retain `reports/training_readiness.csv` for review. No changes to the chronological split or original measurements were made.
