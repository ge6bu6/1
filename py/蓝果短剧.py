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
    "https://thu.qdjplizvs.cc",
    "https://pku.qdjplizvs.cc",
    "https://languodrama.com",
    "https://pzqu.qdjplizvs.cc",
    "https://tz178.qdjplizvs.cc",
    "https://nyhq22.qdjplizvs.cc",
]
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36"
SIZE = 12
CATS = [
    ("all", "全部"),
    ("original", "蓝果原创"),
    ("ai-drama", "AI短剧"),
    ("live-action", "真人短剧"),
    ("urban", "都市"),
    ("xiaoyuan", "校园"),
    ("qihuan", "奇幻"),
    ("zhichang", "职场"),
    ("sm", "SM"),
    ("gufeng", "古风"),
    ("xianxia", "仙侠"),
    ("rural", "乡村"),
    ("youth", "青春"),
    ("mystery", "悬疑"),
    ("dananzhu", "大男主"),
    ("xiaoxianrou", "小鲜肉"),
    ("jirounan", "肌肉男"),
    ("shuaigeziwei", "帅哥自慰"),
    ("zhengzhuangxizhuang", "正装西装"),
    ("xiongnanbear", "熊男Bear"),
    ("oumeinanshen", "欧美男神"),
    ("tsweiniang", "TS伪娘"),
    ("zhunutiaojiao", "主奴调教"),
    ("shunan", "熟男"),
]


_IMG_KEY = b"f5d965df75336270"
_IMG_IV = b"97b60394abc2fbe1"


def _gf_mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 0xFF
        b >>= 1
    return r


def _aes_cbc_decrypt(data):
    try:
        from Crypto.Cipher import AES
        from Crypto.Util.Padding import unpad
        return unpad(AES.new(_IMG_KEY, AES.MODE_CBC, _IMG_IV).decrypt(data), 16)
    except Exception:
        pass
    sbox = []
    for i in range(256):
        inv_i = 0
        if i:
            for j in range(1, 256):
                if _gf_mul(i, j) == 1:
                    inv_i = j
                    break
        x = inv_i
        v = inv_i
        for _ in range(4):
            x = ((x << 1) | (x >> 7)) & 0xFF
            v ^= x
        sbox.append((v ^ 0x63) & 0xFF)
    inv = [0] * 256
    for i, v in enumerate(sbox):
        inv[v] = i
    rcon = [1]
    for _ in range(10):
        rcon.append(_gf_mul(rcon[-1], 2))
    w = list(_IMG_KEY)
    for i in range(4, 44):
        t = w[(i - 1) * 4:i * 4]
        if i % 4 == 0:
            t = [sbox[t[1]] ^ rcon[i // 4 - 1], sbox[t[2]], sbox[t[3]], sbox[t[0]]]
        w += [w[(i - 4) * 4 + j] ^ t[j] for j in range(4)]
    out = bytearray()
    prev = _IMG_IV
    for off in range(0, len(data) - 15, 16):
        block = data[off:off + 16]
        st = [block[i] ^ w[160 + i] for i in range(16)]
        for rnd in range(9, 0, -1):
            st = [inv[st[(i % 4) + 4 * ((i // 4 - i % 4) % 4)]] for i in range(16)]
            st = [st[i] ^ w[rnd * 16 + i] for i in range(16)]
            for c in range(4):
                a = st[c * 4:c * 4 + 4]
                st[c * 4:c * 4 + 4] = [
                    _gf_mul(a[0], 14) ^ _gf_mul(a[1], 11) ^ _gf_mul(a[2], 13) ^ _gf_mul(a[3], 9),
                    _gf_mul(a[0], 9) ^ _gf_mul(a[1], 14) ^ _gf_mul(a[2], 11) ^ _gf_mul(a[3], 13),
                    _gf_mul(a[0], 13) ^ _gf_mul(a[1], 9) ^ _gf_mul(a[2], 14) ^ _gf_mul(a[3], 11),
                    _gf_mul(a[0], 11) ^ _gf_mul(a[1], 13) ^ _gf_mul(a[2], 9) ^ _gf_mul(a[3], 14),
                ]
        st = [inv[st[(i % 4) + 4 * ((i // 4 - i % 4) % 4)]] for i in range(16)]
        out += bytes(st[i] ^ w[i] ^ prev[i] for i in range(16))
        prev = block
    if out and 1 <= out[-1] <= 16:
        out = out[:-out[-1]]
    return bytes(out)


class Spider(BaseSpider):
    def __init__(self):
        self.host = HOSTS[0]
        self.ext = {}

    def getName(self):
        return "蓝果短剧"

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

    def _api(self, path):
        last = ""
        hosts = [self.host] + [h for h in HOSTS if h != self.host]
        for host in hosts + hosts[:2]:
            try:
                req = urllib.request.Request(host + path, headers={"User-Agent": UA, "Accept": "application/json", "Referer": host + "/"})
                ctx = ssl._create_unverified_context()
                with urllib.request.urlopen(req, timeout=25, context=ctx) as r:
                    data = json.loads(r.read().decode("utf-8", "ignore"))
                if isinstance(data, dict) and data.get("data") is not None:
                    self.host = host
                    return data.get("data") or {}
                last = "empty data"
            except Exception as e:
                last = str(e)
        raise RuntimeError(last or "fetch failed")

    def _pic(self, item):
        pic = item.get("cover_full") or item.get("cover") or item.get("wide_cover") or ""
        pic = str(pic).split("#")[0].strip()
        if not pic:
            return ""
        try:
            proxy = self.getProxyUrl()
        except Exception:
            proxy = ""
        if proxy:
            sep = "&" if "?" in proxy else "?"
            return proxy + sep + "url=" + urllib.parse.quote(pic, safe="")
        return pic

    def _cards(self, items):
        out = []
        for it in items or []:
            if not isinstance(it, dict) or not it.get("id"):
                continue
            eps = it.get("episode_count") or it.get("total_episodes") or 0
            remarks = ("共%s集" % eps) if eps else ""
            if it.get("score"):
                remarks = (remarks + " " if remarks else "") + str(it.get("score")) + "分"
            out.append({
                "vod_id": str(it.get("id")),
                "vod_name": str(it.get("title") or it.get("name") or it.get("id")),
                "vod_pic": self._pic(it),
                "vod_remarks": remarks,
            })
        return out

    def _page(self, data, pg):
        items = data.get("items") or data.get("list") or []
        pag = data.get("pagination") or {}
        total = int(pag.get("total") or len(items))
        pages = int(pag.get("pages") or max(pg, (total + SIZE - 1) // SIZE))
        return {"list": self._cards(items), "page": pg, "pagecount": pages, "limit": SIZE, "total": total}

    def _diag(self, msg):
        return [{"vod_id": "diag", "vod_name": "站点暂时无法访问: " + str(msg)[:60], "vod_pic": "", "vod_remarks": "稍后重试"}]

    def homeContent(self, filter=False):
        result = {"class": [{"type_id": cid, "type_name": name} for cid, name in CATS], "filters": {}}
        try:
            result["list"] = self._page(self._api("/api/videos?page=1&size=%d" % SIZE), 1)["list"]
        except Exception:
            result["list"] = []
        return result

    def homeVideoContent(self):
        try:
            return {"list": self._page(self._api("/api/videos?page=1&size=%d" % SIZE), 1)["list"]}
        except Exception as e:
            return {"list": self._diag(e)}

    def categoryContent(self, tid, pg=1, filter=False, extend=None):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        try:
            if not tid or tid == "all":
                path = "/api/videos?page=%d&size=%d" % (pg, SIZE)
            else:
                path = "/api/videos/tag/%s?page=%d&size=%d&sort=latest" % (urllib.parse.quote(str(tid)), pg, SIZE)
            return self._page(self._api(path), pg)
        except Exception as e:
            return {"list": self._diag(e), "page": pg, "pagecount": pg, "limit": SIZE, "total": 0}

    def detailContent(self, ids):
        try:
            vid = ids[0] if isinstance(ids, (list, tuple)) else str(ids)
            d = self._api("/api/videos/%s" % urllib.parse.quote(str(vid)))
            eps = []
            for ep in d.get("episodes") or []:
                num = ep.get("ep_num") or (len(eps) + 1)
                eps.append("第%02d集$%s|%s" % (int(num), vid, num))
            if not eps:
                eps = ["第01集$%s|1" % vid]
            tags = d.get("tags") or []
            vod = {
                "vod_id": str(d.get("id") or vid),
                "vod_name": str(d.get("title") or vid),
                "vod_pic": self._pic(d),
                "vod_content": str(d.get("description") or ""),
                "vod_remarks": "共%d集" % len(eps),
                "type_name": ",".join(str(t) for t in tags),
                "vod_year": str(d.get("created_at") or "")[:4],
                "vod_play_from": "蓝果短剧",
                "vod_play_url": "#".join(eps),
            }
            return {"list": [vod]}
        except Exception as e:
            return {"list": [{"vod_id": str(ids), "vod_name": "详情加载失败: " + str(e)[:60], "vod_pic": "", "vod_play_from": "蓝果短剧", "vod_play_url": "重试$diag|1"}]}

    def searchContent(self, key, quick=False, pg=1):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        try:
            path = "/api/search?q=%s&page=%d&size=%d&type=video" % (urllib.parse.quote(str(key)), pg, SIZE)
            return self._page(self._api(path), pg)
        except Exception as e:
            return {"list": self._diag(e), "page": pg, "pagecount": pg, "limit": SIZE, "total": 0}

    def playerContent(self, flag, id, vipFlags=None):
        try:
            vid, _, ep = str(id).partition("|")
            ep = ep or "1"
            d = self._api("/api/videos/%s/play?ep=%s&page_texts=0" % (urllib.parse.quote(vid), urllib.parse.quote(ep)))
            url = d.get("video_url") or d.get("video_url_hevc") or ""
            if not url:
                return {"parse": 1, "url": self.host + "/video/%s/" % vid, "header": {"User-Agent": UA, "Referer": self.host + "/"}}
            return {"parse": 0, "url": url, "header": {"User-Agent": UA, "Referer": self.host + "/"}}
        except Exception:
            return {"parse": 1, "url": "", "header": {"User-Agent": UA}}

    def localProxy(self, param):
        try:
            if isinstance(param, str):
                param = dict(urllib.parse.parse_qsl(param))
            url = (param or {}).get("url") or (param or {}).get("u") or ""
            if not url:
                return [404, "text/plain", "not found"]
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": self.host + "/"})
            ctx = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=25, context=ctx) as r:
                raw = r.read()
            plain = _aes_cbc_decrypt(raw)
            if plain[:3] == b"\xff\xd8\xff":
                return [200, "image/jpeg", plain]
            if plain[:4] == b"RIFF":
                return [200, "image/webp", plain]
            if plain[:4] == b"\x89PNG":
                return [200, "image/png", plain]
            return [200, "application/octet-stream", plain]
        except Exception:
            return [502, "text/plain", "proxy error"]

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(\?|$)", str(url), re.I))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {}
