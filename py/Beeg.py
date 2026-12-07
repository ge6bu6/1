import base64
import json
import os
import re
import socket
import ssl
import struct
import requests
from base.spider import Spider


class Spider(Spider):
    def __init__(self):
        self.host = "https://beeg.com"
        self.store = "https://store.externulls.com"
        self.video_host = "https://video.beeg.com"
        self.thumbs = "https://thumbs.externulls.com"
        self.ws_host = "search.externulls.com"
        self.headers = {"User-Agent": "Mozilla/5.0 (Linux; Android 12; Pixel 6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Mobile Safari/537.36", "Referer": "https://beeg.com/", "Accept": "application/json"}
        self.session = requests.Session()
        self.cates = [("index", "首页推荐"), ("Blowjob", "Blowjob"), ("Hardcore", "Hardcore"), ("BigTits", "Big Tits"), ("Cumshot", "Cumshot"), ("Brunette", "Brunette"), ("Blonde", "Blonde"), ("POV", "POV"), ("Anal", "Anal"), ("MILF", "MILF"), ("Creampie", "Creampie"), ("Deepthroat", "Deepthroat"), ("Latina", "Latina"), ("Petite", "Petite"), ("Handjob", "Handjob"), ("Asian", "Asian"), ("Fetish", "Fetish"), ("Japanese", "Japanese"), ("Lesbian", "Lesbian"), ("Interracial", "Interracial"), ("Doggy", "Doggy"), ("Russian", "Russian"), ("Redhead", "Redhead"), ("Rough", "Rough"), ("Ass", "Ass"), ("Teen", "Teen"), ("3some", "3some"), ("Skinny", "Skinny"), ("Public", "Public"), ("Brazilian", "Brazilian"), ("Tattoo", "Tattoo"), ("Solo", "Solo"), ("White", "White"), ("ProPerformer", "Pro Performer"), ("Massage", "Massage"), ("Mature", "Mature"), ("AmateurGirl", "Amateur Girl"), ("German", "German"), ("Webcam", "Webcam"), ("Squirting", "Squirting"), ("Orgy", "Orgy"), ("Casting", "Casting"), ("Czech", "Czech"), ("Toy", "Toy"), ("BBW", "BBW"), ("Gangbang", "Gangbang"), ("Black", "Black"), ("French", "French"), ("Italian", "Italian"), ("British", "British"), ("Arab", "Arab"), ("Indian", "Indian"), ("Chinese", "Chinese"), ("Voyeur", "Voyeur"), ("BlackGirl", "Black Girl"), ("Korean", "Korean"), ("Spanish", "Spanish"), ("Filipina", "Filipina"), ("Thai", "Thai"), ("School", "School")]

    def init(self, extend=""):
        return True

    def getName(self):
        return "Beeg"

    def fix_url(self, u):
        if not u:
            return ""
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("/"):
            return self.host + u
        return u

    def _get(self, url, params=None):
        try:
            r = self.session.get(url, headers=self.headers, params=params, timeout=15)
            if r.status_code != 200:
                return None
            return r.json()
        except Exception:
            return None

    def _fmt_dur(self, s):
        try:
            s = int(s)
        except Exception:
            return ""
        return "%d:%02d" % (s // 60, s % 60)

    def _fmt_views(self, v):
        try:
            v = int(v)
        except Exception:
            return ""
        if v >= 1000000:
            return "%.1fM" % (v / 1000000.0)
        if v >= 1000:
            return "%dK" % (v // 1000)
        return str(v)

    def _thumb(self, fid, thumbs):
        off = 0
        try:
            if thumbs:
                off = int(thumbs[0])
        except Exception:
            off = 0
        return "%s/videos/%s/%d.webp" % (self.thumbs, fid, off)

    def _vod(self, it):
        try:
            f = it.get("file") or {}
            fid = f.get("id")
            if not fid:
                return None
            title = ""
            for d in f.get("data") or []:
                if isinstance(d, dict) and d.get("cd_column") == "sf_name":
                    title = (d.get("cd_value") or "").strip()
                    break
            if not title:
                title = str(fid)
            views = ""
            thumbs = []
            facts = it.get("fc_facts") or []
            if facts and isinstance(facts[0], dict):
                views = self._fmt_views(facts[0].get("fc_st_views"))
                thumbs = facts[0].get("fc_thumbs") or []
            dur = self._fmt_dur(f.get("fl_duration"))
            rem = dur
            if views:
                rem = (rem + " · " + views + "次观看") if rem else (views + "次观看")
            return {"vod_id": str(fid), "vod_name": title, "vod_pic": self._thumb(fid, thumbs), "vod_remarks": rem, "item_type": "video"}
        except Exception:
            return None

    def _videos(self, url, params):
        d = self._get(url, params)
        if not isinstance(d, list):
            return []
        out = []
        seen = set()
        for it in d:
            v = self._vod(it)
            if v and v["vod_id"] not in seen:
                seen.add(v["vod_id"])
                out.append(v)
        return out

    def homeContent(self, filter):
        try:
            lst = self._videos(self.store + "/tag/videos/index", {"limit": 20, "offset": 0})
        except Exception:
            lst = []
        return {"class": [{"type_id": t, "type_name": n} for t, n in self.cates], "list": lst}

    def homeVideoContent(self):
        try:
            lst = self._videos(self.store + "/tag/videos/index", {"limit": 20, "offset": 0})
        except Exception:
            lst = []
        return {"list": lst}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        lst = self._videos(self.store + "/tag/videos/" + str(tid).lower(), {"limit": 20, "offset": (pg - 1) * 20})
        pc = pg if len(lst) < 20 else pg + 1
        return {"list": lst, "page": pg, "pagecount": pc}

    def detailContent(self, ids):
        vid = ids[0] if ids else ""
        d = self._get(self.store + "/facts/file/" + str(vid))
        if not isinstance(d, dict) or not d.get("file"):
            return {"list": []}
        v = self._vod(d)
        if not v:
            return {"list": []}
        v["vod_id"] = str(vid)
        tags = []
        for t in d.get("tags") or []:
            if isinstance(t, dict) and t.get("tg_name"):
                tags.append(re.sub(r"[{}]", "", str(t["tg_name"])).strip())
        if tags:
            v["vod_content"] = " · ".join(tags[:12])
        v["vod_play_from"] = "Beeg"
        v["vod_play_url"] = "正片$" + str(vid)
        return {"list": [v]}

    def searchContent(self, key, quick, pg):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        tags = self._ws_search_tags(key)
        out = []
        seen = set()
        if tags:
            for tg in tags[:3]:
                slug = tg.get("tg_slug")
                if not slug:
                    continue
                lst = self._videos(self.store + "/tag/videos/" + str(slug), {"limit": 10, "offset": (pg - 1) * 10})
                for v in lst:
                    if v["vod_id"] not in seen:
                        seen.add(v["vod_id"])
                        out.append(v)
                if len(out) >= 20:
                    break
            return {"list": out[:20]}
        slug = re.sub(r"[^A-Za-z0-9]", "", str(key)).lower()
        if slug:
            d = self._get(self.store + "/tag", {"slug": slug})
            if isinstance(d, dict) and d.get("tg_slug"):
                lst = self._videos(self.store + "/tag/videos/" + str(d["tg_slug"]), {"limit": 20, "offset": (pg - 1) * 20})
                return {"list": lst}
        return {"list": []}

    def playerContent(self, flag, id, vipFlags):
        vid = str(id)
        url = ""
        try:
            r = self.session.get(self.store + "/video/play_url/" + vid, headers=self.headers, timeout=15)
            if r.status_code == 200:
                p = (r.text or "").strip().lstrip("/")
                if p.startswith("key="):
                    url = self.video_host + "/" + p
        except Exception:
            url = ""
        if url:
            return {"parse": 0, "url": url, "header": {"User-Agent": self.headers["User-Agent"], "Referer": "https://beeg.com/"}, "item_type": "video"}
        return {"parse": 1, "url": self.host + "/video/" + vid}

    def isVideoFormat(self, url):
        return bool(url) and (".m3u8" in url or ".mp4" in url)

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return None

    def _ws_recv_exact(self, ss, n):
        buf = b""
        while len(buf) < n:
            c = ss.recv(n - len(buf))
            if not c:
                raise ConnectionError("ws closed")
            buf += c
        return buf

    def _ws_recv_msg(self, ss, timeout=12):
        ss.settimeout(timeout)
        out = b""
        while True:
            b1, b2 = self._ws_recv_exact(ss, 2)
            fin = b1 & 0x80
            op = b1 & 0x0F
            ln = b2 & 0x7F
            if ln == 126:
                ln = struct.unpack(">H", self._ws_recv_exact(ss, 2))[0]
            elif ln == 127:
                ln = struct.unpack(">Q", self._ws_recv_exact(ss, 8))[0]
            mask = self._ws_recv_exact(ss, 4) if (b2 & 0x80) else None
            payload = self._ws_recv_exact(ss, ln) if ln else b""
            if mask:
                payload = bytes(c ^ mask[i % 4] for i, c in enumerate(payload))
            if op == 9:
                ss.sendall(bytes([0x8A, 0x80]) + os.urandom(4))
                continue
            if op == 8:
                raise ConnectionError("ws close")
            out += payload
            if fin:
                return out.decode("utf-8", "ignore")

    def _ws_send_text(self, ss, text):
        data = text.encode("utf-8")
        mask = os.urandom(4)
        h = bytearray([0x81])
        ln = len(data)
        if ln < 126:
            h.append(0x80 | ln)
        elif ln < 65536:
            h.append(0x80 | 126)
            h += struct.pack(">H", ln)
        else:
            h.append(0x80 | 127)
            h += struct.pack(">Q", ln)
        h += mask
        ss.sendall(bytes(h) + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _ws_connect(self):
        host = self.ws_host
        proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY") or os.environ.get("http_proxy") or os.environ.get("HTTP_PROXY") or ""
        if proxy:
            proxy = proxy.replace("http://", "").replace("https://", "")
            auth = ""
            if "@" in proxy:
                auth, proxy = proxy.split("@", 1)
            ph, pp = proxy.split(":", 1)
            sock = socket.create_connection((ph, int(pp)), timeout=10)
            req = "CONNECT %s:443 HTTP/1.1\r\nHost: %s:443\r\n" % (host, host)
            if auth:
                req += "Proxy-Authorization: Basic " + base64.b64encode(auth.encode()).decode() + "\r\n"
            req += "\r\n"
            sock.sendall(req.encode())
            resp = b""
            while b"\r\n\r\n" not in resp:
                resp += sock.recv(4096)
            if b"200" not in resp.split(b"\r\n")[0]:
                raise ConnectionError("proxy connect failed")
        else:
            sock = socket.create_connection((host, 443), timeout=10)
        ctx = ssl.create_default_context()
        try:
            if os.path.exists("/etc/ssl/certs/hatch-egress-ca.pem"):
                ctx.load_verify_locations("/etc/ssl/certs/hatch-egress-ca.pem")
        except Exception:
            pass
        ss = ctx.wrap_socket(sock, server_hostname=host)
        key = base64.b64encode(os.urandom(16)).decode()
        hs = "GET / HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nOrigin: https://beeg.com\r\nUser-Agent: %s\r\n\r\n" % (host, key, self.headers["User-Agent"])
        ss.sendall(hs.encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            resp += ss.recv(4096)
        if b"101" not in resp.split(b"\r\n")[0]:
            raise ConnectionError("ws handshake failed")
        return ss

    def _ws_search_tags(self, key):
        ss = None
        try:
            ss = self._ws_connect()
            self._ws_send_text(ss, json.dumps({"type": "search", "ignore_stats": True, "payload": {"Search_string": key, "offset": 0, "limit": 10}}))
            msg = self._ws_recv_msg(ss, timeout=12)
            d = json.loads(msg)
            if isinstance(d, list):
                return [t for t in d if isinstance(t, dict) and t.get("tg_slug")]
            return []
        except Exception:
            return []
        finally:
            try:
                if ss:
                    ss.close()
            except Exception:
                pass
