"""Capture real browser views from the locally trained release, without artificial measurements."""
import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    """Use installed Chrome and write local evidence for visual acceptance."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:8007')
    arguments = parser.parse_args()
    output = Path('reports/reference_rendering')
    output.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        page = browser.new_page(viewport={'width': 1536, 'height': 960}, device_scale_factor=1)
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('console', lambda message: errors.append(message.text) if message.type == 'error' else None)
        try:
            page.goto(arguments.url, wait_until='domcontentloaded', timeout=60000)
            page.locator('#viewport > canvas.scene-renderer').wait_for(state='visible', timeout=60000)
            page.locator('#viewTools').wait_for(state='visible', timeout=60000)
            page.wait_for_function("document.querySelector('#farmClock').textContent.includes(':')")
            if page.locator('#play').inner_text() == 'Pause':
                page.locator('#play').click()
            if page.locator('#solarMode').inner_text() == 'Live sun':
                page.locator('#solarMode').click()
            # Fixed historical times are used solely to compare sun and night views.
            # The stored measurements, where available, are those of the selected interval.
            for name, stamp, phase in [('daylight', '2023-06-21T12:00', 'day'),
                                        ('night', '2023-12-21T00:00', 'night')]:
                date = page.locator('#jumpDate')
                date.fill(stamp)
                date.dispatch_event('change')
                page.wait_for_function("""([phase,stamp]) => document.querySelector('#viewport').dataset.solarPhase===phase && document.querySelector('#sceneTime').textContent.includes(stamp.replace('T',' '))""",
                                       arg=[phase, stamp], timeout=60000)
                page.locator('#overviewView').click()
                page.wait_for_timeout(1500)
                page.locator('#farmWorkspace').screenshot(path=str(output / f'{name}_overview.png'), timeout=30000)
                page.locator('#groundView').click()
                page.wait_for_timeout(1500)
                page.locator('#farmWorkspace').screenshot(path=str(output / f'{name}_ground.png'), timeout=30000)
            if page.locator('#solarMode').inner_text() == 'Replay sun':
                page.locator('#solarMode').click()
            print('Four actual local browser screenshots written to', output)
        finally:
            (output / 'browser_errors.txt').write_text('\n'.join(errors) if errors else 'No browser error messages captured. This is not a visual quality certification.', encoding='utf-8')
            browser.close()


if __name__ == '__main__':
    main()
