# personalwebsite

Michael Morris's personal site, https://michael-morris.us. Plain static HTML on Netlify.

- `src/` hand-written home page, stylesheet and icon. Edit the home page here.
- `legacy/` the old blogdown/Hugo source. The 25 old posts are read from here.
- `build.py` writes the finished site to `site/`. Run `pip install markdown pyyaml`, then `python3 build.py`.
- `site/` the finished site. It is committed. Netlify publishes it as is (see `netlify.toml`).
- `redirects.txt` becomes `site/_redirects` (301s for old list pages and stale URLs).

Old post URLs (/YYYY/MM/slug/) and the RSS feed (/index.xml) still work.
