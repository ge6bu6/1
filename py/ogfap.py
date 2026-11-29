# coding: utf-8
# OGFAP (ogfap.com) - FongMi/TVBox 爬虫优化兼容版
import json
import sys
import time

# 兼容各种 TVbox/FongMi/猫影视 Python 内核的 Base 类导入路径
try:
    from base.spider import Spider as BaseSpider
except Exception:
    try:
        import spider
        BaseSpider = spider.Spider
    except Exception:
        class BaseSpider(object):
            def fetch(self, url, headers=None, timeout=10):
                pass
            def log(self, msg):
                pass


class Spider(BaseSpider):
    API = "https://apin.ogfap.com/v2"
    CDN = "https://xcdn.tv/cdn/production/media"
    SHARD = "0312"            # 实测所有视频同一生产分片

    VIDS_PER_CARD = 100       # 每个合集约 100 条
    CARDS_PER_PAGE = 12       # 分类页每页展示多少张"合集"卡
    SEP = "::"

    UA = ("Mozilla/5.0 (Linux; Android 13; 2201122C) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")

    # 标签即分类
    TAGS = [
        ("🔥 热门", "porn"), ("素人 Amateur", "amateur"), ("青春 Teen", "teen"),
        ("TikTok", "xxxtik"), ("美乳 Tits", "tits"), ("Boobs", "boobs"),
        ("巨乳 HugeTits", "huge-tits"), ("大奶 BigTits", "big-tits"), ("美臀 BigAss", "big-ass"),
        ("翘臀 Ass", "ass"), ("后入 Doggystyle", "doggystyle"), ("口交 Blowjob", "blowjob"),
        ("金发 Blonde", "blonde"), ("褐发 Brunette", "brunette"), ("可爱 Cute", "cute"),
        ("小只马 Petite", "petite"), ("Pussy", "pussy"), ("POV", "pov"),
        ("户外 Public", "public"), ("自拍 Homemade", "homemade"), ("露出 Flashing", "flashing"),
        ("真实少女 RealGirls", "realgirls"), ("BBC", "bbc"), ("大屌 BigDick", "big-dick"),
        ("颜射 Cumshot", "cumshot"), ("性感 Sexy", "sexy"), ("Babe", "babe"), ("Sex", "sex"),
    ]

    def getName(self):
        return "OGFAP"

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        return ".mp4" in url or ".m3u8" in url

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return ""

    def liveContent(self, url):
        return ""

    def action(self, action):
        return ""

    def localProxy(self, param):
        return [200, "text/plain", ""]

    # ------------------------------------------------------------------ init
    def init(self, extend=""):
        self.headers = {
            "User-Agent": self.UA,
            "Accept": "application/json",
            "Origin": "https://ogfap.com",
            "Referer": "https://ogfap.com/",
        }

    # --------------------------------------------------------------- net
    def _api(self, path, retries=1, timeout=8):
        for attempt in range(retries + 1):
            try:
                r = self.fetch(self.API + path, headers=self.headers, timeout=timeout)
                txt = ""
                if isinstance(r, str):
                    txt = r
                elif hasattr(r, "text") and r.text:
                    txt = r.text
                elif hasattr(r, "content") and r.content:
                    txt = r.content.decode("utf-8", "ignore")

                if txt:
                    return json.loads(txt)
            except Exception as e:
                pass
            if attempt < retries:
                time.sleep(0.3)
        return None

    def _posts(self, tag, limit, cursor=""):
        tag = (tag or "").strip().lower().replace(" ", "-")
        path = "/post/by-tag-random?cursor=%s&limit=%d&key=&tag=%s" % (cursor, limit, tag)
        j = self._api(path)
        if isinstance(j, dict) and isinstance(j.get("posts"), list):
            return j["posts"]
        return []

    # --------------------------------------------------------------- urls
    def _stream(self, uid):
        return "%s/%s/%s/master.m3u8" % (self.CDN, self.SHARD, uid)

    def _preview(self, uid):
        return "%s/%s/%s/preview.mp4" % (self.CDN, self.SHARD, uid)

    def _thumb(self, uid):
        return "%s/%s/%s/thumbnail.webp" % (self.CDN, self.SHARD, uid)

    def _clean(self, s):
        s = (s or "").replace("#", " ").replace("$", " ").replace("\n", " ").replace("\r", " ")
        return s.strip()

    def _label(self, slug):
        for n, s in self.TAGS:
            if s == slug:
                return n
        return slug

    def _style(self):
        return {"type": "rect", "ratio": 0.75}

    def _pack(self, tag, k):
        return self.SEP.join([tag, str(k)])

    # --------------------------------------------------------------- home
    def homeContent(self, filter):
        classes = [{"type_id": s, "type_name": n} for n, s in self.TAGS]
        result = {"class": classes, "filters": {}}
        try:
            result["list"] = self.homeVideoContent().get("list", [])
        except Exception:
            result["list"] = []
        return result

    def homeVideoContent(self):
        # 优化核心：首页绝不能循环拉取12次API导致超时卡死。
        # 这里一次请求默认拉取热门标签的封面，快速填充首页，瞬间秒开！
        cards = []
        try:
            first_slug = self.TAGS[0][1]
            covers = self._posts(first_slug, 12)
            for i, (n, s) in enumerate(self.TAGS[:12]):
                pic = self._thumb(covers[i]["uid"]) if (covers and i < len(covers)) else ""
                cards.append({
                    "vod_id": self._pack(s, 0),
                    "vod_name": n,
                    "vod_pic": pic,
                    "vod_remarks": "刷短视频 · 约%d条" % self.VIDS_PER_CARD,
                    "vod_tag": "",
                    "style": self._style(),
                })
        except Exception:
            pass
        return {"list": cards}

    # --------------------------------------------------------------- category
    def _cards(self, tag, pg):
        start = (pg - 1) * self.CARDS_PER_PAGE
        covers = self._posts(tag, self.CARDS_PER_PAGE)
        cards = []
        label = self._label(tag)
        for i in range(self.CARDS_PER_PAGE):
            k = start + i
            pic = self._thumb(covers[i]["uid"]) if (covers and i < len(covers)) else ""
            cards.append({
                "vod_id": self._pack(tag, k),
                "vod_name": "%s 第%d辑" % (label, k + 1),
                "vod_pic": pic,
                "vod_remarks": "刷短视频 · 约%d条" % self.VIDS_PER_CARD,
                "vod_tag": "",
                "style": self._style(),
            })
        return cards

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        cards = self._cards(str(tid), pg)
        return {
            "list": cards,
            "page": pg,
            "pagecount": 99,
            "limit": self.CARDS_PER_PAGE,
            "total": 99 * self.CARDS_PER_PAGE,
        }

    # --------------------------------------------------------------- detail
    def detailContent(self, ids):
        vid = ids[0]
        parts = vid.split(self.SEP)
        tag = parts[0]
        label = self._label(tag)
        posts = self._posts(tag, self.VIDS_PER_CARD)

        eps, seen, first_pic = [], set(), ""
        for p in posts:
            uid = p.get("uid")
            if not uid or uid in seen:
                continue
            seen.add(uid)
            if not first_pic:
                first_pic = self._thumb(uid)
            title = self._clean(p.get("description", "")) or uid
            eps.append("%03d. %s$%s" % (len(eps) + 1, title[:24], uid))
        if not eps:
            eps = ["暂无$"]

        vod = {
            "vod_id": vid,
            "vod_name": "%s 合集" % label,
            "vod_pic": first_pic,
            "vod_remarks": "共 %d 条短视频" % len(eps),
            "vod_content": "逐集/下一集连续观看，共 %d 条竖屏短视频。" % len(eps),
            "vod_play_from": "OGFAP",
            "vod_play_url": "#".join(eps),
        }
        return {"list": [vod]}

    # --------------------------------------------------------------- search
    def searchContent(self, key, quick, pg="1"):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        slug = (key or "").strip().lower().replace(" ", "-")
        cards = self._cards(slug, pg)
        return {
            "list": cards,
            "page": pg,
            "pagecount": 99,
            "limit": self.CARDS_PER_PAGE,
            "total": 99 * self.CARDS_PER_PAGE,
        }

    # --------------------------------------------------------------- player
    def playerContent(self, flag, id, vipFlags):
        # 兼容性最好的是直接传标准 dict
        hdr = {"User-Agent": self.UA}
        if not id:
            return {"parse": 0, "url": "", "header": hdr}
        if id.startswith("http"):
            return {"parse": 0, "url": id, "header": hdr}
        # uid 返回 master.m3u8 有声正片
        return {"parse": 0, "url": self._stream(id), "header": hdr}