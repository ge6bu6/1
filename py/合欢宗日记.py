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

HOSTS = [
    "https://xn--pss0g.hhzrj.top",
    "https://hhzrj.top",
]
PREFIX = "/rj"
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36"
CATS = [
    ("1933611809", "国产自拍"),
    ("3214497670", "AI短剧"),
    ("2514814301", "日本无码"),
    ("3117630588", "欧美"),
    ("2417947219", "主播"),
]
CARD_RE = re.compile(
    r'href="(/rj/show/([0-9]+)\.htm)"[^>]*title="([^"]*)"[^>]*>.*?<img[^>]+(?:src|data-src)="([^"]+)"(?:.*?<span class="aj-ep">([^<]*)</span>)?',
    re.S,
)


class Spider(BaseSpider):
    def __init__(self):
        self.host = HOSTS[0]
        self.ext = {}

    def getName(self):
        return "合欢宗日记"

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

    def _fetch(self, path):
        last = ""
        hosts = [self.host] + [h for h in HOSTS if h != self.host]
        for host in hosts:
            url = host + path
            for _ in range(2):
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": host + PREFIX + "/"})
                    ctx = ssl._create_unverified_context()
                    with urllib.request.urlopen(req, timeout=25, context=ctx) as r:
                        data = r.read().decode("utf-8", "ignore")
                    if data and len(data) > 500:
                        self.host = host
                        return data
                except Exception as e:
                    last = str(e)
        raise RuntimeError(last or "fetch failed")

    def _cards(self, page):
        out, seen = [], set()
        for m in CARD_RE.finditer(page or ""):
            vid = m.group(2)
            name = html_mod.unescape(m.group(3) or "").strip()
            pic = (m.group(4) or "").strip()
            remarks = html_mod.unescape(m.group(5) or "").strip()
            if vid in seen or not name:
                continue
            seen.add(vid)
            out.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
        return out

    def _diag(self, msg):
        return [{"vod_id": "diag", "vod_name": "站点暂时无法访问: " + str(msg)[:60], "vod_pic": "", "vod_remarks": "稍后重试"}]

    def homeContent(self, filter=False):
        classes = [{"type_id": cid, "type_name": name} for cid, name in CATS]
        result = {"class": classes, "filters": {}}
        try:
            page = self._fetch(PREFIX + "/")
            result["list"] = self._cards(page)[:24]
        except Exception:
            result["list"] = []
        return result

    def homeVideoContent(self):
        try:
            page = self._fetch(PREFIX + "/")
            return {"list": self._cards(page)[:24]}
        except Exception as e:
            return {"list": self._diag(e)}

    def categoryContent(self, tid, pg=1, filter=False, extend=None):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        try:
            if pg <= 1:
                path = "%s/c/%s.htm" % (PREFIX, tid)
            else:
                path = "%s/c/%s_%d.htm" % (PREFIX, tid, pg)
            page = self._fetch(path)
            cards = self._cards(page)
            m = re.search(r"共\s*(\d+)\s*页", page)
            pagecount = int(m.group(1)) if m else pg
            per = max(len(cards), 1)
            if not cards:
                return {"list": self._diag("empty"), "page": pg, "pagecount": pg, "limit": per, "total": 0}
            return {"list": cards, "page": pg, "pagecount": max(pagecount, pg), "limit": per, "total": per * pagecount}
        except Exception as e:
            return {"list": self._diag(e), "page": pg, "pagecount": pg, "limit": 24, "total": 0}

    def detailContent(self, ids):
        try:
            vid = ids[0] if isinstance(ids, (list, tuple)) else str(ids)
            vid = str(vid).split("$")[-1]
            page = self._fetch("%s/show/%s.htm" % (PREFIX, vid))
            title_m = re.search(r'property="og:title"\s+content="([^"]+)"', page) or re.search(r"<title>([^<]+)</title>", page)
            name = html_mod.unescape(title_m.group(1)).split(" 第")[0].strip() if title_m else vid
            name = re.sub(r"\s*-\s*合欢宗日记\s*$", "", name).strip() or vid
            pic_m = re.search(r'property="og:image"\s+content="([^"]+)"', page) or re.search(r'<img[^>]+(?:src|data-src)="(https://qmjpg[^"]+)"', page)
            pic = pic_m.group(1) if pic_m else ""
            desc_m = re.search(r'property="og:description"\s+content="([^"]*)"', page) or re.search(r'name="description"\s+content="([^"]*)"', page)
            desc = html_mod.unescape(desc_m.group(1)) if desc_m else ""
            eps, seen = [], set()
            for href, label in re.findall(r'href="(/rj/show/%s\.htm[^"]*)"[^>]*>\s*(\d{1,3})\s*</a>' % re.escape(vid), page):
                if label in seen:
                    continue
                seen.add(label)
                x_m = re.search(r"[?&]ji=(\d+)", href)
                x = x_m.group(1) if x_m else "1"
                eps.append("第%s集$%s|%s" % (label, vid, x))
            if not eps:
                eps = ["第01集$%s|1" % vid]
            vod = {
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_content": desc,
                "vod_remarks": "共%d集" % len(eps),
                "vod_play_from": "合欢宗日记",
                "vod_play_url": "#".join(eps),
            }
            return {"list": [vod]}
        except Exception as e:
            return {"list": [{"vod_id": str(ids), "vod_name": "详情加载失败: " + str(e)[:60], "vod_pic": "", "vod_play_from": "合欢宗日记", "vod_play_url": "重试$diag|1"}]}

    def searchContent(self, key, quick=False, pg=1):
        try:
            try:
                pg = int(pg or 1)
            except Exception:
                pg = 1
            path = "%s/so?w=%s" % (PREFIX, urllib.parse.quote(str(key)))
            if pg > 1:
                path += "&pn=%d" % pg
            page = self._fetch(path)
            cards = self._cards(page)
            pns = [int(x) for x in re.findall(r"pn=(\d+)", page)]
            pagecount = max(pns) if pns else pg
            return {"list": cards, "page": pg, "pagecount": max(pagecount, pg), "limit": max(len(cards), 1), "total": len(cards) * pagecount}
        except Exception as e:
            return {"list": self._diag(e), "page": 1, "pagecount": 1, "limit": 24, "total": 0}

    def playerContent(self, flag, id, vipFlags=None):
        try:
            vid, _, x = str(id).split("$")[-1].partition("|")
            x = x or "1"
            path = "%s/show/%s.htm" % (PREFIX, vid)
            if x != "1":
                path += "?ji=%s" % x
            page = self._fetch(path)
            m = re.search(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', page)
            if not m:
                m = re.search(r'https?://[^\s"\'<>]+\.mp4[^\s"\'<>]*', page)
            if not m:
                return {"parse": 1, "url": self.host + path, "header": {"User-Agent": UA, "Referer": self.host + PREFIX + "/"}}
            return {"parse": 0, "url": m.group(0), "header": {"User-Agent": UA, "Referer": self.host + PREFIX + "/"}}
        except Exception:
            return {"parse": 1, "url": "", "header": {"User-Agent": UA}}

    def localProxy(self, param):
        try:
            if isinstance(param, str):
                param = dict(urllib.parse.parse_qsl(param))
            url = (param or {}).get("url") or (param or {}).get("u") or ""
            if not url:
                return [404, "text/plain", "not found", {}]
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": self.host + PREFIX + "/"})
            ctx = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=25, context=ctx) as r:
                return [200, r.headers.get("Content-Type", "application/octet-stream"), r.read(), {}]
        except Exception:
            return [502, "text/plain", "proxy error", {}]

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(\?|$)", str(url), re.I))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {}
