"""Responsive section smoke test on Chromium with disposable feed fixtures."""
import json, pathlib, re, os
from playwright.sync_api import sync_playwright
root=pathlib.Path(__file__).resolve().parents[1]
section=re.search(r'<section class="container im-fmp-media".*?</section>',(root/'index.html').read_text(),re.S).group()
css=(root/'fmp-media.css').read_text();js=(root/'fmp-media.js').read_text()
body='<meta name="viewport" content="width=device-width,initial-scale=1"><style>*,*::before,*::after{box-sizing:border-box}body{margin:0;font:16px system-ui}.container{width:calc(100% - 32px);margin:auto}'+css+'</style>'+section
fixture={'items':[{'approved':True,'caption':'A fixture publication with a deliberately long headline <img src=x onerror=alert(1)> to test portrait wrapping and text-only rendering.','date':'2026-11-01T12:00:00Z','url':'https://www.facebook.com/example/posts/1'},{'approved':False,'caption':'Unapproved','date':'2026-11-01T12:00:00Z','url':'https://www.facebook.com/example/posts/2'},{'approved':True,'caption':'Invalid date','date':'2026-02-30','url':'https://www.facebook.com/example/posts/3'}]}
with sync_playwright() as p:
    args={'headless':True};executable=os.environ.get('CHROMIUM_EXECUTABLE')
    if executable: args['executable_path']=executable
    browser=p.chromium.launch(**args)
    try:
        for width,height in [(360,800),(412,915),(1366,768)]:
            page=browser.new_page(viewport={'width':width,'height':height},is_mobile=width<500,has_touch=width<500)
            page.route('https://raw.githubusercontent.com/**',lambda route:route.fulfill(status=200,content_type='application/json',headers={'access-control-allow-origin':'*'},body=json.dumps(fixture)))
            page.set_content(body);page.add_script_tag(content=js)
            page.locator('.im-fmp-card').first.wait_for()
            assert page.locator('.im-fmp-card').count()==1
            assert page.locator('.im-fmp-card a').get_attribute('href')==fixture['items'][0]['url']
            assert page.locator('.im-fmp-card h3').inner_text()==fixture['items'][0]['caption']
            assert page.locator('.im-fmp-card img').count()==0
            assert set(page.locator('.im-fmp-card a').get_attribute('rel').split())=={'noopener','noreferrer'}
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'),width
            assert page.locator('.im-fmp-card a').bounding_box()['height']>=44
            print(f'FMP portrait/desktop fixture: {width}x{height} passed')
            page.close()
    finally: browser.close()
