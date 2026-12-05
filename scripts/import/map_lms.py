# For each oshascorm.org product: find its "less than 10 seats" hazwoper-osha.com link,
# open that course page, and read the LMS course record (id, sku, ...).
import json, re, sys, urllib.request, concurrent.futures as cf
OSHA = sys.argv[1]  # dir with products-1.json; writes lms-map.json there
UA = {'User-Agent': 'curl/8.4', 'Accept': 'text/html'}
import subprocess
def get(url):
    r = subprocess.run(['curl','-sL','-m','40','-A','curl/8.4','-w','\n__FINAL__%{url_effective}',url], capture_output=True)
    body, _, final = r.stdout.decode('utf-8','ignore').rpartition('\n__FINAL__')
    return final, body
def course_json(page):
    i = page.find('"wp_course_id"')
    if i < 0: return None
    st = page.rfind('{"id"', 0, i)
    end = page.find('};', i)
    try: return json.loads(page[st:end+1])
    except Exception: return None
def one(p):
    out = {'handle': p['handle'], 'title': p['title'], 'sku': p['variants'][0]['sku']}
    try:
        sp = open(OSHA + '/prod/' + p['handle'] + '.html', encoding='utf-8', errors='ignore').read()
        m = re.search(r'https?://(?:www\.)?hazwoper-osha\.com/([^"\'\s<>]+)', sp)
        out['hz_link'] = m.group(0) if m else None
        if m:
            final, hp = get(m.group(0))
            out['hz_final'] = final
            c = course_json(hp)
            if c:
                out['lms'] = {k: c.get(k) for k in ('id','name','sku','price','hours','course_type','package_type','package_file','is_active','online_demand_price','course_ceu','cfr_citation')}
    except Exception as e:
        out['error'] = repr(e)
    return out
P = json.load(open(OSHA + '/products-1.json'))['products']
with cf.ThreadPoolExecutor(4) as ex:
    res = list(ex.map(one, P))
json.dump(res, open(OSHA + '/lms-map.json', 'w'), indent=1)
ok = [r for r in res if r.get('lms')]
print('products', len(res), 'with lms record', len(ok), 'sku match', sum(1 for r in ok if (r['lms']['sku'] or '').strip().upper() == (r['sku'] or '').strip().upper()))
