"""Build the static site into ./site/.

What it does, in plain words:
1. Copies the hand-written home page, stylesheet and icon from ./src/.
2. Reads the 25 old blog posts in ./legacy/content/post/ and writes each one
   to the SAME web address it had on the old Hugo site (/YYYY/MM/slug/),
   so old links keep working.
3. Writes an archive list (/archive/), an RSS feed (/index.xml),
   a sitemap, a 404 page, and the Netlify redirect rules.
4. Copies the old images and chart libraries the posts need.

Run:  python3 build.py      (needs: pip install markdown pyyaml)
Netlify does NOT run this. The finished ./site/ folder is committed.
"""
import html
import re
import shutil
from datetime import date
from email.utils import format_datetime
from datetime import datetime, timezone
from pathlib import Path

import markdown
import yaml
from urllib.parse import unquote

ROOT = Path(__file__).parent
SRC = ROOT / "src"
LEGACY = ROOT / "legacy"
POSTS = LEGACY / "content" / "post"
OUT = ROOT / "site"
BASE = "https://michael-morris.us"
HIDDEN_CATEGORIES = {"NFL", "Seahawks"}
# Michael, 2026-12-03: take every old post off the site, keep the source in legacy/.
# Set True to publish the non-football posts again (with /archive/ and /index.xml).
PUBLISH_POSTS = False


def read_post(path: Path):
    text = path.read_text(encoding="utf-8")
    _, front, body = text.split("---", 2)
    meta = yaml.safe_load(front)
    if path.suffix == ".md":
        body = markdown.markdown(body, extensions=["extra"])
    d = meta["date"]
    d = d if isinstance(d, date) else date.fromisoformat(str(d)[:10])
    slug = str(meta.get("slug") or path.stem).lower()
    url = f"/{d.year}/{d.month:02d}/{slug}/"
    cats = meta.get("categories") or []
    if isinstance(cats, str):
        cats = [cats]
    cats = ["Apocalypse" if c == "Apolcalypse" else c for c in cats]
    return {"title": meta["title"], "date": d, "url": url, "cats": cats, "body": body.strip()}


def head(title, description, canonical, extra=""):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(description)}">
<link rel="canonical" href="{BASE}{canonical}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/style.css">{extra}
</head>
<body>
<main class="wrap">
<nav class="topbar"><a href="/">Michael Morris</a></nav>
"""


FOOT = """<footer class="site-footer"><a href="/">Home</a></footer>
</main>
</body>
</html>
"""


def nice(d: date):
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def write(rel: str, content: str):
    p = OUT / rel.lstrip("/")
    if rel.endswith("/"):
        p = p / "index.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()

    # 1. Hand-written pages and assets
    for f in SRC.iterdir():
        shutil.copy2(f, OUT / f.name)

    # 2. Posts
    files = sorted(list(POSTS.glob("*.html")) + list(POSTS.glob("*/*.html")) + list(POSTS.glob("*/*.md")))
    all_posts = sorted((read_post(f) for f in files), key=lambda p: p["date"], reverse=True)
    assert len({p["url"] for p in all_posts}) == len(all_posts), "duplicate post URLs"
    # Unpublished posts stay in legacy/. Their old URLs 301 to the home page.
    if PUBLISH_POSTS:
        hidden = [p for p in all_posts if set(p["cats"]) & HIDDEN_CATEGORIES]
    else:
        hidden = list(all_posts)
    posts = [p for p in all_posts if p not in hidden]
    gone_to = "/archive/" if PUBLISH_POSTS else "/"

    # 4. Copy only the images, figures and widget libraries the published posts use
    for p in posts:
        for ref in re.findall(r'"(/(?:img|post|rmarkdown-libs)/[^"]+)"', p["body"]):
            ref = unquote(ref)
            if ref.startswith("/rmarkdown-libs/"):
                ref = "/".join(ref.split("/")[:3])  # whole library folder
            src = LEGACY / "static" / ref.lstrip("/")
            dst = OUT / ref.lstrip("/")
            if src.is_dir():
                shutil.copytree(src, dst, dirs_exist_ok=True)
            elif src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            else:
                raise SystemExit(f"missing asset {ref} in {p['url']}")

    for p in posts:
        cats = " · ".join(p["cats"])
        extra = '\n<script src="/rmarkdown-libs/jquery/jquery.min.js"></script>' if "/rmarkdown-libs/" in p["body"] else ""
        page = head(f"{p['title']} · Michael Morris", p["title"], p["url"], extra)
        page += f"""<article>
<header class="post-head">
<h1>{html.escape(p['title'])}</h1>
<div class="post-meta"><time datetime="{p['date'].isoformat()}">{nice(p['date'])}</time>{' · ' + html.escape(cats) if cats else ''}</div>
</header>
<p class="archive-note">From the archive. I wrote this in {p['date'].year}, and I have not updated it since.</p>
<div class="prose">
{p['body']}
</div>
</article>
"""
        write(p["url"], page + FOOT)

    if PUBLISH_POSTS:
        write_archive_and_feed(posts)

    # 3c. Sitemap
    urls = ["/"] + (["/archive/"] + [p["url"] for p in posts] if PUBLISH_POSTS else [])
    write("/sitemap.xml", '<?xml version="1.0" encoding="utf-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"<url><loc>{BASE}{u}</loc></url>\n" for u in urls) + "</urlset>\n")

    # 3d. 404 page
    nf = head("Not found · Michael Morris", "Page not found.", "/404.html")
    nf += '<h1 class="page-title">Page not found</h1>\n<p class="lede">That page does not exist. Go to the <a href="/">home page</a>.</p>\n'
    write("/404.html", nf + FOOT)

    # 3e. Redirects (Netlify reads site/_redirects)
    rules = (ROOT / "redirects.txt").read_text(encoding="utf-8").replace("TARGET", gone_to)
    if not PUBLISH_POSTS:
        rules += "\n# Old archive and feed: not published.\n/archive   /   301\n/archive/*   /   301\n/index.xml   /   301\n"
    rules += "\n# Old posts: kept in legacy/, not published.\n"
    rules += "".join(f"{p['url']}   {gone_to}   301\n" for p in hidden)
    (OUT / "_redirects").write_text(rules, encoding="utf-8")

    print(f"Built {len(posts)} posts into {OUT}; {len(hidden)} old posts redirected to {gone_to}")


def write_archive_and_feed(posts):
    # 3a. Archive list
    lst = head("Archive · Michael Morris", "A few posts by Michael Morris from 2020 and 2021.", "/archive/")
    lst += '<h1 class="page-title">Archive</h1>\n<p class="lede">A few posts from 2020 and 2021. I have not updated them since.</p>\n'
    year = None
    for p in posts:
        if p["date"].year != year:
            if year is not None:
                lst += "</ul>\n"
            year = p["date"].year
            lst += f'<h2 class="year">{year}</h2>\n<ul class="post-list">\n'
        lst += f'<li><time datetime="{p["date"].isoformat()}">{p["date"].strftime("%b %d")}</time><a href="{p["url"]}">{html.escape(p["title"])}</a></li>\n'
    lst += "</ul>\n"
    write("/archive/", lst + FOOT)

    # 3b. RSS feed at the old address
    items = ""
    for p in posts:
        dt = datetime(p["date"].year, p["date"].month, p["date"].day, tzinfo=timezone.utc)
        items += f"""<item><title>{html.escape(p['title'])}</title><link>{BASE}{p['url']}</link><guid>{BASE}{p['url']}</guid><pubDate>{format_datetime(dt)}</pubDate></item>\n"""
    write("/index.xml", f"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel>
<title>Michael Morris</title><link>{BASE}/</link><description>Writing archive of Michael Morris</description><language>en-us</language>
{items}</channel></rss>
""")


if __name__ == "__main__":
    main()
