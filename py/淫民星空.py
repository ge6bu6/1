# -*- coding: utf-8 -*-
# TVBox py 插件：淫民星空（upload.ymxk67.lat）
# 首页最新 + 15 个主分类 + 101 个站内标签，名称全中文
# 站点有机器人验证，插件会自动过一遍验证拿 cookie
# 列表 /index.php/vod/type/id/<id>.html，翻页 /page/<n>.html，搜索 /index.php/vod/search/wd/<词>.html
# 详情页播放器里直接给出 m3u8 直链，无需解析器
# 用法：把本文件放进 /sdcard/TVBox/spider/，配置里 api 指向它（type=3）
# 换域名不用改代码：配置里 ext 填 {"base":"https://新域名"}；路径变了再加 {"dir":"/index.php"}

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

SITE = "https://upload.ymxk67.lat"
DIR = "/index.php"

UA = ("Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36")

SITE_NAME = "淫民星空"
PLAY_FROM = "淫民星空"
HOME_LIMIT = 40
PER_PAGE = 30

CTX = None
try:
    CTX = ssl.create_default_context()
    CTX.check_hostname = False
    CTX.verify_mode = ssl.CERT_NONE
except Exception:
    CTX = None

# ---------------- 15 个主分类（站点导航） ----------------
CATS = [
    ("9727", "国产精品"),
    ("9741", "国产传媒"),
    ("9740", "网曝系列"),
    ("9732", "中文字幕"),
    ("9730", "无码专区"),
    ("9738", "日本有码"),
    ("9728", "制服丝袜"),
    ("9729", "群交淫乱"),
    ("9734", "巨乳美乳"),
    ("9735", "少女萝莉"),
    ("9739", "性感人妻"),
    ("9731", "卡通动漫"),
    ("9733", "欧美性爱"),
    ("9736", "人妖伪娘"),
    ("9737", "伦理三级"),
]

# ---------------- 101 个站内标签（实测都有片） ----------------
TAGS = [
    ("国产盗摄", "%E5%9B%BD%E4%BA%A7%E7%9B%97%E6%91%84"),
    ("熟女", "%E7%86%9F%E5%A5%B3"),
    ("乱伦", "%E4%B9%B1%E4%BC%A6"),
    ("农村", "%E5%86%9C%E6%9D%91"),
    ("熟女倶楽部", "%E7%86%9F%E5%A5%B3%E5%80%B6%E6%A5%BD%E9%83%A8"),
    ("阿姨", "%E9%98%BF%E5%A7%A8"),
    ("母子", "%E6%AF%8D%E5%AD%90"),
    ("无码破解", "%E6%97%A0%E7%A0%81%E7%A0%B4%E8%A7%A3"),
    ("大妈", "%E5%A4%A7%E5%A6%88"),
    ("人兽", "%E4%BA%BA%E5%85%BD"),
    ("国产裸聊", "%E5%9B%BD%E4%BA%A7%E8%A3%B8%E8%81%8A"),
    ("合集", "%E5%90%88%E9%9B%86"),
    ("六十", "%E5%85%AD%E5%8D%81"),
    ("黑人", "%E9%BB%91%E4%BA%BA"),
    ("良家故事", "%E8%89%AF%E5%AE%B6%E6%95%85%E4%BA%8B"),
    ("妈妈", "%E5%A6%88%E5%A6%88"),
    ("按摩", "%E6%8C%89%E6%91%A9"),
    ("重口", "%E9%87%8D%E5%8F%A3"),
    ("母女", "%E6%AF%8D%E5%A5%B3"),
    ("公公", "%E5%85%AC%E5%85%AC"),
    ("小萝莉", "%E5%B0%8F%E8%90%9D%E8%8E%89"),
    ("换妻", "%E6%8D%A2%E5%A6%BB"),
    ("自慰", "%E8%87%AA%E6%85%B0"),
    ("老板娘", "%E8%80%81%E6%9D%BF%E5%A8%98"),
    ("丝袜熟女", "%E4%B8%9D%E8%A2%9C%E7%86%9F%E5%A5%B3"),
    ("女儿", "%E5%A5%B3%E5%84%BF"),
    ("父女", "%E7%88%B6%E5%A5%B3"),
    ("无码", "%E6%97%A0%E7%A0%81"),
    ("我的", "%E6%88%91%E7%9A%84"),
    ("孕妇", "%E5%AD%95%E5%A6%87"),
    ("少妇", "%E5%B0%91%E5%A6%87"),
    ("良家", "%E8%89%AF%E5%AE%B6"),
    ("网曝系列", "%E7%BD%91%E6%9B%9D%E7%B3%BB%E5%88%97"),
    ("肛交", "%E8%82%9B%E4%BA%A4"),
    ("偷拍", "%E5%81%B7%E6%8B%8D"),
    ("偷拍自拍", "%E5%81%B7%E6%8B%8D%E8%87%AA%E6%8B%8D"),
    ("厕拍", "%E5%8E%95%E6%8B%8D"),
    ("摄像头", "%E6%91%84%E5%83%8F%E5%A4%B4"),
    ("强奸", "%E5%BC%BA%E5%A5%B8"),
    ("喷水", "%E5%96%B7%E6%B0%B4"),
    ("偷情", "%E5%81%B7%E6%83%85"),
    ("岳母", "%E5%B2%B3%E6%AF%8D"),
    ("绿帽", "%E7%BB%BF%E5%B8%BD"),
    ("内射", "%E5%86%85%E5%B0%84"),
    ("坦克", "%E5%9D%A6%E5%85%8B"),
    ("厕", "%E5%8E%95"),
    ("监控", "%E7%9B%91%E6%8E%A7"),
    ("探花", "%E6%8E%A2%E8%8A%B1"),
    ("萝莉", "%E8%90%9D%E8%8E%89"),
    ("群p", "%E7%BE%A4p"),
    ("夫妻", "%E5%A4%AB%E5%A6%BB"),
    ("主播", "%E4%B8%BB%E6%92%AD"),
    ("勾引", "%E5%8B%BE%E5%BC%95"),
    ("多人", "%E5%A4%9A%E4%BA%BA"),
    ("爷爷", "%E7%88%B7%E7%88%B7"),
    ("伪娘", "%E4%BC%AA%E5%A8%98"),
    ("户外", "%E6%88%B7%E5%A4%96"),
    ("主播秀色", "%E4%B8%BB%E6%92%AD%E7%A7%80%E8%89%B2"),
    ("巨乳", "%E5%B7%A8%E4%B9%B3"),
    ("人妻", "%E4%BA%BA%E5%A6%BB"),
    ("群交", "%E7%BE%A4%E4%BA%A4"),
    ("调教", "%E8%B0%83%E6%95%99"),
    ("国产自拍", "%E5%9B%BD%E4%BA%A7%E8%87%AA%E6%8B%8D"),
    ("肉感人妻", "%E8%82%89%E6%84%9F%E4%BA%BA%E5%A6%BB"),
    ("60代", "60%E4%BB%A3"),
    ("丝袜", "%E4%B8%9D%E8%A2%9C"),
    ("母乳", "%E6%AF%8D%E4%B9%B3"),
    ("老婆", "%E8%80%81%E5%A9%86"),
    ("露出", "%E9%9C%B2%E5%87%BA"),
    ("白浆", "%E7%99%BD%E6%B5%86"),
    ("干妈", "%E5%B9%B2%E5%A6%88"),
    ("KTV", "KTV"),
    ("妈", "%E5%A6%88"),
    ("大屁股", "%E5%A4%A7%E5%B1%81%E8%82%A1"),
    ("母狗", "%E6%AF%8D%E7%8B%97"),
    ("大奶", "%E5%A4%A7%E5%A5%B6"),
    ("大姨妈", "%E5%A4%A7%E5%A7%A8%E5%A6%88"),
    ("爆乳", "%E7%88%86%E4%B9%B3"),
    ("白虎", "%E7%99%BD%E8%99%8E"),
    ("御姐", "%E5%BE%A1%E5%A7%90"),
    ("黑屌", "%E9%BB%91%E5%B1%8C"),
    ("欧美性爱", "%E6%AC%A7%E7%BE%8E%E6%80%A7%E7%88%B1"),
    ("母娘", "%E6%AF%8D%E5%A8%98"),
    ("电话", "%E7%94%B5%E8%AF%9D"),
    ("健身", "%E5%81%A5%E8%BA%AB"),
    ("人妖", "%E4%BA%BA%E5%A6%96"),
    ("老师", "%E8%80%81%E5%B8%88"),
    ("北条麻妃", "%E5%8C%97%E6%9D%A1%E9%BA%BB%E5%A6%83"),
    ("儿子", "%E5%84%BF%E5%AD%90"),
    ("獸姦", "%E7%8D%B8%E5%A7%A6"),
    ("cos", "cos"),
    ("催眠", "%E5%82%AC%E7%9C%A0"),
    ("高跟", "%E9%AB%98%E8%B7%9F"),
    ("小阿姨", "%E5%B0%8F%E9%98%BF%E5%A7%A8"),
    ("黑丝", "%E9%BB%91%E4%B8%9D"),
    ("处男", "%E5%A4%84%E7%94%B7"),
    ("吞精", "%E5%90%9E%E7%B2%BE"),
    ("跳蛋", "%E8%B7%B3%E8%9B%8B"),
    ("动漫", "%E5%8A%A8%E6%BC%AB"),
    ("后妈", "%E5%90%8E%E5%A6%88"),
    ("和奸", "%E5%92%8C%E5%A5%B8")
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
        self._cookies = {}
        self._cookie_ready = False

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
        if base.endswith("/index.php"):
            base = base[:-10]
        d = (ext.get("dir") or "").strip()
        if d:
            self.dir = d if d.startswith("/") else "/" + d
        self.base = base or SITE
        self._cookies = {}
        self._cookie_ready = False
        return None

    def isVideoFormat(self, url):
        return bool(url and re.search(r"\.(m3u8|mp4|flv)(\?|$)", url, re.I))

    def manualVideoCheck(self):
        return False

    # ------------------------------------------------------------ 网络
    def _init_cookie(self):
        if self._cookie_ready:
            return
        self._cookie_ready = True
        self._cookies = {}
        try:
            data = urllib.parse.urlencode({"source": "/"}).encode("utf-8")
            headers = {
                "User-Agent": UA,
                "Referer": self.base + "/",
                "X-Requested-With": "XMLHttpRequest",
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            }
            req = urllib.request.Request(
                self.base + "/ajax.php?action=robot_verify", data=data, headers=headers)
            kw = {"timeout": 15}
            if CTX is not None:
                kw["context"] = CTX
            with urllib.request.urlopen(req, **kw) as resp:
                for s in (resp.headers.get_all("Set-Cookie") or []):
                    kv = s.split(";")[0].strip()
                    if "=" in kv:
                        k, v = kv.split("=", 1)
                        self._cookies[k.strip()] = v.strip()
        except Exception:
            pass
        if not self._cookies:
            self._cookies["c6s_RobotVerify"] = "1"

    def _cookie_head(self):
        self._init_cookie()
        return "; ".join("%s=%s" % (k, v) for k, v in self._cookies.items())

    def _url(self, path):
        if path.startswith("http"):
            return path
        if path == "":
            return self.base + self.dir
        if not path.startswith("/"):
            path = "/" + path
        return self.base + self.dir + path

    def _raw(self, url, timeout=20, use_cookie=True):
        headers = {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": self.base + "/",
        }
        if use_cookie:
            headers["Cookie"] = self._cookie_head()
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
        r'<a href="[^"]*?/vod/detail/id/(\d+)\.html"[^>]*>\s*'
        r'<img[^>]*data-src="([^"]+)"[^>]*>\s*'
        r'<span class="title">(.*?)</span>\s*</a>'
        r'(?:\s*<span class="views">(.*?)</span>\s*'
        r'<span class="duration">(.*?)</span>)?',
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
                "vod_remarks": _txt(m.group(5) or ""),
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
        m = re.search(r'var\s+urls\s*=\s*"([^"]+)"', html)
        if not m:
            m = re.search(r"urls\s*=\s*['\"]([^'\"]+)['\"]", html)
        if m:
            url = m.group(1).replace("\\/", "/")

        area = ""
        m = re.search(
            r'<div class="keywords">\s*<a href="[^"]*?/vod/type/id/\d+\.html"[^>]*>(.*?)</a>',
            html, re.S)
        if m:
            area = _txt(m.group(1))

        play_url = ""
        if url:
            play_url = "%s$%s" % (title.replace("$", " ").replace("#", " "), url)

        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": "",
            "vod_year": "",
            "vod_area": area,
            "vod_remarks": "HD" if url else "",
            "vod_actor": "",
            "vod_director": "",
            "vod_content": ("分类：" + area) if area else title,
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
            text = self._raw(url, timeout=12, use_cookie=False)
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
    c1 = s.categoryContent("cat-9727", 1, False, {})
    print("分类页条数:", len(c1.get("list") or []), "总页:", c1.get("pagecount"))
    print("分类第一条:", (c1.get("list") or [{}])[0].get("vod_name"))
    c2 = s.categoryContent("cat-9727", 2, False, {})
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
