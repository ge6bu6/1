import html as _html
import gzip
import http.client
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

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
HOSTS = ["https://xn--pss0g.snls1.top", "https://snls1.top"]
PREFIX = "/ls"
CATS = [
    ("262650837", "国产自拍"),
    ("3729206698", "AI短剧"),
    ("3698524793", "日本无码"),
    ("3667842888", "欧美"),
    ("3637160983", "主播"),
]
PAGE_SIZE = 24


def _clean(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", _html.unescape(s)).strip()


class Spider(BaseSpider):
    def __init__(self):
        self.host = HOSTS[0]
        self.ext = ""

    def getName(self):
        return "熟女老师"

    def getDependence(self):
        return []

    def init(self, extend=""):
        self.ext = extend or ""
        self.host = HOSTS[0]

    def destroy(self):
        pass

    def _fetch(self, path):
        ctx = ssl._create_unverified_context()
        last = None
        for host in [self.host] + [h for h in HOSTS if h != self.host]:
            for _try in range(1):
                try:
                    req = urllib.request.Request(host + path, headers={"User-Agent": UA, "Referer": host + PREFIX + "/", "Accept-Language": "zh-CN,zh;q=0.9", "Accept-Encoding": "gzip"})
                    with urllib.request.urlopen(req, timeout=18, context=ctx) as r:
                        try:
                            data = r.read()
                        except http.client.IncompleteRead as e:
                            data = e.partial or b""
                            if len(data) < 2000:
                                raise
                    if data[:2] == b"\x1f\x8b":
                        data = gzip.decompress(data)
                    self.host = host
                    return data.decode("utf-8", "ignore")
                except Exception as e:
                    last = e
        raise last if last else RuntimeError("fetch failed")

    def _diag(self, msg):
        return [{"vod_id": "diag", "vod_name": msg, "vod_pic": "", "vod_remarks": "诊断"}]

    def _cards(self, txt):
        out, seen = [], set()
        for m in re.finditer(r'<a class="card" href="(/ls/mv/(\d+)\.htm)" title="([^"]*)">(.*?)</a>', txt, re.S):
            vid = m.group(2)
            if vid in seen:
                continue
            seen.add(vid)
            body = m.group(4)
            pic = re.search(r'<img[^>]+src="([^"]+)"', body)
            tag = re.search(r'<span class="tag">(.*?)</span>', body, re.S)
            mt = re.search(r'<div class="mt">(.*?)</div>', body, re.S)
            out.append({
                "vod_id": vid,
                "vod_name": _html.unescape(m.group(3)).strip(),
                "vod_pic": pic.group(1) if pic else "",
                "vod_remarks": _clean(tag.group(1)) if tag else (_clean(mt.group(1)) if mt else ""),
            })
        return out

    def _pagecount(self, txt, pg, count):
        m = re.search(r"共\s*([\d,]+)\s*部", txt)
        if m:
            total = int(m.group(1).replace(",", ""))
            return max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE), total
        pages = [int(x) for x in re.findall(r"-(\d+)\.htm", txt)] + [int(x) for x in re.findall(r"[?&]pg=(\d+)", txt)]
        pc = max(pages) if pages else pg
        if count >= PAGE_SIZE and pc <= pg:
            pc = pg + 1
        return pc, pc * PAGE_SIZE

    def homeContent(self, filter=False):
        classes = [{"type_id": cid, "type_name": name} for cid, name in CATS]
        try:
            txt = self._fetch(PREFIX + "/")
            return {"class": classes, "list": self._cards(txt)[:PAGE_SIZE]}
        except Exception:
            return {"class": classes, "list": []}

    def homeVideoContent(self):
        try:
            txt = self._fetch(PREFIX + "/")
            return {"list": self._cards(txt)[:PAGE_SIZE]}
        except Exception as e:
            return {"list": self._diag("首页加载失败:" + str(e)[:80])}

    def categoryContent(self, tid, pg=1, filter=False, extend=None):
        try:
            pg = max(1, int(pg or 1))
        except Exception:
            pg = 1
        try:
            path = "%s/c/%s.htm" % (PREFIX, tid) if pg == 1 else "%s/c/%s-%d.htm" % (PREFIX, tid, pg)
            txt = self._fetch(path)
            cards = self._cards(txt)
            if not cards:
                return {"list": self._diag("分类无数据"), "page": pg, "pagecount": pg, "limit": PAGE_SIZE, "total": 0}
            pc, total = self._pagecount(txt, pg, len(cards))
            return {"list": cards, "page": pg, "pagecount": pc, "limit": PAGE_SIZE, "total": total}
        except Exception as e:
            return {"list": self._diag("分类加载失败:" + str(e)[:80]), "page": pg, "pagecount": pg, "limit": PAGE_SIZE, "total": 0}

    def detailContent(self, ids):
        if isinstance(ids, (list, tuple)):
            vid = str(ids[0]) if ids else ""
        else:
            vid = str(ids or "").split(",")[0]
        vid = vid.split("$")[-1].strip()
        try:
            txt = self._fetch("%s/mv/%s.htm" % (PREFIX, vid))
            title = re.search(r"<h1>(.*?)(?:<small>|</h1>)", txt, re.S)
            name = _clean(title.group(1)) if title else vid
            pic = re.search(r'class="info-pic"><img[^>]+src="([^"]+)"', txt) or re.search(r'poster="([^"]+)"', txt)
            desc = re.search(r'<meta name="description" content="([^"]*)"', txt)
            cat = re.search(r'class="meta-t"[^>]*>(.*?)</a>', txt, re.S)
            eps, seen = [], set()
            for href, part_s, label in re.findall(r'<a[^>]+href="(/ls/mv/%s\.htm(?:\?part=(\d+))?)"[^>]*>(.*?)</a>' % re.escape(vid), txt, re.S):
                if "集" not in _clean(label):
                    continue
                part = int(part_s) if part_s else 1
                if part in seen:
                    continue
                seen.add(part)
                eps.append((part, _clean(label)))
            if not eps:
                eps = [(1, "")]
            eps.sort()
            play = "#".join("第%02d集$%s_%d" % (p, vid, p) for p, _ in eps)
            vod = {
                "vod_id": vid, "vod_name": name,
                "vod_pic": pic.group(1) if pic else "",
                "vod_content": _html.unescape(desc.group(1)) if desc else "",
                "type_name": _clean(cat.group(1)) if cat else "",
                "vod_play_from": "熟女老师",
                "vod_play_url": play,
            }
            return {"list": [vod]}
        except Exception as e:
            return {"list": [{"vod_id": vid, "vod_name": "详情加载失败:" + str(e)[:80], "vod_pic": "", "vod_content": "", "type_name": "", "vod_play_from": "熟女老师", "vod_play_url": "第01集$%s_1" % vid}]}

    def searchContent(self, key, quick=False, pg=1):
        try:
            pg = max(1, int(pg or 1))
        except Exception:
            pg = 1
        try:
            path = "%s/result?word=%s&pg=%d" % (PREFIX, urllib.parse.quote(str(key or "")), pg)
            txt = self._fetch(path)
            cards = self._cards(txt)
            pc, total = self._pagecount(txt, pg, len(cards))
            return {"list": cards, "page": pg, "pagecount": pc, "limit": PAGE_SIZE, "total": total}
        except Exception as e:
            return {"list": self._diag("搜索失败:" + str(e)[:80]), "page": pg, "pagecount": pg, "limit": PAGE_SIZE, "total": 0}

    def playerContent(self, flag, id, vipFlags=None):
        raw = str(id or "").split("$")[-1]
        if "_" in raw:
            vid, part = raw.rsplit("_", 1)
        else:
            vid, part = raw, "1"
        try:
            path = "%s/mv/%s.htm" % (PREFIX, vid) if str(part) in ("", "1") else "%s/mv/%s.htm?part=%s" % (PREFIX, vid, part)
            txt = self._fetch(path)
            m = re.search(r'data-src="(https?://[^"]+\.m3u8[^"]*)"', txt) or re.search(r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)', txt)
            if m:
                return {"parse": 0, "url": _html.unescape(m.group(1)), "header": {"User-Agent": UA, "Referer": self.host + PREFIX + "/"}}
            return {"parse": 1, "url": self.host + path, "header": {"User-Agent": UA, "Referer": self.host + PREFIX + "/"}}
        except Exception:
            return {"parse": 1, "url": self.host + PREFIX + "/mv/" + vid + ".htm", "header": {"User-Agent": UA, "Referer": self.host + PREFIX + "/"}}

    def localProxy(self, params):
        url = ""
        if isinstance(params, dict):
            url = params.get("url") or params.get("u") or ""
        if not url:
            return [404, "text/plain", "not found", {}]
        try:
            ctx = ssl._create_unverified_context()
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": self.host + PREFIX + "/"})
            with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
                body = r.read()
                mime = r.headers.get("Content-Type") or "application/octet-stream"
            return [200, mime, body, {}]
        except Exception as e:
            return [502, "text/plain", str(e)[:200], {}]

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv)(\?|$)", str(url or ""), re.I))

    def manualVideoCheck(self):
        return False

    def action(self, action, value=None):
        return {}
