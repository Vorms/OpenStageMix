"""Sample Chromium CPU and aggregate working set during 16-track playback.

Requires Playwright and, for per-process RSS, the optional PC tool psutil.
Uses no instrumentation inside the audio callback. Run one browser at a
time for comparative measurements. CPU is a percentage of one logical CPU.
"""
import argparse
import time

import psutil
from playwright.sync_api import expect, sync_playwright


def measure(session):
    processes = session.send('SystemInfo.getProcessInfo')['processInfo']
    rss = 0
    for process in processes:
        try:
            rss += psutil.Process(process['id']).memory_info().rss
        except psutil.NoSuchProcess:
            pass
    return sum(proc['cpuTime'] for proc in processes), rss / 1048576


def run(browser, args, fmt):
    page = browser.new_page()
    page.goto(f'{args.url}?dsp=1&debug=1&test={fmt}&parallel=8&buffer=auto')
    start = page.locator('#start')
    expect(start).to_have_attribute('data-state', 'ready', timeout=60000)
    page.locator('#duration').select_option('120')
    expect(start).to_have_attribute('data-state', 'ready', timeout=60000)
    if args.tempo != 100 or args.pitch:
        page.locator('#rehearsal-panel summary').click()
        page.locator('#tempo-percent').select_option(str(args.tempo))
        page.locator('#pitch-steps').select_option(str(args.pitch))
        page.locator('#rehearsal-panel summary').click()
    expect(page.locator('#progress')).to_have_attribute('max', '600')
    session = browser.new_browser_cdp_session()
    initial_cpu, peak = measure(session)
    origin = time.monotonic()
    last_time, last_cpu, cpu_peak = origin, initial_cpu, 0
    start.click()
    expect(start).to_have_attribute('data-state', 'playing', timeout=30000)
    for index in range(int(60000 / args.tempo) + 60):
        page.wait_for_timeout(1000)
        cpu, rss = measure(session)
        now = time.monotonic()
        cpu_peak = max(cpu_peak, 100 * (cpu - last_cpu) / (now - last_time))
        last_cpu, last_time = cpu, now
        peak = max(peak, rss)
        status = page.locator('#status').inner_text()
        if index % 60 == 0:
            print(fmt, index, status, flush=True)
        if 'ended' in status:
            break
    elapsed = time.monotonic() - origin
    diagnostic = page.locator('#diagnostic-status')
    print(browser.version, fmt, args.tempo, args.pitch,
          f'{elapsed:.2f} s, CPU {100*(cpu-initial_cpu)/elapsed:.2f}%, '
          f'peak CPU ~1 s {cpu_peak:.2f}%, sampled peak {peak:.1f} MiB', diagnostic.text_content())
    expect(start).to_have_attribute('data-state', 'ended')
    expect(diagnostic).to_contain_text('120 blocks complete')
    expect(diagnostic).to_contain_text('underruns 0')
    page.wait_for_timeout(2500)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', required=True, help='Local blocks.html without query')
    parser.add_argument('--tempo', type=int, default=100, choices=range(50, 126, 5))
    parser.add_argument('--pitch', type=int, default=0, choices=range(-6, 7))
    arguments = parser.parse_args()
    with sync_playwright() as pw:
        for encoding in ('m4a', 'wav'):
            instance = pw.chromium.launch(channel='chrome')
            try:
                run(instance, arguments, encoding)
            finally:
                instance.close()
