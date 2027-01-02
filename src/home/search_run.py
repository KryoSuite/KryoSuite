# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# search_run.py - the web search of this PC (SearXNG, github.com/searxng/searxng, AGPL-3.0, used unchanged) for every PC.
# Started by lookup.py when somebody searches; answers on 127.0.0.1 only. The search pages see the search words, nothing else.
# <python> -I search_run.py <program folder> <own folder> <port>
import json, os, secrets, sys

KEEP = ["500px", "arch linux wiki", "arxiv", "bandcamp", "bing", "bing images", "bing news", "bing videos", "chefkoch", "currency", "docker hub", "europepmc", "duckduckgo", "duckduckgo images", "duckduckgo videos", "duckduckgo news", "etymonline", "1x", "genius", "gentoo", "github", "google news", "google videos", "google cse", "google cse images", "google scholar", "hoogle", "lemmy communities", "lemmy users", "lemmy posts", "lemmy comments", "lingva", "mastodon users", "mastodon hashtags", "mdn", "mixcloud", "mankier", "openairedatasets", "openairepublications", "pdbe", "pexels", "photon", "picjumbo", "pinterest", "pubmed", "pypi", "radio browser", "reuters", "sepiasearch", "shopify stock", "soundcloud", "stackoverflow", "stocksnap", "askubuntu", "superuser", "semantic scholar", "unsplash", "yahoo", "youtube", "dailymotion", "vimeo", "wikinews", "wiktionary", "wikicommons.images", "wikicommons.videos", "wikicommons.audio", "wikicommons.files", "dictzone", "mymemory translated", "wordnik", "tootfinder", "wttr.in", "brave.images", "brave.videos", "brave.news", "brave"]


def settings(own, port):
    """Written once; the key is this PC's own."""
    p = os.path.join(own, "settings.yml")
    key = os.path.join(own, "key.txt")
    os.makedirs(os.path.join(own, "static"), exist_ok=True)      # its own web page is not used, so its pictures aren't fetched
    if not os.path.exists(key):
        with open(key, "w") as f:
            f.write(secrets.token_hex(32))
    with open(key) as f:
        k = f.read().strip()
    with open(p, "w", encoding="utf-8") as f:       # JSON is YAML, too
        json.dump({"use_default_settings": {"engines": {"keep_only": KEEP}}, "general": {"instance_name": "KryoSuite search", "enable_metrics": False, "debug": False},
                   "server": {"bind_address": "127.0.0.1", "port": port, "limiter": False, "image_proxy": False, "public_instance": False, "secret_key": k},
                   "search": {"safe_search": 0, "formats": ["html", "json"]}, "outgoing": {"request_timeout": 6.0},
                   "engines": [{"name": n, "disabled": False} for n in ("yahoo", "bing")],      # two more general ones: when one page wants a break, others still answer
                   "ui": {"static_path": os.path.join(own, "static")}}, f, indent=1)
    return p


if __name__ == "__main__":
    if sys.stdout is None or sys.stderr is None:      # no window to write to
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    program, own, port = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3])
    os.environ["SEARXNG_SETTINGS_PATH"] = settings(own, port)
    import certifi, shutil      # the web library can't open its list of certificates in a folder with umlauts or other letters: it gets a copy with a plain name right here
    shutil.copyfile(certifi.where(), os.path.join(own, "cacert.pem"))
    os.chdir(own)
    certifi.where = lambda: "cacert.pem"
    sys.path.insert(0, program)
    sys.modules.setdefault("pwd", type(sys)("pwd"))      # Windows has none; it is only wanted for a message about a database that isn't used
    from searx.webapp import app
    if len(sys.argv) > 4:       # test, without internet: it starts, and answers
        with app.test_client() as c:
            ok = c.get("/healthz").status_code == 200
        with open(sys.argv[4], "w") as f:
            f.write("ok" if ok else "")
        sys.exit(0 if ok else 1)
    app.run(host="127.0.0.1", port=port, threaded=True, debug=False, use_reloader=False)
