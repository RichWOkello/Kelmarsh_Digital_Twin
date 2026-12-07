"""Record the reviewed historical release with a local browser and actual measurements."""
import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright
from source.acquisition import ROOT


def record(url, output):
    """Capture the farm, an asset, a measured warning case and the evaluation view."""
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as browser:
        instance = browser.chromium.launch(headless=True)
        context = instance.new_context(
            viewport={'width': 1440, 'height': 960},
            record_video_dir=str(output),
            record_video_size={'width': 1440, 'height': 960},
        )
        page = context.new_page()
        try:
            page.goto(url, wait_until='domcontentloaded')
            status = page.request.get(url + '/api/status').json()
            if not status.get('ready'):
                raise RuntimeError('No reviewed real-data release; recording not accepted')
            page.locator('#blocker').wait_for(state='hidden', timeout=30000)
            page.locator('#viewport > canvas').wait_for(state='visible')
            page.wait_for_function("document.querySelector('#viewport').getAttribute('aria-busy') === 'false'")
            page.wait_for_function("document.querySelector('#farmPower').textContent !== 'Not yet measured'")
            page.screenshot(path=str(output / 'farm_overview.png'))
            page.locator('#tourView').click()
            page.wait_for_timeout(3500)
            page.locator('#overviewView').click()
            page.locator('#turbineButtons button').nth(2).click()
            page.locator('#focusView').click()
            page.wait_for_timeout(1600)
            page.screenshot(path=str(output / 'asset_inspection.png'))
            page.locator('#loadCases').click()
            alarm = page.locator('.case').first.get_by_text('First matched alarm')
            if alarm.count():
                alarm.click()
                page.wait_for_function("document.querySelector('#viewport').getAttribute('aria-busy') === 'false'")
                page.wait_for_timeout(1400)
                page.screenshot(path=str(output / 'recorded_warning.png'))
            page.locator('#surfaceButton').click()
            page.locator('#surfacePlot').scroll_into_view_if_needed()
            page.wait_for_timeout(2200)
            page.locator('#resultsButton').click()
            page.locator('#evaluation').wait_for(state='visible')
            page.wait_for_timeout(2000)
        finally:
            context.close()
            instance.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:8001')
    parser.add_argument('--output', type=Path, default=ROOT / 'reports/screen_recording')
    arguments = parser.parse_args()
    record(arguments.url.rstrip('/'), arguments.output)
    print('Recording and screenshots saved to', arguments.output)


if __name__ == '__main__':
    main()
