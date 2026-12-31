"""Issue 14: one fixed campaign, ten launches per condition, no retries."""
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from run_group_browser import async_playwright, fixtures, trial, summary


async def run():
    failures=0
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(channel='chrome',args=['--mute-audio'])
        print('Chrome',browser.version,flush=True)
        with TemporaryDirectory() as tmp:
            files,song=fixtures(Path(tmp),'m4a')
            for loaded in (False,True):
                condition='loaded' if loaded else 'isolated'
                measured=[]
                for attempt in range(1,11):
                    evidence=[]
                    result='failed'
                    try:
                        rows,spread=await trial(browser,files,song,'m4a',8,False,
                                                loaded=loaded,evidence=evidence)
                        measured.append((rows,spread))
                        result='pass' if max(spread)<=50 else 'over limit'
                    except Exception as error:
                        result=type(error).__name__
                    failures+=int(result!='pass')
                    print('ATTEMPT',condition,attempt,result,flush=True)
                    print('CLOCK',json.dumps(evidence),flush=True)
                rows=[r for group,_ in measured for r in group]
                print('SUMMARY',condition,len(measured),'measured, max/median/p95 ms')
                if rows:
                    for i,label in enumerate(['schedule','T','1s','2s','3s']):
                        print('spread',label,summary([s[i] for _,s in measured]))
                        print('absolute',label,summary([abs(r[i]) for r in rows]))
                    for i,label in [(5,'RTT'),(6,'uncertainty'),(8,'mapping'),(9,'poll p95'),(10,'peak jitter')]:
                        print(label,summary([r[i] for r in rows]))
                    print('drift',summary([abs(r[4]-r[1]) for r in rows]))
                    output=[abs(r[11]) for r in rows if r[11] is not None]
                    print('output timestamp',len(output),summary(output) if output else 'missing',flush=True)
        await browser.close()
    print('unsuccessful',failures,'of 20')
    assert failures==0


if __name__=='__main__':
    asyncio.run(run())
