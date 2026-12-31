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
    "https://xn--pss0g.fkdjb.top",
    "https://fkdjb.top",
]
PREFIX = "/jb"
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36"
CATS = [
    ("945562754", "国产自拍"),
    ("2064982869", "AI短剧"),
    ("3988792142", "日本无码"),
    ("6759323", "欧美"),
    ("1930568596", "主播"),
]
CARD_RE = re.compile(
    r'href="(/jb/bofang/([0-9]+)\.htm)"[^>]*>.*?<img[^>]+(?:src|data-src)="([^"]+)"[^>]*?(?:alt|title)="([^"]*)"',
    re.S,
)
CARD_RE2 = re.compile(
    r'href="(/jb/bofang/([0-9]+)\.htm)"[^>]*title="([^"]*)"[^>]*>.*?<img[^>]+(?:src|data-src)="([^"]+)"',
    re.S,
)


class Spider(BaseSpider):
    def __init__(self):
        self.host = HOSTS[0]
        self.ext = {}

    def getName(self):
        return "疯狂的鸡巴"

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
                    with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
                        data = r.read().decode("utf-8", "ignore")
                    if data and len(data) > 500:
                        self.host = host
                        return data
                except Exception as e:
                    last = str(e)
        raise RuntimeError(last or "fetch failed")

    def _cards(self, html):
        out, seen = [], set()
        for m in CARD_RE.finditer(html or ""):
            vid, pic, name = m.group(2), m.group(3), m.group(4)
            if vid in seen or not name.strip():
                continue
            seen.add(vid)
            out.append({
                "vod_id": vid,
                "vod_name": name.strip(),
                "vod_pic": pic.strip(),
                "vod_remarks": "",
            })
        if not out:
            for m in CARD_RE2.finditer(html or ""):
                vid, name, pic = m.group(2), m.group(3), m.group(4)
                if vid in seen or not name.strip():
                    continue
                seen.add(vid)
                out.append({
                    "vod_id": vid,
                    "vod_name": name.strip(),
                    "vod_pic": pic.strip(),
                    "vod_remarks": "",
                })
        return out

    def _diag(self, msg):
        return [{"vod_id": "diag", "vod_name": "站点暂时无法访问: " + str(msg)[:60], "vod_pic": "", "vod_remarks": "稍后重试"}]

    def homeContent(self, filter=False):
        classes = [{"type_id": cid, "type_name": name} for cid, name in CATS]
        result = {"class": classes, "filters": {}}
        try:
            html = self._fetch(PREFIX + "/")
            result["list"] = self._cards(html)[:24]
        except Exception:
            result["list"] = []
        return result

    def homeVideoContent(self):
        try:
            html = self._fetch(PREFIX + "/")
            return {"list": self._cards(html)[:24]}
        except Exception as e:
            return {"list": self._diag(e)}

    def categoryContent(self, tid, pg=1, filter=False, extend=None):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        try:
            path = "%s/class/%s.htm" % (PREFIX, tid) if pg <= 1 else "%s/class/%s-%d.htm" % (PREFIX, tid, pg)
            html = self._fetch(path)
            cards = self._cards(html)
            total_m = re.search(r"共\s*(\d+)\s*部", html)
            total = int(total_m.group(1)) if total_m else len(cards)
            per = max(len(cards), 1)
            pagecount = max(pg, (total + per - 1) // per) if total else pg
            if not cards:
                return {"list": self._diag("empty"), "page": pg, "pagecount": pg, "limit": per, "total": total}
            return {"list": cards, "page": pg, "pagecount": pagecount, "limit": per, "total": total}
        except Exception as e:
            return {"list": self._diag(e), "page": pg, "pagecount": pg, "limit": 24, "total": 0}

    def detailContent(self, ids):
        try:
            vid = ids[0] if isinstance(ids, (list, tuple)) else str(ids)
            html = self._fetch("%s/bofang/%s.htm" % (PREFIX, vid))
            title_m = re.search(r"<title>([^<]+)</title>", html)
            name = title_m.group(1).split(" 第")[0].strip() if title_m else vid
            name = re.sub(r"\s*-\s*疯狂的鸡巴\s*$", "", name).strip() or vid
            pic_m = re.search(r'property="og:image"\s+content="([^"]+)"', html) or re.search(r'<img[^>]+(?:src|data-src)="(https://qmjpg[^"]+)"', html)
            pic = pic_m.group(1) if pic_m else ""
            desc_m = re.search(r'name="description"\s+content="([^"]*)"', html)
            desc = desc_m.group(1) if desc_m else ""
            eps, seen = [], set()
            for href, label in re.findall(r'href="(/jb/bofang/[^"]*)"[^>]*>(第[^<]{1,12}集[^<]*)<', html):
                label = label.strip()
                if label in seen:
                    continue
                seen.add(label)
                x_m = re.search(r"[?&]j=(\d+)", href)
                x = x_m.group(1) if x_m else "1"
                eps.append("%s$%s|%s" % (label, vid, x))
            if not eps:
                eps = ["第01集$%s|1" % vid]
            vod = {
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_content": desc,
                "vod_remarks": "共%d集" % len(eps),
                "vod_play_from": "疯狂的鸡巴",
                "vod_play_url": "#".join(eps),
            }
            return {"list": [vod]}
        except Exception as e:
            return {"list": [{"vod_id": str(ids), "vod_name": "详情加载失败: " + str(e)[:60], "vod_pic": "", "vod_play_from": "疯狂的鸡巴", "vod_play_url": "重试$diag|1"}]}

    def searchContent(self, key, quick=False, pg=1):
        try:
            try:
                pg = int(pg or 1)
            except Exception:
                pg = 1
            path = "%s/ss?k=%s" % (PREFIX, urllib.parse.quote(str(key)))
            if pg > 1:
                path += "&page=%d" % pg
            html = self._fetch(path)
            cards = self._cards(html)
            return {"list": cards, "page": pg, "pagecount": pg + (1 if len(cards) >= 12 else 0), "limit": max(len(cards), 1), "total": len(cards)}
        except Exception as e:
            return {"list": self._diag(e), "page": 1, "pagecount": 1, "limit": 24, "total": 0}

    def playerContent(self, flag, id, vipFlags=None):
        try:
            vid, _, x = str(id).partition("|")
            x = x or "1"
            path = "%s/bofang/%s.htm" % (PREFIX, vid)
            if x != "1":
                path += "?j=%s" % x
            html = self._fetch(path)
            m = re.search(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', html)
            if not m:
                m = re.search(r'https?://[^\s"\'<>]+\.mp4[^\s"\'<>]*', html)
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
                return [404, "text/plain", "not found"]
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": self.host + PREFIX + "/"})
            ctx = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
                return [200, r.headers.get("Content-Type", "application/octet-stream"), r.read()]
        except Exception:
            return [502, "text/plain", "proxy error"]

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(\?|$)", str(url), re.I))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {}
