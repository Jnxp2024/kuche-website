"""List every translatable string in index.html (text, alt/aria, meta, catalog, script UI)."""
import re,json,sys,html
from html.parser import HTMLParser
src=open("index.html",encoding="utf-8").read()
JS_UI=['Hi Küche, I would like to know more about ','United Arab Emirates','Pack size','Made in','Photo ','Trade pack','Flavours','Flavour']
class P(HTMLParser):
    def __init__(s):
        super().__init__(convert_charrefs=True); s.skip=0; s.out=[]; s.cat=None; s.tag=None
    def handle_starttag(s,t,a):
        a=dict(a)
        if t in("script","style"):
            s.skip+=1; s.tag=(t,a)
        for k in("alt","aria-label","title","placeholder"):
            if a.get(k): s.out.append(a[k])
        if t=="meta" and a.get("content") and (a.get("name") in("description","twitter:title","twitter:description") or a.get("property") in("og:title","og:description")):
            s.out.append(a["content"])
    def handle_endtag(s,t):
        if t in("script","style"): s.skip-=1
    def handle_data(s,d):
        if s.skip:
            if s.tag and s.tag[1].get("id")=="catalog": s.cat=d
            return
        d=" ".join(d.split())
        if d: s.out.append(d)
p=P(); p.feed(src)
def walk(o):
    if isinstance(o,str): yield o
    elif isinstance(o,list):
        for x in o: yield from walk(x)
    elif isinstance(o,dict):
        for k,v in o.items():
            if k not in("id","photos","swatch"): yield from walk(v)
strings=p.out+list(walk(json.loads(p.cat)))+JS_UI
seen=[]; 
for s in strings:
    if s not in seen and re.search(r"[A-Za-z]{2}",s): seen.append(s)
if __name__=="__main__":
    json.dump(seen,sys.stdout,ensure_ascii=False,indent=0)
