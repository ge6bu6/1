import base64
import json
import random
import re
import time
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote, urljoin
from base.spider import Spider

try:
    from Crypto.Cipher import AES
    from Crypto.Util.Padding import unpad
    _HAS_CRYPTO = True
except Exception:
    _HAS_CRYPTO = False

class Spider(Spider):
    def getName(self):
        return "91JAV"
    def init(self, extend=""):
        self.name = "91JAV"
        self.host = "https://cabin.zbywlcc.com"
        self.backup_hosts = ["https://born.zbywlcc.com", "https://d1nqsse6ono4lc.cloudfront.net"]
        self.shield = []
        self.readmes = ["https://gitlab.com/91jav3/DZ/-/raw/main/README.md", "https://gitlab.com/91JAV2/dz/-/raw/main/README.md"]
        self._probed = set()
        self._discover_busy = False
        self._discover_last = 0
        self._img_cache = {}
        self.aes_key = b"f5d965df75336270"
        self.aes_iv = b"97b60394abc2fbe1"
        if isinstance(extend, str) and extend.strip():
            s = extend.strip()
            if s.startswith("{"):
                try:
                    cfg = json.loads(s)
                    self.host = cfg.get("host", self.host)
                    self.backup_hosts = cfg.get("backup_hosts", []) or []
                    self.shield = cfg.get("shield", []) or []
                except Exception:
                    pass
            elif "://" in s:
                self.host = s
        self.headers = {"User-Agent": "Mozilla/5.0 (Linux; Android 10; SM-G981B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36", "Referer": self.host + "/"}
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        self.themes = [
            ("2", "角色劇情"),
            ("3", "中文字幕"),
            ("4", "制服诱惑"),
            ("5", "直接开啪"),
            ("6", "丝袜美腿"),
            ("7", "捆绑调教"),
            ("8", "多P群交"),
            ("9", "男友视角"),
            ("10", "羞辱强暴"),
            ("11", "无码高清"),
            ("12", "盗摄偷拍"),
            ("13", "女同百合"),
            ("14", "乱伦伦理"),
            ("15", "人妻诱惑"),
            ("16", "AV解说"),
            ("17", "网黄精选"),
            ("18", "性爱知识"),
            ("19", "英文字幕"),
            ("20", "NTR绿帽"),
            ("21", "出轨偷情"),
            ("22", "职场OL"),
            ("23", "女教师家教"),
            ("24", "巨乳乳交"),
            ("25", "痴女主动"),
            ("26", "中出怀孕"),
            ("27", "潮吹失禁"),
            ("28", "催眠洗脑"),
            ("29", "持久猛男"),
            ("30", "户外露出"),
            ("31", "电车痴汉"),
            ("32", "汗湿运动"),
            ("33", "骑乘位"),
            ("34", "熟女阿姨"),
            ("36", "中出内射"),
            ("37", "巨乳身材"),
            ("38", "颜射口爆"),
            ("39", "口交深喉"),
            ("40", "短发女郎"),
            ("41", "后入体位"),
            ("42", "热吻缠绵"),
            ("43", "美尻翘臀"),
            ("44", "舔阴侍奉"),
            ("45", "按摩回春"),
            ("46", "眼镜娘"),
            ("47", "风俗泡泡"),
            ("48", "温泉旅馆"),
            ("49", "肛交后庭"),
            ("50", "白虎光滑"),
            ("51", "贫乳微乳"),
            ("52", "痉挛高潮"),
            ("53", "泥醉酒后"),
            ("54", "搭讪企划"),
            ("55", "异国男优"),
            ("56", "护士女医"),
            ("57", "空姐乘务"),
            ("58", "女仆侍奉"),
            ("59", "潜入搜查"),
            ("60", "泳装湿身"),
            ("61", "时间停止"),
            ("62", "媚药发情"),
            ("63", "处女初夜"),
            ("64", "粉丝感谢祭"),
            ("65", "错过末班车"),
            ("66", "同房出差"),
            ("67", "邻居诱惑"),
            ("68", "义母继母"),
            ("69", "兔女郎"),
            ("70", "母乳授乳"),
            ("71", "未亡人"),
            ("72", "体操竞技"),
            ("73", "援交干爹"),
            ("74", "偶像企划"),
            ("75", "啦啦队"),
            ("76", "女上司"),
            ("77", "青梅竹马"),
            ("78", "家政妇"),
            ("79", "秘书加班"),
            ("80", "辣妹系"),
            ("81", "淫语挑逗"),
            ("82", "自慰支援"),
            ("83", "假阳具"),
            ("84", "密室监禁"),
            ("85", "女王主导"),
            ("86", "便利店"),
            ("87", "健身房"),
            ("88", "新娘婚前"),
            ("89", "不穿内裤"),
            ("90", "长腿美脚"),
            ("91", "姐妹双飞"),
            ("92", "女医诊疗"),
            ("93", "足交美脚"),
            ("94", "图书馆"),
            ("95", "睡奸偷袭")
        ]
        self.theme_sorts = [{"n": "近期最佳", "v": "hot"}, {"n": "今日更新", "v": "update"}, {"n": "最多观看", "v": "watch"}, {"n": "最高收藏", "v": "favorite"}]
        self.categories = [{"type_id": "/new", "type_name": "最新更新"}, {"type_id": "/popular", "type_name": "热门影片"}, {"type_id": "/theme/detail/3/update", "type_name": "中文字幕"}, {"type_id": "/theme/detail/11/hot", "type_name": "无码高清"}, {"type_id": "/theme", "type_name": "专题合集"}, {"type_id": "/actress/hot", "type_name": "热门女优"}]
        self.filters = {
            "/theme/detail/3/update": [{"key": "sort", "name": "排序", "value": self.theme_sorts}],
            "/theme/detail/11/hot": [{"key": "sort", "name": "排序", "value": self.theme_sorts}],
            "/theme": [{"key": "sort", "name": "排序", "value": [{"n": "预设排序", "v": "sort"}, {"n": "热度优先", "v": "check_num"}, {"n": "最多影片", "v": "count"}]}],
            "/actress/hot": [{"key": "sort", "name": "排序", "value": [{"n": "热度优先", "v": "hot"}, {"n": "最多影片", "v": "count"}]}],
        }
        self.tids = {"/new": "/new", "/theme": "/theme", "/actress/hot": "/actress/hot", "/popular": "/popular"}
        self._filters_actress = []
        for tid, name in self.themes:
            self.tids["/theme/detail/%s/update" % tid] = "/theme/detail/%s/update" % tid
            self.tids["/theme/detail/%s/hot" % tid] = "/theme/detail/%s/hot" % tid
    def _set_host(self, h):
        self.host = h.rstrip("/")
        self.headers["Referer"] = self.host + "/"
        self.session.headers.update(self.headers)
    def _hosts(self):
        return list(dict.fromkeys([self.host] + self.backup_hosts + self.shield))
    def _is_content(self, html):
        return bool(html) and ("bind_video_img" in html or "/videos/" in html)
    def _probe_host(self, h):
        for path in ("/new", "/"):
            try:
                r = self.session.get(h + path, headers=self.headers, timeout=6, verify=False, allow_redirects=True, proxies=self.session.proxies or None)
                if r.status_code == 200 and self._is_content(r.text):
                    return True
            except Exception:
                continue
        return False
    def _use_host(self, h):
        if h not in self.backup_hosts:
            self.backup_hosts.append(h)
        self._set_host(h)
    def _add_host(self, h):
        h = (h or "").rstrip("/")
        if not h.startswith("http") or h in self._hosts() or h in self._probed:
            return False
        self._probed.add(h)
        if self._probe_host(h):
            self._use_host(h)
            return True
        return False
    def _ping_host(self, h):
        try:
            r = requests.get(h + "/assets/images/ping.png", headers=self.headers, timeout=5, verify=False, proxies=self.session.proxies or None)
            return h if r.status_code == 200 else None
        except Exception:
            return None
    def _discover_from_publish(self, html):
        m = re.search(r'\(words\s*=\s*"([^"]+)"', html or "")
        words = [w.strip() for w in m.group(1).split(",") if w.strip()] if m else []
        sufs = list(dict.fromkeys(re.findall(r'words\.random\(\)\s*\+\s*["\']\.([^"\']+)["\']', html or "")))
        if not sufs:
            sufs = [x for x in ("ctuaoxd.com", "8jq3enzbwh.com") if x in (html or "")]
        cands = []
        for w in words:
            for suf in sufs:
                h = "https://%s.%s" % (w, suf)
                if h in self._hosts() or h in self._probed:
                    continue
                self._probed.add(h)
                cands.append(h)
        if not cands:
            return False
        random.shuffle(cands)
        ex = ThreadPoolExecutor(max_workers=16)
        futs = [ex.submit(self._ping_host, h) for h in cands]
        try:
            for fut in as_completed(futs):
                try:
                    h = fut.result()
                except Exception:
                    continue
                if h and self._probe_host(h):
                    for f in futs:
                        f.cancel()
                    self._use_host(h)
                    return True
            return False
        finally:
            ex.shutdown(wait=False)
    def _discover(self):
        now = time.time()
        if self._discover_busy or now - self._discover_last < 300:
            return False
        self._discover_last = now
        self._discover_busy = True
        self._probed = set()
        try:
            for ru in list(self.readmes):
                try:
                    r = self.session.get(ru, headers=self.headers, timeout=8, verify=False, proxies=self.session.proxies or None)
                    if r.status_code != 200 or not r.text:
                        continue
                    for u in re.findall(r'https?://[^\s<>"\'\)\]]+', r.text):
                        mm = re.match(r'(https?://[^/]+)', u.rstrip("/.,;)"))
                        if not mm:
                            continue
                        root = mm.group(0)
                        if any(x in root for x in ("gitlab", "t.me", "t.co", "telegram", "x.com", "twitter", "huoma", "olrgbf", "mailto", "pm.me")):
                            continue
                        if self._add_host(root):
                            return True
                        try:
                            pr = self.session.get(root, headers=self.headers, timeout=8, verify=False, proxies=self.session.proxies or None)
                            if pr.status_code == 200 and "words.random" in (pr.text or "") and self._discover_from_publish(pr.text):
                                return True
                        except Exception:
                            pass
                except Exception:
                    continue
            for pub in ("https://91jav36.cc", "https://91jav38.com"):
                try:
                    pr = self.session.get(pub, headers=self.headers, timeout=8, verify=False, proxies=self.session.proxies or None)
                    if pr.status_code == 200 and "words.random" in (pr.text or "") and self._discover_from_publish(pr.text):
                        return True
                except Exception:
                    continue
            return False
        finally:
            self._discover_busy = False
    def _get(self, url):
        url = self._fix(url)
        for attempt in range(2):
            for h in self._hosts():
                try:
                    target = re.sub(r"https?://[^/]+", h, url) if url.startswith("http") else h + url
                    r = self.session.get(target, headers=self.headers, timeout=10, verify=False, proxies=self.session.proxies or None)
                    r.encoding = r.apparent_encoding or "utf-8"
                    if r.status_code == 200 and r.text:
                        if h != self.host:
                            self._set_host(h)
                        return r.text
                except Exception:
                    continue
            if attempt == 0:
                self._discover()
        return ""
    def _fix(self, url):
        return urljoin(self.host + "/", (url or "").strip().replace("`", "").replace("\\/", "/"))
    def _aes_dec(self, data):
        if not data or not _HAS_CRYPTO:
            return b""
        try:
            return unpad(AES.new(self.aes_key, AES.MODE_CBC, self.aes_iv).decrypt(data), AES.block_size)
        except Exception:
            return b""
    def _pic(self, url):
        u = self._fix(url)
        if not u.startswith("http"):
            return u
        if "assets/images/categories" in u:
            return u
        b64 = base64.b64encode(u.encode()).decode()
        try:
            proxy = self.getProxyUrl() + "&url=" + b64 + "&type=img"
        except Exception:
            proxy = ""
        if proxy and proxy.startswith("http"):
            return proxy
        return "localProxy?type=img&url=" + b64
    def localProxy(self, param):
        if not param or str(param.get("type") or "") != "img":
            return [404, "text/plain", "", ""]
        try:
            u = base64.b64decode(str(param.get("url") or "")).decode("utf-8")
            if u in self._img_cache:
                return [200, "image/jpeg", self._img_cache[u], ""]
            r = self.session.get(u, headers={"User-Agent": self.headers.get("User-Agent", "Mozilla/5.0"), "Referer": self.host + "/"}, timeout=20, verify=False, proxies=self.session.proxies or None)
            data = r.content or b""
            if not data:
                return [404, "text/plain", "", ""]
            dec = self._aes_dec(data)
            if dec and (dec[:3] == b"\xff\xd8\xff" or dec[:4] == b"\x89PNG" or dec[:3] == b"GIF"):
                self._img_cache[u] = dec
                return [200, "image/jpeg", dec, ""]
            self._img_cache[u] = data
            return [200, "image/jpeg", data, ""]
        except Exception:
            return [500, "text/plain", "", ""]
    def _ext(self, extend):
        if isinstance(extend, dict):
            return extend
        if isinstance(extend, str) and extend.strip().startswith("{"):
            try:
                return json.loads(extend)
            except Exception:
                return {}
        return {}
    def _pagecount(self, html, pg):
        nums = []
        for m in re.finditer(r'<a[^>]*class="[^"]*page-link[^"]*"[^>]*href="([^"]*)"', html):
            mm = re.search(r"/(\d+)(?:[;?]|$)", m.group(1))
            if mm:
                nums.append(int(mm.group(1)))
        for m in re.finditer(r'<a[^>]*class="[^"]*page-link[^"]*"[^>]*>\s*(\d+)\s*</a>', html):
            nums.append(int(m.group(1)))
        nxt = re.search(r'<a[^>]*rel="next"[^>]*>', html) or ("下一页" in html)
        return max(nums + [pg + 1 if nxt else pg])
    def _list(self, html):
        out = []
        seen = set()
        for b in re.split(r'bind_video_img', html or "")[1:]:
            try:
                m = re.search(r'<a\s+href="([^"]*videos/[^"]+)"[^>]*>', b)
                if not m:
                    continue
                href = self._fix(m.group(1))
                if href in seen:
                    continue
                seen.add(href)
                im = re.search(r'<img[^>]*?(?:z-image-loader-url|data-src|src)="([^"]*)"', b)
                pic = self._pic(im.group(1)) if im else ""
                nm = re.search(r'<h3[^>]*class="[^"]*title[^"]*"[^>]*>\s*<a[^>]*>([^<]+)</a>', b) or re.search(r'<div[^>]*class="title"[^>]*>\s*<a[^>]*>([^<]+)</a>', b)
                name = ""
                if nm:
                    name = re.sub(r"\s+", " ", nm.group(1)).strip()
                if not name:
                    am = re.search(r'<img[^>]*alt="([^"]*)"', b)
                    name = am.group(1) if am else ""
                if not name:
                    name = href.rsplit("/", 1)[-1]
                rm = re.search(r'<span class="label">([^<]+)</span>', b)
                remarks = rm.group(1) if rm else ""
                if "广告" in remarks:
                    remarks = ""
                out.append({"vod_id": href, "vod_name": name, "vod_pic": pic, "vod_remarks": remarks})
            except Exception:
                continue
        return out
    def _theme_list(self, html):
        out = []
        seen = set()
        for m in re.finditer(r'<a href="/theme/detail/(\d+)"[^>]*>\s*(?:<div class="overlay"></div>\s*)?<img[^>]*src="([^"]*)"[^>]*alt="([^"]*)"(.*?)</a>', html, re.S):
            try:
                tid = m.group(1)
                if tid in seen:
                    continue
                seen.add(tid)
                name = m.group(3).strip()
                pic = self._fix(m.group(2))
                seg = m.group(4)
                cm = re.search(r'<span class="label">(\d+)\s*部影片</span>', seg)
                remarks = (cm.group(1) + " 部影片") if cm else ""
                out.append({"vod_id": "theme$" + tid, "vod_name": name, "vod_pic": pic, "vod_remarks": remarks, "vod_tag": "folder"})
            except Exception:
                continue
        return out
    def _actress_list(self, html):
        out = []
        seen = set()
        for m in re.finditer(r'<a href="/actress/detail/(\d+)"[^>]*>\s*<div class="media">(.*?)</a>', html, re.S):
            try:
                aid = m.group(1)
                if aid in seen:
                    continue
                seen.add(aid)
                if aid not in self._filters_actress:
                    self._filters_actress.append(aid)
                seg = m.group(2)
                nm = re.search(r'<div class="title">([^<]+)</div>', seg) or re.search(r'alt="([^"]*)"', seg)
                name = nm.group(1).strip() if nm else "女优" + aid
                pm = re.search(r'z-image-loader-url="([^"]*)"', seg)
                pic = self._pic(pm.group(1)) if pm else ""
                cm = re.search(r'<span>(\d+)\s*部影片</span>', seg)
                remarks = (cm.group(1) + " 部影片") if cm else ""
                out.append({"vod_id": "actress$" + aid, "vod_name": name, "vod_pic": pic, "vod_remarks": remarks, "vod_tag": "folder"})
            except Exception:
                continue
        return out
    def homeContent(self, filter):
        fl = dict(self.filters)
        for t, n in self.themes:
            fl["theme$" + t] = [{"key": "sort", "name": "排序", "value": self.theme_sorts}]
        for t in self._filters_actress:
            fl["actress$" + t] = [{"key": "sort", "name": "排序", "value": [{"n": "近期最佳", "v": "hot"}, {"n": "今日更新", "v": "latest"}, {"n": "最多观看", "v": "watch"}, {"n": "最高收藏", "v": "favorite"}]}]
        return {"class": self.categories, "list": self._list(self._get(self.host)), "filters": fl}
    def homeVideoContent(self):
        return {"list": self._list(self._get(self.host + "/new"))}
    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        tid = str(tid)
        ex = self._ext(extend)
        sort = ex.get("sort", "") or ""
        if tid.startswith("theme$"):
            t = tid.split("$")[1]
            st = sort if sort in ("hot", "update", "watch", "favorite") else "update"
            ht = self._get(self.host + "/theme/detail/%s/%s/" % (t, st))
            items = self._list(ht)
            return {"page": pg, "pagecount": self._pagecount(ht, pg), "limit": len(items) or 24, "total": 0, "list": items}
        if tid.startswith("actress$"):
            aid = tid.split("$")[1]
            st = sort if sort in ("hot", "latest", "watch", "favorite") else "latest"
            ht = self._get(self.host + "/actress/detail/%s/%s/" % (aid, st))
            items = self._list(ht)
            if "actress$" + aid not in self.filters:
                self.filters["actress$" + aid] = [{"key": "sort", "name": "排序", "value": [{"n": "近期最佳", "v": "hot"}, {"n": "今日更新", "v": "latest"}, {"n": "最多观看", "v": "watch"}, {"n": "最高收藏", "v": "favorite"}]}]
            return {"page": pg, "pagecount": self._pagecount(ht, pg), "limit": len(items) or 24, "total": 0, "list": items}
        if tid == "/theme":
            st = sort if sort in ("sort", "check_num", "count") else "sort"
            path = "/theme/%s" % st
            if pg > 1:
                path += "/%d" % pg
            ht = self._get(self.host + path)
            items = self._theme_list(ht)
            return {"page": pg, "pagecount": self._pagecount(ht, pg), "limit": len(items) or 12, "total": 0, "list": items}
        if tid == "/actress/hot":
            st = sort if sort in ("hot", "count") else "hot"
            ht = self._get(self.host + "/actress/%s/" % st)
            items = self._actress_list(ht)
            return {"page": pg, "pagecount": self._pagecount(ht, pg) or 1, "limit": len(items) or 24, "total": 0, "list": items}
        base = self.tids.get(tid, tid)
        if sort in ("hot", "update", "watch", "favorite"):
            base = re.sub(r"/(?:hot|update|watch|favorite)$", "/" + sort, base)
        url = self.host + base + (("/" + str(pg)) if pg > 1 else "/")
        ht = self._get(url)
        items = self._list(ht)
        return {"page": pg, "pagecount": self._pagecount(ht, pg), "limit": len(items) or 24, "total": 0, "list": items}
    def detailContent(self, ids):
        out = []
        for vid in ids if isinstance(ids, list) else [ids]:
            try:
                sv = str(vid)
                if sv.startswith("theme$") or sv.startswith("actress$"):
                    continue
                url = self._fix(sv)
                html = self._get(url)
                title = ""
                pic = ""
                desc = ""
                tags = ""
                dur = ""
                v = re.search(r'<video[^>]*id="player"[^>]*>', html) or re.search(r'<video[^>]*class="[^"]*dplayer[^"]*"[^>]*>', html)
                if v:
                    tag = v.group(0)
                    tm = re.search(r'data-video_title="([^"]*)"', tag)
                    if tm:
                        title = tm.group(1)
                    pm = re.search(r'data-src="([^"]*)"', tag)
                    if pm:
                        pic = pm.group(1)
                    tg = re.search(r'data-video_tag_name="([^"]*)"', tag)
                    if tg:
                        tags = tg.group(1)
                if not title:
                    hm = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S) or re.search(r'<h2[^>]*>(.*?)</h2>', html, re.S)
                    if hm:
                        title = re.sub(r"<[^>]+>", "", hm.group(1)).strip()
                if not title:
                    title = sv
                if not pic:
                    pm = re.search(r'<img[^>]*?z-image-loader-url="([^"]*)"', html)
                    if pm:
                        pic = pm.group(1)
                jd = re.search(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html, re.S)
                if jd:
                    m2 = re.search(r'"description"\s*:\s*"([^"]+)"', jd.group(1))
                    if m2:
                        desc = m2.group(1)
                    m2 = re.search(r'"duration"\s*:\s*"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?"', jd.group(1))
                    if m2:
                        hh = int(m2.group(1) or 0)
                        mm = int(m2.group(2) or 0)
                        ss = int(m2.group(3) or 0)
                        dur = ("%02d:%02d:%02d" % (hh, mm, ss)) if hh else ("%02d:%02d" % (mm, ss))
                if not desc:
                    m2 = re.search(r'<meta[^>]*name="description"[^>]*content="([^"]*)"', html)
                    if m2:
                        desc = m2.group(1)
                desc = (desc or "")[:500]
                remarks = " ".join(x for x in [dur, tags] if x)
                out.append({"vod_id": sv, "vod_name": title, "vod_pic": self._pic(pic), "vod_content": desc, "vod_remarks": remarks, "vod_play_from": "91JAV", "vod_play_url": "正片$" + sv})
            except Exception:
                continue
        return {"list": out}
    def searchContent(self, key, quick, pg="1"):
        try:
            html = self._get(self.host + "/cn/search/" + quote(str(key)))
            i = html.find('list_videos_common_videos_list')
            if i >= 0:
                j = html.find("</section>", i)
                if j > i:
                    html = html[i:j]
            return {"list": self._list(html), "page": int(pg)}
        except Exception:
            return {"list": [], "page": int(pg)}
    def _m3u8(self, body):
        m = re.search(r'var\s+hlsUrl\s*=\s*["\']([^"\']+)', body)
        if m:
            return m.group(1).replace("&amp;", "&")
        ms = re.findall(r'https?://[^"\'\s<>]+\.(?:m3u8|mp4)[^"\'\s<>]*', body, re.I)
        if ms:
            return ms[0].replace("&amp;", "&")
        return ""
    def _probe(self, url):
        try:
            r = self.session.get(url, headers={**self.headers, "Range": "bytes=0-4096"}, timeout=20, verify=False, stream=True, proxies=self.session.proxies or None)
            data = next(r.iter_content(4096), b"")
            if r.ok and b"#EXTM3U" in data:
                return r.url
            if r.ok and ("video/" in r.headers.get("Content-Type", "").lower() or data[4:12].find(b"ftyp") >= 0):
                return r.url
        except Exception:
            pass
        return ""
    def playerContent(self, flag, id, vipFlags):
        last = ""
        hd = dict(self.headers)
        for h in self._hosts():
            try:
                u = id if str(id).startswith("http") else h + str(id)
                if str(u).endswith(".m3u8") or ".m3u8?" in str(u) or str(u).endswith(".mp4"):
                    ok = self._probe(u)
                    if ok:
                        return {"parse": 0, "url": ok, "header": hd}
                    last = u
                    continue
                for attempt in range(2):
                    body = self._get(u)
                    url = self._m3u8(body)
                    if url:
                        url = url if url.startswith("http") else h + url
                        ok = self._probe(url)
                        if ok:
                            return {"parse": 0, "url": ok, "header": hd}
                        last = url
                    else:
                        break
            except Exception:
                continue
        return {"parse": 0 if last.startswith("http") else 1, "url": last, "header": hd}