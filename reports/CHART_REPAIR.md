# Chart panel repair

Stop the running application server. Extract this archive into the existing project folder and allow replacement of the interface files. Do not delete the trained release or the installed terrain overlay. Start the application with `python -m uvicorn app:app --port 8003` or use a free port. Refresh the browser with Control, Shift and R. Verify Visual build 3 near the farm heading.

Open the signal history panel. The chart should remain inside its own card. Change the selected measurement, then return to electrical power. With historical replay paused, select Generate surface. The power surface depends on the selected interval having complete reference conditions and supported model predictions. Select a different interval if the application reports that no supported surface is available. No training is required.

Browser regression check (artificial test responses only): install Playwright and Plotly using `python -m pip install playwright plotly`, then run `python -m playwright install chromium` and `python scripts/check_chart_layout.py`. This checks chart containment and status transitions, not the live farm rendering. The external plotting library version used by the application differs from the locally bundled test version. The actual terrain appearance has not been verified in this correction.
