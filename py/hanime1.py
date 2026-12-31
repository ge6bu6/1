import html as html_mod
import json
import re
import ssl
import urllib.parse
import urllib.request

try:
    from base.spider import BaseSpider
except Exception:
    class BaseSpider:
        pass

HOST = "https://www.hanime123.cc"
HOSTS = [
    "https://www.hanime123.cc",
    "https://hanime1.me",
    "https://hanimeone.me",
    "https://hanime1.com",
]
UA = "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Mobile Safari/537.36"
GENRES = ["裏番", "泡麵番", "新番預告", "Motion Anime", "3DCG", "2.5D", "2D動畫", "AI生成", "MMD", "Cosplay"]
SORTS = ["最新上傳", "最新上市", "本日排行", "本月排行", "他們在看"]


def _clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html_mod.unescape(text)).strip()


def _attr(tag, name):
    m = re.search(r"\b%s\s*=\s*[\"']([^\"']*)[\"']" % name, tag or "", re.I)
    return html_mod.unescape(m.group(1)).strip() if m else ""


class Spider(BaseSpider):
    def __init__(self):
        self.host = HOST
        self.ext = {}

    def getName(self):
        return "Hanime1"

    def getDependence(self):
        return []

    def init(self, extend=""):
        try:
            if isinstance(extend, str) and extend.strip().startswith("{"):
                self.ext = json.loads(extend) or {}
            elif isinstance(extend, dict):
                self.ext = extend
        except Exception:
            self.ext = {}
        return None

    def destroy(self):
        return None

    def _entry(self, host):
        return "/enter" if "hanime123.cc" in host else "/"

    def _fetch(self, path):
        last = ""
        hosts = [self.host] + [h for h in HOSTS if h != self.host]
        for host in hosts:
            url = host + path
            for _ in range(2):
                try:
                    req = urllib.request.Request(url, headers={
                        "User-Agent": UA,
                        "Referer": host + self._entry(host),
                        "Accept": "text/html,application/xhtml+xml",
                        "Accept-Language": "zh-TW,zh;q=0.9",
                    })
                    ctx = ssl._create_unverified_context()
                    with urllib.request.urlopen(req, timeout=25, context=ctx) as r:
                        data = r.read().decode("utf-8", "ignore")
                    if not data or len(data) < 800:
                        last = "empty response"
                        continue
                    if "Attention Required!" in data or "<title>Just a moment" in data:
                        last = "cloudflare blocked " + host
                        break
                    if "watch?v=" not in data and "video-item-container" not in data and "home-rows" not in data and "player" not in data:
                        last = "unexpected page " + host
                        continue
                    self.host = host
                    return data
                except Exception as e:
                    last = str(e)
        raise RuntimeError(last or "fetch failed")

    def _abs(self, url):
        url = html_mod.unescape((url or "").strip())
        if not url:
            return ""
        if url.startswith("//"):
            return "https:" + url
        return urllib.parse.urljoin(self.host + "/", url)

    def _card(self, block):
        m = re.search(r"watch\?(?:[^\"'<>]*&)?v=(\d+)", block)
        if not m:
            return None
        vid = m.group(1)
        name = ""
        for pat in (r"class=[\"'][^\"']*\btitle\b[^\"']*[\"'][^>]*>(.*?)</div>",
                    r"class=[\"'][^\"']*video-title[^\"']*[\"'][^>]*>(.*?)</h4>",
                    r"class=[\"'][^\"']*home-rows-videos-title[^\"']*[\"'][^>]*>(.*?)</div>"):
            mm = re.search(pat, block, re.S | re.I)
            if mm:
                name = _clean(mm.group(1))
                if name:
                    break
        img = ""
        for tag in re.findall(r"<img\b[^>]*>", block, re.I):
            src = _attr(tag, "src") or _attr(tag, "data-src")
            if src and "thumbnail" in src:
                img = src
                break
            if src and not img:
                img = src
        if not name:
            for tag in re.findall(r"<img\b[^>]*>", block, re.I):
                name = _attr(tag, "alt") or _attr(tag, "title")
                if name:
                    break
        dur_m = re.search(r"class=[\"'][^\"']*\bduration\b[^\"']*[\"'][^>]*>(.*?)</div>", block, re.S | re.I)
        duration = _clean(dur_m.group(1)) if dur_m else ""
        sub_m = re.search(r"class=[\"'][^\"']*(?:subtitle|video-meta-data)[^\"']*[\"'][^>]*>(.*?)</div>", block, re.S | re.I)
        subtitle = _clean(sub_m.group(1)) if sub_m else ""
        remarks = " ".join(x for x in [duration, subtitle] if x)
        return {
            "vod_id": vid,
            "vod_name": name or ("视频 " + vid),
            "vod_pic": self._abs(img),
            "vod_remarks": remarks[:80],
        }

    def _cards(self, page):
        out, seen = [], set()
        chunks = []
        for marker in ("horizontal-card", "video-item-container", "user-tab-item-wrapper", "home-rows-videos-div"):
            if marker in page:
                parts = re.split(r"(?=<div\b[^>]*class=[\"'][^\"']*%s)" % marker, page)
                chunks = [p for p in parts if marker in p[:300]]
                if chunks:
                    break
        if not chunks:
            chunks = re.split(r"(?=<a\b[^>]*href=[\"'][^\"']*watch\?v=\d+)", page)
        for block in chunks:
            card = self._card(block[:6000])
            if card and card["vod_id"] not in seen:
                seen.add(card["vod_id"])
                out.append(card)
        return out

    def _max_page(self, page, pg):
        m = re.search(r"id=[\"']skip-page-input[\"'][^>]*validateNumberInput\(this,\s*\d+,\s*(\d+)\)", page)
        if m:
            return max(pg, int(m.group(1)))
        pages = [int(x) for x in re.findall(r"class=[\"'][^\"']*page-link[^\"']*[\"'][^>]*href=[\"'][^\"']*[?&]page=(\d+)", page)]
        return max([pg] + pages)

    def _diag(self, msg):
        return [{"vod_id": "diag", "vod_name": "站点暂时无法访问: " + str(msg)[:60],
                 "vod_pic": "", "vod_remarks": "稍后重试"}]

    def _search_path(self, pg=1, query="", genre="", sort=""):
        params = []
        if pg and int(pg) > 1:
            params.append(("page", str(int(pg))))
        if query:
            params.append(("query", str(query)))
        if genre and genre != "全部":
            params.append(("genre", genre))
        if sort:
            params.append(("sort", sort))
        qs = urllib.parse.urlencode(params)
        return "/search" + ("?" + qs if qs else "")

    def homeContent(self, filter=False):
        classes = [{"type_id": "all", "type_name": "全部"}]
        classes += [{"type_id": "genre:" + g, "type_name": g} for g in GENRES]
        classes += [{"type_id": "sort:" + s, "type_name": s} for s in SORTS]
        filters = {}
        sort_opts = [{"n": s, "v": s} for s in SORTS]
        for c in classes:
            filters[c["type_id"]] = [{"key": "sort", "name": "排序", "value": sort_opts}]
        result = {"class": classes, "filters": filters, "list": []}
        try:
            page = self._fetch(self._entry(self.host))
            result["list"] = self._cards(page)[:36]
        except Exception:
            try:
                page = self._fetch(self._search_path(sort="最新上傳"))
                result["list"] = self._cards(page)[:36]
            except Exception:
                result["list"] = []
        return result

    def homeVideoContent(self):
        try:
            page = self._fetch(self._entry(self.host))
            cards = self._cards(page)
            if not cards:
                page = self._fetch(self._search_path(sort="最新上傳"))
                cards = self._cards(page)
            return {"list": cards[:36]}
        except Exception as e:
            return {"list": self._diag(e)}

    def categoryContent(self, tid, pg=1, filter=False, extend=None):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        genre, sort = "", ""
        tid = str(tid or "all")
        if tid.startswith("genre:"):
            genre = tid[6:]
        elif tid.startswith("sort:"):
            sort = tid[5:]
        elif tid in GENRES:
            genre = tid
        elif tid in SORTS:
            sort = tid
        if isinstance(extend, dict) and extend.get("sort"):
            sort = str(extend["sort"])
        try:
            page = self._fetch(self._search_path(pg=pg, genre=genre, sort=sort))
            cards = self._cards(page)
            if not cards:
                return {"list": self._diag("empty"), "page": pg, "pagecount": pg, "limit": 36, "total": 0}
            pagecount = self._max_page(page, pg)
            return {"list": cards, "page": pg, "pagecount": pagecount,
                    "limit": len(cards), "total": pagecount * len(cards)}
        except Exception as e:
            return {"list": self._diag(e), "page": pg, "pagecount": pg, "limit": 36, "total": 0}

    def _detail(self, vid):
        page = self._fetch("/watch?v=" + urllib.parse.quote(str(vid)))
        name = ""
        m = re.search(r"id=[\"']shareBtn-title[\"'][^>]*>(.*?)</h3>", page, re.S | re.I)
        if m:
            name = _clean(m.group(1))
        if not name:
            m = re.search(r"<title>(.*?)</title>", page, re.S | re.I)
            name = _clean(m.group(1)) if m else ""
            name = re.sub(r"\s*-\s*Hanime1.*$", "", name, flags=re.I).strip()
        pic = ""
        m = re.search(r"<video\b[^>]*id=[\"']player[\"'][^>]*>", page, re.I)
        if m:
            pic = _attr(m.group(0), "poster")
        if not pic:
            m = re.search(r"property=[\"']og:image[\"'][^>]*content=[\"']([^\"']+)[\"']", page, re.I)
            pic = m.group(1) if m else ""
        sources, seen = [], set()
        player = re.search(r"<video\b[^>]*id=[\"']player[\"'][^>]*>(.*?)</video>", page, re.S | re.I)
        if player:
            for tag in re.findall(r"<source\b[^>]*>", player.group(1), re.I):
                src = _attr(tag, "src")
                size = _attr(tag, "size")
                if src and src not in seen:
                    seen.add(src)
                    sources.append((int(size) if size.isdigit() else 0, size, self._abs(src)))
        if not sources:
            for src in re.findall(r"(?:const|let|var)\s+source\s*=\s*[\"']([^\"']+)[\"']", page):
                if src not in seen:
                    seen.add(src)
                    sources.append((720, "720", self._abs(src)))
        sources.sort(key=lambda x: -x[0])
        tags = []
        for mm in re.finditer(r"class=[\"'][^\"']*single-video-tag[^\"']*[\"'][^>]*>.*?<a\b[^>]*>(.*?)</a>", page, re.S | re.I):
            tag = _clean(mm.group(1))
            if tag and tag not in tags:
                tags.append(tag)
        artist_m = re.search(r"id=[\"']video-artist-name[\"'][^>]*>(.*?)</a>", page, re.S | re.I)
        artist = _clean(artist_m.group(1)) if artist_m else ""
        intro_m = re.search(r"class=[\"'][^\"']*video-caption-text[^\"']*[\"'][^>]*>(.*?)</div>", page, re.S | re.I)
        intro = _clean(intro_m.group(1)) if intro_m else ""
        meta_m = re.search(r"觀看次數[：:]\s*[\d.,万萬千KkMm次]+\s*\d{4}-\d{2}-\d{2}", page)
        meta = _clean(meta_m.group(0)) if meta_m else ""
        return {
            "name": name or ("视频 " + str(vid)),
            "pic": self._abs(pic),
            "sources": sources,
            "tags": tags,
            "artist": artist,
            "intro": intro,
            "meta": meta,
        }

    def detailContent(self, ids):
        vid = ids[0] if isinstance(ids, (list, tuple)) else str(ids)
        try:
            d = self._detail(vid)
            eps = []
            for _, size, _url in d["sources"]:
                label = (size + "P") if size else "默认"
                eps.append("%s$%s|%s" % (label, vid, size or "0"))
            if not eps:
                eps = ["默认$%s|0" % vid]
            vod = {
                "vod_id": str(vid),
                "vod_name": d["name"],
                "vod_pic": d["pic"],
                "vod_actor": d["artist"],
                "vod_content": d["intro"],
                "vod_remarks": d["meta"],
                "vod_tag": " ".join(d["tags"][:20]),
                "vod_play_from": "Hanime1",
                "vod_play_url": "#".join(eps),
            }
            return {"list": [vod]}
        except Exception as e:
            return {"list": [{"vod_id": str(vid), "vod_name": "详情加载失败: " + str(e)[:60],
                              "vod_pic": "", "vod_play_from": "Hanime1",
                              "vod_play_url": "重试$diag|0"}]}

    def searchContent(self, key, quick=False, pg=1):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        try:
            page = self._fetch(self._search_path(pg=pg, query=str(key)))
            cards = self._cards(page)
            pagecount = self._max_page(page, pg)
            return {"list": cards, "page": pg, "pagecount": pagecount,
                    "limit": max(len(cards), 1), "total": pagecount * max(len(cards), 1)}
        except Exception as e:
            return {"list": self._diag(e), "page": pg, "pagecount": pg, "limit": 36, "total": 0}

    def playerContent(self, flag, id, vipFlags=None):
        vid, _, size = str(id).partition("|")
        header = {"User-Agent": UA, "Referer": self.host + "/"}
        try:
            d = self._detail(vid)
            header["Referer"] = self.host + "/watch?v=" + str(vid)
            chosen = None
            for num, sz, url in d["sources"]:
                if size and sz == size:
                    chosen = url
                    break
            if not chosen and d["sources"]:
                chosen = d["sources"][0][2]
            if chosen:
                return {"parse": 0, "url": chosen, "header": header}
            return {"parse": 1, "url": self.host + "/watch?v=" + str(vid), "header": header}
        except Exception:
            return {"parse": 1, "url": self.host + "/watch?v=" + str(vid), "header": header}

    def localProxy(self, param):
        try:
            if isinstance(param, str):
                param = dict(urllib.parse.parse_qsl(param))
            param = param or {}
            url = param.get("url") or param.get("u") or param.get("link") or ""
            if not url:
                return [404, "text/plain", "not found"]
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": self.host + "/"})
            ctx = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=30, context=ctx) as r:
                return [200, r.headers.get("Content-Type", "application/octet-stream"), r.read()]
        except Exception:
            return [502, "text/plain", "proxy error"]

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(\?|$)", str(url), re.I))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {}
