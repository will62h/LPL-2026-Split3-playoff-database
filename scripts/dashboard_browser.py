"""Optional end-to-end smoke test. Run with Playwright and Chrome installed."""
import argparse
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]


def check(page,url,captures):
    errors=[]
    page.on('pageerror',lambda exc:errors.append(str(exc)))
    page.set_default_timeout(18000)
    page.goto(url)
    def wait(heading):
        page.locator('.hero h1').get_by_text(heading,exact=True).or_(page.get_by_role(
            'heading',name=heading,exact=True)).first.wait_for()
        page.wait_for_timeout(750)
        assert not page.locator('[data-testid=stException]').count()
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    def picture(name):
        if captures:
            page.wait_for_timeout(900)
            height={1:834,2:890,5:1070,6:550}.get(i,980)
            page.screenshot(clip=dict(x=0,y=0,width=1440,height=height),path=str(captures/(name+'.png')))
    def download(text,suffix):
        with page.expect_download() as get:
            page.get_by_role('button',name=text,exact=True).click()
        f=get.value
        b=f.path().read_bytes()
        assert f.suggested_filename.endswith(suffix) and len(b)>30
        return b
    def nav(n):
        page.locator('[data-testid=stSidebar] [role=radiogroup] label').nth(n).click()
    def language():
        page.get_by_text('EN / 中文',exact=True).click()
    def top():
        page.locator('[data-testid=stMain]').evaluate('(e)=>e.scrollTop=0')
    cn=['中路赛场全景','英雄优先级','全局 BP 回放','中单对位','中野组合','选手比较','Knight　/　BLG']
    en=['The playoff mid lane','Champion priority','Draft explorer','Mid matchups','Mid + jungle','Player comparison','Knight　/　BLG']
    for english,titles in enumerate([cn,en]):
        if english:
            nav(0)
            wait(cn[0])
            language()
        for i,title in enumerate(titles):
            if i:
                nav(i)
            wait(title)
            top()
            if i!=2:
                page.locator('.js-plotly-plot').first.wait_for()
            if english and i in (0,1,2,5,6):
                picture(('EN' if english else 'CN')+str(i))
            print('page',english,i,flush=True)
            if i==0 and (ROOT/'reports/phase25/Meta_EN.pdf').is_file():
                button='Download English PDF' if english else '下载中文版 PDF'
                assert download(button,'_EN.pdf' if english else '_CN.pdf').startswith(b'%PDF')
            if i==2:
                slider=page.get_by_role('slider')
                slider.press('End')
                page.get_by_text('#20',exact=False).first.wait_for()
                page.wait_for_timeout(700)
                csv=download('Export table · CSV' if english else '导出当前表格 · CSV','.csv')
                assert csv.startswith(b'\xef\xbb\xbf') and len(csv.splitlines())==21
                top()
            if i==4:
                page.locator('[data-testid=stSelectbox] input').filter(visible=True).first.wait_for()
                mode=page.locator('[data-testid=stMain] [data-testid=stSelectbox]').first
                mode.click()
                page.get_by_role('option',name='Functional pairs' if english else '功能组合').click()
                page.get_by_text('Event-wide.' if english else '全赛事口径',exact=False).first.wait_for()
    page.set_viewport_size({'width':390,'height':844})
    page.reload()
    wait(cn[0])
    pass
    language()
    wait(en[0])
    page.locator('[data-testid=stExpandSidebarButton] button,button[data-testid=stExpandSidebarButton]').first.click()
    nav(2)
    wait(en[2])
    assert not errors,errors
    print('Desktop 14/14, mobile navigation, language toggle, slider, functional groups and bilingual CSV downloads passed')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--python',default=sys.executable)
    parser.add_argument('--captures',type=Path)
    args=parser.parse_args()
    if args.captures:
        args.captures.mkdir(parents=True,exist_ok=True)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}'
    server=subprocess.Popen([args.python,'-m','streamlit','run','app.py','--server.headless=true',
        '--server.fileWatcherType=none','--server.address=127.0.0.1',f'--server.port={port}'],cwd=ROOT)
    try:
        for _ in range(60):
            try:
                with urlopen(url+'/_stcore/health',timeout=1) as resp:
                    if resp.status==200:
                        break
            except OSError:
                time.sleep(.3)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            try:
                check(browser.new_page(viewport={'width':1440,'height':1100}),url,args.captures)
            finally:
                browser.close()
    finally:
        server.terminate()
        server.wait(timeout=15)


if __name__=='__main__':
    main()
