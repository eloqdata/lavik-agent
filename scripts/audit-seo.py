"""Check the actual exported HTML, canonical/language links, and discovery assets."""
from datetime import datetime
from email.utils import parsedate_to_datetime
import hashlib
import subprocess
import json
import pathlib
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urlparse

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "apps/web/out")
from seo_html import Page, semantic_digest

def target(url):
    path=urlparse(url).path
    return root / path.lstrip("/") / "index.html" if path.endswith("/") else root / path.lstrip("/")

errors=[]; checked=0; manifest={}
tree=ET.fromstring((root/"sitemap.xml").read_text()); ns={"s":"http://www.sitemaps.org/schemas/sitemap/0.9"}
urls=[n.text for n in tree.findall("s:url/s:loc",ns)]
if len(urls)!=len(set(urls)): errors.append("Duplicate sitemap URLs")
manual=json.loads((root/"manual-manifest.json").read_text())
version=manual["defaultVersion"]
origin="https://lavik.dev"
downloads=json.loads(pathlib.Path(f"content/docs/{version}/downloads.json").read_text())
archive_links={a["browser_download_url"] for a in downloads["assets"]}
for url in urls:
    file=target(url)
    if not file.is_file(): errors.append(f"Missing sitemap destination: {url}"); continue
    p=Page(); p.feed(file.read_text()); checked+=1
    manifest[url]=semantic_digest(p)
    if not p.meta.get("description"): errors.append(f"Missing description: {url}")
    if "noindex" in p.meta.get("robots",""): errors.append(f"Noindex URL in sitemap: {url}")
    if len(" ".join(p.visible).strip()) < 60: errors.append(f"Empty or incomplete page: {url}")
    if p.h1 != 1: errors.append(f"Expected one h1: {url} ({p.h1})")
    canonical=[a.get("href") for a in p.links if a.get("rel")=="canonical"]
    if canonical != [url]: errors.append(f"Canonical mismatch: {url}: {canonical}")
    alternate=[a for a in p.links if a.get("hreflang") in ("en","zh-CN")]
    parts=urlparse(url).path.split("/",2)
    if len(alternate)!=2 or any(a.get("href")!=f"{origin}/{a['hreflang']}/{parts[2]}" for a in alternate) or {a["hreflang"] for a in alternate}!={"en","zh-CN"}:
        errors.append(f"Wrong language pair: {url}")
    if parts[2]=="download/" and not archive_links.issubset(p.hrefs):
        errors.append(f"Missing release or checksum links: {url}")
    if parts[2] in (f"docs/{version}/","download/","releases/"+version.replace(".","-")+"/"):
        if manual["sourceCommit"] not in json.dumps(p.data) or version not in "".join(p.visible):
            errors.append(f"Release identity mismatch: {url}")
    for a in alternate:
        if not target(a["href"]).is_file(): errors.append(f"Broken language destination: {url} -> {a['href']}")
    if not p.data: errors.append(f"Missing JSON-LD: {url}")
    image=p.meta.get("og:image", "")
    if not image or not target(image).is_file(): errors.append(f"Missing social image: {url}")
    if p.meta.get("twitter:card")!="summary_large_image": errors.append(f"Missing X card: {url}")
    for link in p.hrefs:
        parsed=urlparse(link)
        if (not parsed.netloc or parsed.netloc=="lavik.dev") and parsed.path.startswith(("/en/","/zh-CN/")) and not target(link).exists(): errors.append(f"Broken internal link: {url} -> {link}")

# A sitemap-only audit cannot detect a whole missing release. Look back from
# exported routes, excluding explicit aliases and intentionally noindex topics.
listed={target(url) for url in urls}
redirects={}
for line in (root/"_redirects").read_text().splitlines():
    if not line.strip() or line.startswith("#"): continue
    src,dest,status=line.split()
    if status in {"301","302"}: redirects[src]=dest
for locale in ("en","zh-CN"):
    for file in (root/locale).rglob("index.html"):
        if file in listed: continue
        p=Page()
        p.feed(file.read_text())
        path="/"+file.parent.relative_to(root).as_posix()+"/"
        canonical=[a.get("href") for a in p.links if a.get("rel")=="canonical"]
        aliases={f"/{locale}/docs/":f"{origin}/{locale}/docs/{version}/",f"/{locale}/download/{version}/":f"{origin}/{locale}/download/"}
        historical=f"/{locale}/use-cases/datasets-beyond-memory/"
        if path==historical and redirects.get(path)==f"/{locale}/use-cases/large-application-caches/":
            aliases[path]=origin+redirects[path]
        if path in aliases:
            if canonical!=[aliases[path]] or canonical[0] not in urls:
                errors.append(f"Invalid alias: {path}")
        elif not (path.startswith(f"/{locale}/blog/topic/") and "noindex" in p.meta.get("robots","")):
            errors.append(f"Exported page missing from sitemap: {path}")
for file in ("llms.txt","en/feed.xml","zh-CN/feed.xml","campaign-links.json"):
    if not (root/file).is_file(): errors.append(f"Missing discovery asset: {file}")
for locale in ("en","zh-CN"):
    if redirects.get(f"/{locale}/docs/")!=f"/{locale}/docs/{version}/":
        errors.append(f"Wrong docs redirect for {locale}")
    feed=ET.fromstring((root/locale/"feed.xml").read_text())
    dates={item.findtext("link"):item.findtext("pubDate") for item in feed.findall("channel/item")}
    for release in manual["versions"]:
        snapshot=pathlib.Path("content/downloads/0.1.0.json" if "beta" in release else f"content/docs/{release}/downloads.json")
        published=json.loads(snapshot.read_text())["published_at"]
        link=f"{origin}/{locale}/releases/{release.replace('.', '-')}/"
        if not dates.get(link) or parsedate_to_datetime(dates[link])!=datetime.fromisoformat(published.replace("Z","+00:00")):
            errors.append(f"Missing or incorrect feed date: {link}")
    llms=(root/"llms.txt").read_text()
    if f"Current release: v{version}." not in llms or f"{origin}/{locale}/docs/{version}/" not in llms:
        errors.append(f"Incorrect llms.txt release for {locale}")
if errors:
    unique=sorted(set(errors)); print("\n".join(unique[:40])); print(f"SEO audit failed: {len(unique)} issues across {checked} pages"); raise SystemExit(1)
print(f"SEO audit passed: {checked} sitemap pages, metadata, canonical/language links, JSON-LD, social previews, internal links, and discovery assets.")

revision=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
(root/"discovery-manifest.json").write_text(json.dumps({"revision":revision,"pages":manifest},indent=2)+"\n")
