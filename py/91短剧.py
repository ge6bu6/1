# -*- coding: utf-8 -*-
# TVBox py 插件：91短剧（91miduanju1.919105.xyz/site）
# 首页最新 + 全部最新 + 70 个主分类 + 150 个热门标签，分类名全中文
# 页面用 base64 套壳，插件内部自动拆包；详情页 -> 播放页 episodes 数组里是 m3u8 直链
# 用法：把本文件放进 /sdcard/TVBox/spider/，配置里 api 指向它（type=3）
# 换域名不用改代码：配置里 ext 填 {"base":"https://新域名"}，路径变了再加 {"dir":"/site"}

import sys
import json
import re
import ssl
import time
import base64
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

SITE = "https://91miduanju1.919105.xyz"
DIR = "/site"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

PLAY_FROM = "91短剧"
HOME_LIMIT = 40
SITE_NAME = "91短剧"

# ---------------- 70 个主分类（站点导航，运行时也会从首页重抓） ----------------
CATS = [
    ("list-116", "AI短剧"),
    ("list-60", "91视频"),
    ("list-68", "91制片厂"),
    ("list-1", "国产厂牌"),
    ("list-80", "日韩精品"),
    ("list-85", "巨乳尤物"),
    ("list-83", "人妻系列"),
    ("list-86", "自慰系列"),
    ("list-90", "制服诱惑"),
    ("list-91", "日韩无码"),
    ("list-81", "国产主播"),
    ("list-82", "强奸乱伦"),
    ("list-88", "群P换妻"),
    ("list-89", "教师学生"),
    ("list-92", "口交视频"),
    ("list-95", "颜值正义"),
    ("list-96", "颜射系列"),
    ("list-97", "吃瓜黑料"),
    ("list-98", "SM重味"),
    ("list-99", "直播裸聊"),
    ("list-100", "酒店探花"),
    ("list-101", "国产传媒"),
    ("list-102", "欧美劲爆"),
    ("list-105", "熟女少妇"),
    ("list-107", "伦理影片"),
    ("list-108", "撸管必看"),
    ("list-109", "学生空姐"),
    ("list-111", "野战车震"),
    ("list-112", "家庭乱伦"),
    ("list-113", "偷情少妇"),
    ("list-114", "百合女同"),
    ("list-61", "麻豆视频"),
    ("list-62", "成人头条"),
    ("list-63", "蜜桃传媒"),
    ("list-64", "皇家华人"),
    ("list-65", "星空传媒"),
    ("list-66", "精东影业"),
    ("list-67", "海角社区"),
    ("list-69", "乌鸦传媒"),
    ("list-70", "兔子先生"),
    ("list-71", "杏吧原创"),
    ("list-72", "玩偶姐姐"),
    ("list-73", "mini传媒"),
    ("list-74", "天美传媒"),
    ("list-75", "大象传媒"),
    ("list-76", "萝莉社"),
    ("list-78", "糖心Vlog"),
    ("list-79", "性视界"),
    ("list-2", "SM调教"),
    ("list-3", "强奸迷奸"),
    ("list-5", "丝袜制服"),
    ("list-6", "网曝黑料"),
    ("list-7", "主播网红"),
    ("list-8", "自拍偷拍"),
    ("list-9", "素人特摄"),
    ("list-10", "无码高清"),
    ("list-11", "经典有码"),
    ("list-12", "性感网红"),
    ("list-13", "激情H漫"),
    ("list-14", "学生萝莉"),
    ("list-15", "伦理三级"),
    ("list-16", "日韩精选"),
    ("list-17", "国产精选"),
    ("list-18", "欧美精选"),
    ("list-19", "VR专区"),
    ("list-20", "中文字幕"),
    ("list-21", "口交自慰"),
    ("list-23", "群交多P"),
    ("list-24", "重口调教"),
    ("list-25", "AI换脸"),
]

# ---------------- 150 个热门标签（站内按片量排前排，实测都有内容） ----------------
HOT_TAGS = [
    ("巨乳", "%E5%B7%A8%E4%B9%B3"),
    ("极品", "%E6%9E%81%E5%93%81"),
    ("传媒", "%E4%BC%A0%E5%AA%92"),
    ("美女", "%E7%BE%8E%E5%A5%B3"),
    ("啪啪", "%E5%95%AA%E5%95%AA"),
    ("性爱", "%E6%80%A7%E7%88%B1"),
    ("人妻", "%E4%BA%BA%E5%A6%BB"),
    ("女神", "%E5%A5%B3%E7%A5%9E"),
    ("流出", "%E6%B5%81%E5%87%BA"),
    ("女友", "%E5%A5%B3%E5%8F%8B"),
    ("性感", "%E6%80%A7%E6%84%9F"),
    ("高潮", "%E9%AB%98%E6%BD%AE"),
    ("男友", "%E7%94%B7%E5%8F%8B"),
    ("少妇", "%E5%B0%91%E5%A6%87"),
    ("调教", "%E8%B0%83%E6%95%99"),
    ("酒店", "%E9%85%92%E5%BA%97"),
    ("抽插", "%E6%8A%BD%E6%8F%92"),
    ("鸡巴", "%E9%B8%A1%E5%B7%B4"),
    ("反差", "%E5%8F%8D%E5%B7%AE"),
    ("探花", "%E6%8E%A2%E8%8A%B1"),
    ("妹子", "%E5%A6%B9%E5%AD%90"),
    ("无套", "%E6%97%A0%E5%A5%97"),
    ("母狗", "%E6%AF%8D%E7%8B%97"),
    ("激情", "%E6%BF%80%E6%83%85"),
    ("AV", "AV"),
    ("身材", "%E8%BA%AB%E6%9D%90"),
    ("泄密", "%E6%B3%84%E5%AF%86"),
    ("后入", "%E5%90%8E%E5%85%A5"),
    ("自慰", "%E8%87%AA%E6%85%B0"),
    ("内射", "%E5%86%85%E5%B0%84"),
    ("中出", "%E4%B8%AD%E5%87%BA"),
    ("黑丝", "%E9%BB%91%E4%B8%9D"),
    ("口交", "%E5%8F%A3%E4%BA%A4"),
    ("做爱", "%E5%81%9A%E7%88%B1"),
    ("诱惑", "%E8%AF%B1%E6%83%91"),
    ("女子", "%E5%A5%B3%E5%AD%90"),
    ("妹妹", "%E5%A6%B9%E5%A6%B9"),
    ("SEX", "SEX"),
    ("露脸", "%E9%9C%B2%E8%84%B8"),
    ("清纯", "%E6%B8%85%E7%BA%AF"),
    ("乱伦", "%E4%B9%B1%E4%BC%A6"),
    ("淫荡", "%E6%B7%AB%E8%8D%A1"),
    ("美少女", "%E7%BE%8E%E5%B0%91%E5%A5%B3"),
    ("爆操", "%E7%88%86%E6%93%8D"),
    ("老公", "%E8%80%81%E5%85%AC"),
    ("姐姐", "%E5%A7%90%E5%A7%90"),
    ("少女", "%E5%B0%91%E5%A5%B3"),
    ("射精", "%E5%B0%84%E7%B2%BE"),
    ("肉棒", "%E8%82%89%E6%A3%92"),
    ("麻豆", "%E9%BA%BB%E8%B1%86"),
    ("中文字幕", "%E4%B8%AD%E6%96%87%E5%AD%97%E5%B9%95"),
    ("海角", "%E6%B5%B7%E8%A7%92"),
    ("社区", "%E7%A4%BE%E5%8C%BA"),
    ("刺激", "%E5%88%BA%E6%BF%80"),
    ("漂亮", "%E6%BC%82%E4%BA%AE"),
    ("自拍", "%E8%87%AA%E6%8B%8D"),
    ("各种", "%E5%90%84%E7%A7%8D"),
    ("精液", "%E7%B2%BE%E6%B6%B2"),
    ("老婆", "%E8%80%81%E5%A9%86"),
    ("3P", "3P"),
    ("偷情", "%E5%81%B7%E6%83%85"),
    ("勾引", "%E5%8B%BE%E5%BC%95"),
    ("国产", "%E5%9B%BD%E4%BA%A7"),
    ("高颜值", "%E9%AB%98%E9%A2%9C%E5%80%BC"),
    ("屁股", "%E5%B1%81%E8%82%A1"),
    ("制服", "%E5%88%B6%E6%9C%8D"),
    ("映画", "%E6%98%A0%E7%94%BB"),
    ("骚货", "%E9%AA%9A%E8%B4%A7"),
    ("学生", "%E5%AD%A6%E7%94%9F"),
    ("真实", "%E7%9C%9F%E5%AE%9E"),
    ("女孩", "%E5%A5%B3%E5%AD%A9"),
    ("NTR", "NTR"),
    ("小姐姐", "%E5%B0%8F%E5%A7%90%E5%A7%90"),
    ("骑乘", "%E9%AA%91%E4%B9%98"),
    ("淫乱", "%E6%B7%AB%E4%B9%B1"),
    ("誘惑", "%E8%AA%98%E6%83%91"),
    ("一个", "%E4%B8%80%E4%B8%AA"),
    ("性交", "%E6%80%A7%E4%BA%A4"),
    ("白虎", "%E7%99%BD%E8%99%8E"),
    ("美乳", "%E7%BE%8E%E4%B9%B3"),
    ("可爱", "%E5%8F%AF%E7%88%B1"),
    ("小穴", "%E5%B0%8F%E7%A9%B4"),
    ("颜值", "%E9%A2%9C%E5%80%BC"),
    ("约炮", "%E7%BA%A6%E7%82%AE"),
    ("玩弄", "%E7%8E%A9%E5%BC%84"),
    ("情侣", "%E6%83%85%E4%BE%A3"),
    ("性欲", "%E6%80%A7%E6%AC%B2"),
    ("奶子", "%E5%A5%B6%E5%AD%90"),
    ("偷拍", "%E5%81%B7%E6%8B%8D"),
    ("网红", "%E7%BD%91%E7%BA%A2"),
    ("直播", "%E7%9B%B4%E6%92%AD"),
    ("一起", "%E4%B8%80%E8%B5%B7"),
    ("情趣", "%E6%83%85%E8%B6%A3"),
    ("糖心", "%E7%B3%96%E5%BF%83"),
    ("粉嫩", "%E7%B2%89%E5%AB%A9"),
    ("大学生", "%E5%A4%A7%E5%AD%A6%E7%94%9F"),
    ("妻子", "%E5%A6%BB%E5%AD%90"),
    ("按摩", "%E6%8C%89%E6%91%A9"),
    ("痴女", "%E7%97%B4%E5%A5%B3"),
    ("自己", "%E8%87%AA%E5%B7%B1"),
    ("学妹", "%E5%AD%A6%E5%A6%B9"),
    ("熟女", "%E7%86%9F%E5%A5%B3"),
    ("素人", "%E7%B4%A0%E4%BA%BA"),
    ("疯狂", "%E7%96%AF%E7%8B%82"),
    ("哥哥", "%E5%93%A5%E5%93%A5"),
    ("姿势", "%E5%A7%BF%E5%8A%BF"),
    ("喜欢", "%E5%96%9C%E6%AC%A2"),
    ("老师", "%E8%80%81%E5%B8%88"),
    ("Vlog.", "Vlog."),
    ("学生妹", "%E5%AD%A6%E7%94%9F%E5%A6%B9"),
    ("蜜桃", "%E8%9C%9C%E6%A1%83"),
    ("呻吟", "%E5%91%BB%E5%90%9F"),
    ("私拍", "%E7%A7%81%E6%8B%8D"),
    ("精品", "%E7%B2%BE%E5%93%81"),
    ("插入", "%E6%8F%92%E5%85%A5"),
    ("萝莉", "%E8%90%9D%E8%8E%89"),
    ("大奶", "%E5%A4%A7%E5%A5%B6"),
    ("丝袜", "%E4%B8%9D%E8%A2%9C"),
    ("時間", "%E6%99%82%E9%96%93"),
    ("服务", "%E6%9C%8D%E5%8A%A1"),
    ("嫂子", "%E5%AB%82%E5%AD%90"),
    ("完美", "%E5%AE%8C%E7%BE%8E"),
    ("床上", "%E5%BA%8A%E4%B8%8A"),
    ("直接", "%E7%9B%B4%E6%8E%A5"),
    ("男人", "%E7%94%B7%E4%BA%BA"),
    ("爆乳", "%E7%88%86%E4%B9%B3"),
    ("猛操", "%E7%8C%9B%E6%93%8D"),
    ("模特", "%E6%A8%A1%E7%89%B9"),
    ("外围", "%E5%A4%96%E5%9B%B4"),
    ("系列", "%E7%B3%BB%E5%88%97"),
    ("新人", "%E6%96%B0%E4%BA%BA"),
    ("露出", "%E9%9C%B2%E5%87%BA"),
    ("妈妈", "%E5%A6%88%E5%A6%88"),
    ("主动", "%E4%B8%BB%E5%8A%A8"),
    ("御姐", "%E5%BE%A1%E5%A7%90"),
    ("完全", "%E5%AE%8C%E5%85%A8"),
    ("小哥", "%E5%B0%8F%E5%93%A5"),
    ("全程", "%E5%85%A8%E7%A8%8B"),
    ("爸爸", "%E7%88%B8%E7%88%B8"),
    ("户外", "%E6%88%B7%E5%A4%96"),
    ("享受", "%E4%BA%AB%E5%8F%97"),
    ("无码", "%E6%97%A0%E7%A0%81"),
    ("绿帽", "%E7%BB%BF%E5%B8%BD"),
    ("OL", "OL"),
    ("眼镜", "%E7%9C%BC%E9%95%9C"),
    ("骚穴", "%E9%AA%9A%E7%A9%B4"),
    ("Her", "Her"),
    ("两个", "%E4%B8%A4%E4%B8%AA"),
    ("曝光", "%E6%9B%9D%E5%85%89"),
    ("波多野", "%E6%B3%A2%E5%A4%9A%E9%87%8E"),
]


def _txt(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    s = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    s = s.replace("&quot;", '"').replace("&#39;", "'").replace("&nbsp;", " ")
    return s.strip()


class Spider(BaseSpider):

    def __init__(self):
        self.base = SITE
        self.dir = DIR
        self.extend = ""
        self._cache = {}

    # ------------------------------------------------------------ 基础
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
        if base.endswith("/site"):
            self.dir = "/site"
            base = base[:-5]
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
        if not path.startswith("/"):
            path = "/" + path
        return self.base + self.dir + path

    def _raw(self, url, timeout=20, encoding="identity"):
        headers = {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept-Encoding": encoding,
            "Referer": self.base + self.dir + "/",
        }
        ctx = None
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
        except Exception:
            ctx = None
        req = urllib.request.Request(url, headers=headers)
        kw = {"timeout": timeout}
        if ctx is not None:
            kw["context"] = ctx
        with urllib.request.urlopen(req, **kw) as resp:
            return resp.read().decode("utf-8", "ignore")

    def _get(self, path, timeout=20, retry=2):
        url = self._url(path)
        if url in self._cache:
            return self._cache[url]
        text = ""
        for i in range(retry + 1):
            try:
                text = self._raw(url, timeout=timeout)
                if text:
                    break
            except Exception:
                if i >= retry:
                    return ""
                time.sleep(0.5 * (i + 1))
        if not text:
            return ""
        html = self._unpack(text)
        if len(self._cache) > 80:
            self._cache.clear()
        self._cache[url] = html
        return html

    # ------------------------------------------------------------ 解析
    def _unpack(self, html):
        m = re.search(r'id="render-payload"[^>]*>(.*?)</script>', html, re.S)
        if not m:
            return html
        try:
            payload = json.loads(m.group(1).strip())
        except Exception:
            return html
        if payload.get("mode") != "base64":
            return html
        try:
            return base64.b64decode(payload.get("data") or "").decode("utf-8", "ignore")
        except Exception:
            return html

    def _card(self, html):
        out = []
        seen = {}
        for m in re.finditer(
                r'<a[^>]+href="(?:[^"]*?)/site/video-(\d+)\.html"[^>]*>(.*?)</a>',
                html, re.S):
            vid, inner = m.group(1), m.group(2)
            if vid in seen:
                continue
            pic = re.search(r'<img[^>]+src="([^"]+)"', inner)
            t = re.search(r"<h3[^>]*>(.*?)</h3>", inner, re.S)
            title = _txt(t.group(1)) if t else ""
            if not title:
                alt = re.search(r'<img[^>]+alt="([^"]*)"', inner)
                title = _txt(alt.group(1)) if alt else ""
            title = re.sub(r"^[《【\[]+|[》】\]]+$", "", title).strip()
            if not title:
                continue
            seen[vid] = 1
            out.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": pic.group(1) if pic else "",
                "vod_remarks": "",
            })
        return out

    def _main_region(self, html):
        seg = html
        m = re.search(r"<!--\s*视频列表\s*-->", html)
        if m:
            seg = html[m.start():]
        m2 = re.search(r'aria-label="分页导航"', seg)
        if m2:
            seg = seg[:m2.start() + 30]
        else:
            m3 = re.search(r'<section class="neon-shelf"', seg)
            if m3:
                seg = seg[:m3.start()]
        return seg

    def _list(self, html):
        return self._card(self._main_region(html))

    def _maxpage(self, html, prefix):
        pgs = []
        for x in re.findall(re.escape(prefix) + r"(\d+)\.html", html):
            try:
                pgs.append(int(x))
            except Exception:
                pass
        return max(pgs) if pgs else 1

    def _total(self, html):
        m = re.search(r"共\s*([\d,]+)\s*条", html)
        if m:
            try:
                return int(m.group(1).replace(",", ""))
            except Exception:
                return 0
        return 0

    def _nav_cats(self, html):
        nav = re.search(r'<nav id="category-navigation".*?</nav>', html, re.S)
        if not nav:
            return []
        out = []
        for m in re.finditer(
                r'<a[^>]+href="[^"]*?/site/list-(\d+)\.html"[^>]*>([^<]*)</a>',
                nav.group(0)):
            name = _txt(m.group(2))
            if name:
                out.append(("list-" + m.group(1), name))
        return out

    def _classes(self, nav=None):
        cats = nav if nav else CATS
        cls = [{"type_id": "home", "type_name": "🔥 首页最新"},
               {"type_id": "new", "type_name": "🆕 全部最新"}]
        for tid, name in cats:
            cls.append({"type_id": tid, "type_name": name})
        for name, slug in HOT_TAGS:
            cls.append({"type_id": "tag-" + slug, "type_name": "🏷 " + name})
        return cls

    def _eps(self, path):
        html = self._get(path)
        if not html:
            return []
        m = re.search(r"var\s+episodes\s*=\s*(\[.*?\]);", html, re.S)
        if not m:
            return []
        raw = m.group(1)
        arr = None
        try:
            arr = json.loads(raw)
        except Exception:
            try:
                arr = json.loads(raw.replace("\\/", "/"))
            except Exception:
                arr = None
        if arr is None:
            urls = re.findall(r'"url"\s*:\s*"([^"]+)"', raw)
            arr = [{"name": "第%d集" % (i + 1), "url": u.replace("\\/", "/")}
                   for i, u in enumerate(urls)]
        out = []
        for i, e in enumerate(arr):
            if not isinstance(e, dict):
                continue
            u = (e.get("url") or "").replace("\\/", "/").strip()
            if not u:
                continue
            nm = _txt(str(e.get("name") or "")) or ("第%d集" % (i + 1))
            out.append({"name": nm, "url": u})
        return out

    # ------------------------------------------------------------ 接口
    def homeContent(self, filter=False):
        classes = self._classes()
        vods = []
        home = self._get("/")
        if home:
            nav = self._nav_cats(home)
            if nav:
                classes = self._classes(nav)
            vods = self._card(home)[:HOME_LIMIT]
        return {"class": classes, "filters": {}, "list": vods}

    def homeVideoContent(self):
        home = self._get("/")
        return {"list": self._card(home)[:HOME_LIMIT]} if home else {"list": []}

    def categoryContent(self, tid, pg, filter=False, extend=""):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        tid = str(tid or "")
        if tid in ("home", "tag-root"):
            vods = self._card(self._get("/"))[:HOME_LIMIT]
            n = len(vods) or 1
            return {"page": 1, "pagecount": 1, "limit": n, "total": len(vods), "list": vods}

        if tid.startswith("list-") or tid == "new":
            cid = "0" if tid == "new" else tid[5:]
            path = "/list-%s.html" % cid if pg == 1 else "/list-%s-page-%d.html" % (cid, pg)
            prefix = "/site/list-%s-page-" % cid
        elif tid.startswith("tag-"):
            slug = tid[4:]
            path = "/tag-%s.html" % slug if pg == 1 else "/tag-%s-page-%d.html" % (slug, pg)
            prefix = "/site/tag-%s-page-" % slug
        else:
            return {"page": pg, "pagecount": pg, "limit": 0, "total": 0, "list": []}

        html = self._get(path)
        if not html:
            return {"page": pg, "pagecount": pg, "limit": 0, "total": 0, "list": []}
        vods = self._list(html)
        maxp = self._maxpage(html, prefix)
        total = self._total(html) or maxp * (len(vods) or 1)
        return {"page": pg, "pagecount": maxp, "limit": len(vods) or 1,
                "total": total, "list": vods}

    def detailContent(self, ids):
        vid = str(ids[0]) if ids else ""
        vid = re.sub(r"[^\d]", "", vid) or vid
        html = self._get("/video-%s.html" % vid)
        if not html:
            return {"list": []}

        title = ""
        m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        if m:
            title = _txt(m.group(1))
        title = re.sub(r"^[《【\[]+|[》】\]]+$", "", title).strip()

        pic = ""
        m = re.search(r'<img\s+src="([^"]+)"[^>]*class="\s*w-full\s+aspect-video', html, re.S)
        if m:
            pic = m.group(1)

        # 简介
        content = ""
        i = html.find("neon-description-panel")
        if i > 0:
            j = html.find(">", i)
            k = html.find("</section>", j + 1)
            if j > 0 and k > j:
                body = re.sub(r"<h2.*?</h2>", " ", html[j + 1:k], flags=re.S)
                content = _txt(body)
        if len(content) < 4:
            m = re.search(r"<!--\s*视频简介\s*-->(.*?)</section>", html, re.S)
            if m:
                content = _txt(m.group(1))
        content = re.sub(r"^[\s\"'>]+", "", content or "")
        content = re.sub(r"^视频简介\s*", "", content).strip()

        # 标签
        tags = []
        m = re.search(r"<!--\s*标签\s*-->(.*?)</section>", html, re.S)
        if m:
            for tm in re.finditer(r'/site/tag-[^"]+"[^>]*>\s*([^<]{1,20})\s*<', m.group(1)):
                t = _txt(tm.group(1))
                if t and t not in tags:
                    tags.append(t)
        area = "、".join(tags[:10])

        # 播放：详情页 → 播放页 episodes 数组
        pm = re.search(r'href="[^"]*?/site/play-(\d+)[^"]*"', html)
        pid = pm.group(1) if pm else vid
        eps = self._eps("/play-%s.html" % pid)
        if not eps and pid != vid:
            eps = self._eps("/play-%s.html" % vid)

        play_url = ""
        if eps:
            parts = []
            for e in eps:
                nm = e["name"].replace("$", " ").replace("#", " ")
                u = e["url"].replace("$", "%24").replace("#", "%23")
                parts.append("%s$%s" % (nm, u))
            play_url = "#".join(parts)

        if not content:
            bits = []
            if area:
                bits.append("标签：" + area)
            m = re.search(r"分类：\s*([^<\n]{1,20})", html)
            if m:
                bits.append("分类：" + _txt(m.group(1)))
            if len(eps) > 1:
                bits.append("共%d集" % len(eps))
            content = "｜".join(bits)

        vod = {
            "vod_id": vid,
            "vod_name": title or ("视频 " + vid),
            "vod_pic": pic,
            "vod_year": "",
            "vod_area": area,
            "vod_remarks": ("共%d集" % len(eps)) if len(eps) > 1 else "HD",
            "vod_actor": "",
            "vod_director": "",
            "vod_content": content,
            "vod_play_from": PLAY_FROM,
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    def searchContent(self, key, quick=False, pg="1"):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        key = str(key or "").strip()
        q = urllib.parse.quote(key, safe="")
        path = "/search-%s.html" % q
        if pg > 1:
            path = "/search-%s-page-%d.html" % (q, pg)
        html = self._get(path)
        if not html:
            return {"list": [], "page": pg}
        return {"list": self._list(html), "page": pg}

    def searchContentQuick(self, key, quick=False, pg="1"):
        return self.searchContent(key, quick, pg)

    def playerContent(self, flag, id, vipFlags=None):
        url = (id or "").replace("\\/", "/").strip()
        header = {"User-Agent": UA}
        try:
            m3u8 = self._raw(url, timeout=12)
            if m3u8 and "#EXT-X-STREAM-INF" in m3u8:
                best = self._best(m3u8, url)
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
    c2 = s.categoryContent("list-116", 1, False, {})
    print("分类页条数:", len(c2.get("list") or []), "总页:", c2.get("pagecount"),
          "总数:", c2.get("total"))
    print("第一条:", (c2.get("list") or [{}])[0].get("vod_name"))
    c3 = s.categoryContent("list-116", 2, False, {})
    print("第2页条数:", len(c3.get("list") or []))
    tg = s.categoryContent("tag-%E5%B7%A8%E4%B9%B3", 1, False, {})
    print("标签页条数:", len(tg.get("list") or []), "总页:", tg.get("pagecount"))
    sr = s.searchContent("学生", False, 1)
    print("搜索条数:", len(sr.get("list") or []))
    if c2.get("list"):
        d = s.detailContent([c2["list"][0]["vod_id"]])
        v = d["list"][0]
        print("详情:", v["vod_name"], "| 集数:", v["vod_play_url"].count("#") + 1)
        print("播放地址:", v["vod_play_url"][:120])
        p = s.playerContent(PLAY_FROM, v["vod_play_url"].split("$")[1].split("#")[0], None)
        print("播放:", p["url"][:100])
