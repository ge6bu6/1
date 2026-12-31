# -*- coding: utf-8 -*-
# TVBox py 插件：乱伦伊甸园（diao.llydy60.cc/rk.php）
# 首页最新 + 14 个主分类 + 45 个站内标签，名称全中文
# 列表 /rk.php/vod/type/id/<id>.html，翻页 /page/<n>.html，搜索 /rk.php/vod/search/wd/<词>.html
# 详情页播放器配置里直接给出 m3u8 直链，无需解析器
# 用法：把本文件放进 /sdcard/TVBox/spider/，配置里 api 指向它（type=3）
# 换域名不用改代码：配置里 ext 填 {"base":"https://新域名"}；路径变了再加 {"dir":"/rk.php"}

import sys
import json
import re
import ssl
import time
import html as _html
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

SITE = "https://diao.llydy60.cc"
DIR = "/rk.php"

UA = ("Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36")

SITE_NAME = "乱伦伊甸园"
PLAY_FROM = "乱伦伊甸园"
HOME_LIMIT = 40
PER_PAGE = 27

CTX = None
try:
    CTX = ssl.create_default_context()
    CTX.check_hostname = False
    CTX.verify_mode = ssl.CERT_NONE
except Exception:
    CTX = None

# ---------------- 14 个主分类（站点导航） ----------------
CATS = [
    ("10019", "国产精品"),
    ("10020", "国产传媒"),
    ("10021", "黑料吃瓜"),
    ("10015", "亚洲有码"),
    ("10016", "亚洲无码"),
    ("10018", "中字字幕"),
    ("10017", "激情欧美"),
    ("10022", "成人动漫"),
    ("10023", "三级伦理"),
    ("10024", "巨乳美乳"),
    ("10026", "强奸乱伦"),
    ("10027", "少女萝莉"),
    ("10028", "制服丝袜"),
    ("10029", "人妻熟女"),
]

# ---------------- 45 个站内标签（实测都有片） ----------------
TAGS = [
    ("乱伦", "%E4%B9%B1%E4%BC%A6"),
    ("小马拉大车", "%E5%B0%8F%E9%A9%AC%E6%8B%89%E5%A4%A7%E8%BD%A6"),
    ("母子", "%E6%AF%8D%E5%AD%90"),
    ("母子乱伦", "%E6%AF%8D%E5%AD%90%E4%B9%B1%E4%BC%A6"),
    ("熟女", "%E7%86%9F%E5%A5%B3"),
    ("毁三观", "%E6%AF%81%E4%B8%89%E8%A7%82"),
    ("老阿姨", "%E8%80%81%E9%98%BF%E5%A7%A8"),
    ("女儿", "%E5%A5%B3%E5%84%BF"),
    ("合集", "%E5%90%88%E9%9B%86"),
    ("父女", "%E7%88%B6%E5%A5%B3"),
    ("农村", "%E5%86%9C%E6%9D%91"),
    ("人兽", "%E4%BA%BA%E5%85%BD"),
    ("妈妈", "%E5%A6%88%E5%A6%88"),
    ("奶奶", "%E5%A5%B6%E5%A5%B6"),
    ("老女人", "%E8%80%81%E5%A5%B3%E4%BA%BA"),
    ("60岁", "60%E5%B2%81"),
    ("真实", "%E7%9C%9F%E5%AE%9E"),
    ("摄像头", "%E6%91%84%E5%83%8F%E5%A4%B4"),
    ("无码破解", "%E6%97%A0%E7%A0%81%E7%A0%B4%E8%A7%A3"),
    ("阿姨", "%E9%98%BF%E5%A7%A8"),
    ("丈母娘", "%E4%B8%88%E6%AF%8D%E5%A8%98"),
    ("黑人", "%E9%BB%91%E4%BA%BA"),
    ("偷拍", "%E5%81%B7%E6%8B%8D"),
    ("兽父", "%E5%85%BD%E7%88%B6"),
    ("儿子", "%E5%84%BF%E5%AD%90"),
    ("母女", "%E6%AF%8D%E5%A5%B3"),
    ("自慰", "%E8%87%AA%E6%85%B0"),
    ("强奸", "%E5%BC%BA%E5%A5%B8"),
    ("海角", "%E6%B5%B7%E8%A7%92"),
    ("萝莉", "%E8%90%9D%E8%8E%89"),
    ("公公", "%E5%85%AC%E5%85%AC"),
    ("禽兽", "%E7%A6%BD%E5%85%BD"),
    ("换妻", "%E6%8D%A2%E5%A6%BB"),
    ("小马", "%E5%B0%8F%E9%A9%AC"),
    ("稚嫩", "%E7%A8%9A%E5%AB%A9"),
    ("保洁阿姨", "%E4%BF%9D%E6%B4%81%E9%98%BF%E5%A7%A8"),
    ("五十路", "%E4%BA%94%E5%8D%81%E8%B7%AF"),
    ("群交", "%E7%BE%A4%E4%BA%A4"),
    ("肛交", "%E8%82%9B%E4%BA%A4"),
    ("近亲", "%E8%BF%91%E4%BA%B2"),
    ("特写", "%E7%89%B9%E5%86%99"),
    ("伪娘", "%E4%BC%AA%E5%A8%98"),
    ("高中生", "%E9%AB%98%E4%B8%AD%E7%94%9F"),
    ("农民伯伯", "%E5%86%9C%E6%B0%91%E4%BC%AF%E4%BC%AF"),
    ("破解", "%E7%A0%B4%E8%A7%A3")
]


def _txt(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    s = _html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


class Spider(BaseSpider):

    def __init__(self):
        self.base = SITE
        self.dir = DIR
        self.extend = ""
        self._cache = {}

    def getName(self):
        return SITE_NAME

    def getDependence(self):
        return []

    def init(self, extend=""):
        self.extend = extend or ""
        self.base = SITE
        self.dir = DIR
        ext = {}
        ex = self.extend.strip()
        if ex:
            if ex.startswith("{"):
                try:
                    ext = json.loads(ex)
                except Exception:
                    ext = {}
            elif ex.startswith("http"):
                ext = {"base": ex}
        base = (ext.get("base") or SITE).strip()
        if base and not base.startswith("http"):
            base = "https://" + base
        base = base.rstrip("/")
        if base.endswith("/rk.php"):
            base = base[:-7]
        d = (ext.get("dir") or "").strip()
        if d:
            self.dir = d if d.startswith("/") else "/" + d
        self.base = base or SITE
        return None

    def isVideoFormat(self, url):
        return bool(url and re.search(r"\.(m3u8|mp4|flv)(\?|$)", url, re.I))

    def manualVideoCheck(self):
        return False

    # ------------------------------------------------------------ 网络
    def _url(self, path):
        if path.startswith("http"):
            return path
        if path == "":
            return self.base + self.dir
        if not path.startswith("/"):
            path = "/" + path
        return self.base + self.dir + path

    def _raw(self, url, timeout=20):
        headers = {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": self.base + self.dir + "/",
        }
        req = urllib.request.Request(url, headers=headers)
        kw = {"timeout": timeout}
        if CTX is not None:
            kw["context"] = CTX
        with urllib.request.urlopen(req, **kw) as resp:
            return resp.read().decode("utf-8", "ignore")

    def _get(self, path, retry=2):
        url = self._url(path)
        if url in self._cache:
            return self._cache[url]
        text = ""
        for i in range(retry + 1):
            try:
                text = self._raw(url)
                if text:
                    break
            except Exception:
                if i >= retry:
                    return ""
                time.sleep(0.4 * (i + 1))
        if text:
            if len(self._cache) > 100:
                self._cache.clear()
            self._cache[url] = text
        return text

    # ------------------------------------------------------------ 解析
    _PAT = re.compile(
        r'<a href="[^"]*?/vod/detail/id/(\d+)\.html">\s*'
        r'<div class="img">\s*'
        r'<img[^>]*data-src="([^"]+)"[^>]*>\s*'
        r'(?:<span[^>]*></span>\s*)*'
        r'</div>\s*'
        r'<strong class="title">(.*?)</strong>.*?'
        r'<div class="added">\s*<em>(.*?)</em>',
        re.S)

    def _list(self, html):
        out = []
        seen = {}
        for m in self._PAT.finditer(html or ""):
            vid = m.group(1)
            if vid in seen:
                continue
            seen[vid] = 1
            out.append({
                "vod_id": vid,
                "vod_name": _txt(m.group(3)),
                "vod_pic": m.group(2) or "",
                "vod_remarks": _txt(m.group(4)),
            })
        return out

    def _maxpage(self, html):
        ps = []
        for x in re.findall(r"page/(\d+)\.html", html or ""):
            try:
                ps.append(int(x))
            except Exception:
                pass
        return max(ps) if ps else 1

    def _classes(self):
        cls = [{"type_id": "home", "type_name": "🔥 首页最新"}]
        for tid, name in CATS:
            cls.append({"type_id": "cat-" + tid, "type_name": name})
        for name, slug in TAGS:
            cls.append({"type_id": "tag-" + slug, "type_name": "🏷 " + name})
        return cls

    # ------------------------------------------------------------ 接口
    def homeContent(self, filter=False):
        html = self._get("")
        return {
            "class": self._classes(),
            "filters": {},
            "list": self._list(html)[:HOME_LIMIT] if html else [],
        }

    def homeVideoContent(self):
        html = self._get("")
        return {"list": self._list(html)[:HOME_LIMIT]} if html else {"list": []}

    def categoryContent(self, tid, pg, filter=False, extend=""):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        tid = str(tid or "")
        if tid == "home":
            path = "" if pg == 1 else "/vod/home/page/%d.html" % pg
        elif tid.startswith("cat-"):
            cid = tid[4:]
            if pg == 1:
                path = "/vod/type/id/%s.html" % cid
            else:
                path = "/vod/type/id/%s/page/%d.html" % (cid, pg)
        elif tid.startswith("tag-"):
            q = tid[4:]
            if pg == 1:
                path = "/vod/search/wd/%s.html" % q
            else:
                path = "/vod/search/wd/%s/page/%d.html" % (q, pg)
        else:
            return {"page": pg, "pagecount": pg, "limit": 0, "total": 0, "list": []}

        html = self._get(path)
        if not html:
            return {"page": pg, "pagecount": pg, "limit": 0, "total": 0, "list": []}
        vods = self._list(html)
        maxp = self._maxpage(html)
        return {
            "page": pg,
            "pagecount": maxp,
            "limit": PER_PAGE,
            "total": maxp * PER_PAGE,
            "list": vods,
        }

    def detailContent(self, ids):
        vid = str(ids[0]) if ids else ""
        m = re.search(r"(\d+)", vid)
        if m:
            vid = m.group(1)
        html = self._get("/vod/detail/id/%s.html" % vid)
        if not html:
            return {"list": []}

        title = ""
        m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        if m:
            title = _txt(m.group(1))
        if not title:
            m = re.search(r"<title>(.*?)</title>", html, re.S)
            title = (_txt(m.group(1)).split("_")[0] if m else "") or ("视频 " + vid)

        url = ""
        m = re.search(r'"url"\s*:\s*"([^"]+)"', html)
        if m:
            url = m.group(1).replace("\\/", "/")
        pic = ""
        m = re.search(r'"poster"\s*:\s*"([^"]+)"', html)
        if m:
            pic = m.group(1).replace("\\/", "/")

        play_url = ""
        if url:
            play_url = "%s$%s" % (title.replace("$", " ").replace("#", " "), url)

        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_year": "",
            "vod_area": "",
            "vod_remarks": "HD" if url else "",
            "vod_actor": "",
            "vod_director": "",
            "vod_content": title,
            "vod_play_from": PLAY_FROM,
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    def searchContent(self, key, quick=False, pg="1"):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        kw = str(key or "").strip()
        q = urllib.parse.quote(kw, safe="")
        if pg == 1:
            path = "/vod/search/wd/%s.html" % q
        else:
            path = "/vod/search/wd/%s/page/%d.html" % (q, pg)
        html = self._get(path)
        return {"list": self._list(html) if html else [], "page": pg}

    def searchContentQuick(self, key, quick=False, pg="1"):
        return self.searchContent(key, quick, pg)

    def playerContent(self, flag, id, vipFlags=None):
        url = (id or "").replace("\\/", "/").strip()
        header = {"User-Agent": UA}
        try:
            text = self._raw(url, timeout=12)
            if text and "#EXT-X-STREAM-INF" in text:
                best = self._best(text, url)
                if best:
                    url = best
        except Exception:
            pass
        return {"parse": 0, "playUrl": "", "url": url, "header": header, "jx": 0}

    def _best(self, m3u8, base_url):
        best = ""
        best_bw = -1
        lines = m3u8.splitlines()
        for i, ln in enumerate(lines):
            if not ln.startswith("#EXT-X-STREAM-INF"):
                continue
            bw = 0
            m = re.search(r"BANDWIDTH=(\d+)", ln)
            if m:
                try:
                    bw = int(m.group(1))
                except Exception:
                    bw = 0
            nxt = ""
            for j in range(i + 1, min(i + 4, len(lines))):
                s = lines[j].strip()
                if s and not s.startswith("#"):
                    nxt = s
                    break
            if not nxt:
                continue
            if bw >= best_bw:
                best_bw = bw
                best = nxt
        if not best:
            return ""
        if best.startswith("http"):
            return best
        try:
            return urllib.parse.urljoin(base_url, best)
        except Exception:
            return ""


if __name__ == "__main__":
    s = Spider()
    s.init("")
    home = s.homeContent(True)
    print("分类数:", len(home.get("class") or []))
    print("首页条数:", len(home.get("list") or []))
    c1 = s.categoryContent("cat-10019", 1, False, {})
    print("分类页条数:", len(c1.get("list") or []), "总页:", c1.get("pagecount"))
    print("分类第一条:", (c1.get("list") or [{}])[0].get("vod_name"))
    c2 = s.categoryContent("cat-10019", 2, False, {})
    print("第2页条数:", len(c2.get("list") or []))
    tg = s.categoryContent("tag-" + TAGS[0][1], 1, False, {})
    print("标签页条数:", len(tg.get("list") or []), "总页:", tg.get("pagecount"))
    sr = s.searchContent("学生", False, 1)
    print("搜索条数:", len(sr.get("list") or []))
    if c1.get("list"):
        d = s.detailContent([c1["list"][0]["vod_id"]])
        v = d["list"][0]
        print("详情:", v.get("vod_name"), "|", v.get("vod_play_url")[:100])
        p = s.playerContent("", v.get("vod_play_url").split("$")[-1], None)
        print("播放地址:", p.get("url"))
