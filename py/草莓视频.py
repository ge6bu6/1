# -*- coding: utf-8 -*-
"""
草莓视频 - 蜂蜜(FongMi) / Pyramid 通用 Python Spider
网页入口: https://m.pfphkw.cn/  (门户 https://cmsp.bgyhhu.cn:8281/)
API: https://mapi.aecjmx.com
播放: 密文 m3u8 → playerContent 包 getProxyUrl → localProxy AES-ECB 解密改写
"""

import os
import re
import ssl
import json
import time
import gzip
import base64
import hashlib
import random
import string
import urllib.request
import urllib.parse

try:
    from base.spider import Spider as _Base
except Exception:
    class _Base(object):
        def getName(self):
            return ""
        def init(self, extend=""):
            pass
        def isVideoFormat(self, url):
            return False
        def manualVideoCheck(self):
            return False
        def destroy(self):
            pass
        def getDependence(self):
            return ""
        def getProxyUrl(self):
            return "http://127.0.0.1:9978/proxy?do=py"
        def localProxy(self, param):
            return [404, "text/plain", "", None]


# -------------------- AES 纯实现（零依赖） --------------------
_SBOX = bytes([
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16])
_INV = bytes([
    0x52,0x09,0x6a,0xd5,0x30,0x36,0xa5,0x38,0xbf,0x40,0xa3,0x9e,0x81,0xf3,0xd7,0xfb,
    0x7c,0xe3,0x39,0x82,0x9b,0x2f,0xff,0x87,0x34,0x8e,0x43,0x44,0xc4,0xde,0xe9,0xcb,
    0x54,0x7b,0x94,0x32,0xa6,0xc2,0x23,0x3d,0xee,0x4c,0x95,0x0b,0x42,0xfa,0xc3,0x4e,
    0x08,0x2e,0xa1,0x66,0x28,0xd9,0x24,0xb2,0x76,0x5b,0xa2,0x49,0x6d,0x8b,0xd1,0x25,
    0x72,0xf8,0xf6,0x64,0x86,0x68,0x98,0x16,0xd4,0xa4,0x5c,0xcc,0x5d,0x65,0xb6,0x92,
    0x6c,0x70,0x48,0x50,0xfd,0xed,0xb9,0xda,0x5e,0x15,0x46,0x57,0xa7,0x8d,0x9d,0x84,
    0x90,0xd8,0xab,0x00,0x8c,0xbc,0xd3,0x0a,0xf7,0xe4,0x58,0x05,0xb8,0xb3,0x45,0x06,
    0xd0,0x2c,0x1e,0x8f,0xca,0x3f,0x0f,0x02,0xc1,0xaf,0xbd,0x03,0x01,0x13,0x8a,0x6b,
    0x3a,0x91,0x11,0x41,0x4f,0x67,0xdc,0xea,0x97,0xf2,0xcf,0xce,0xf0,0xb4,0xe6,0x73,
    0x96,0xac,0x74,0x22,0xe7,0xad,0x35,0x85,0xe2,0xf9,0x37,0xe8,0x1c,0x75,0xdf,0x6e,
    0x47,0xf1,0x1a,0x71,0x1d,0x29,0xc5,0x89,0x6f,0xb7,0x62,0x0e,0xaa,0x18,0xbe,0x1b,
    0xfc,0x56,0x3e,0x4b,0xc6,0xd2,0x79,0x20,0x9a,0xdb,0xc0,0xfe,0x78,0xcd,0x5a,0xf4,
    0x1f,0xdd,0xa8,0x33,0x88,0x07,0xc7,0x31,0xb1,0x12,0x10,0x59,0x27,0x80,0xec,0x5f,
    0x60,0x51,0x7f,0xa9,0x19,0xb5,0x4a,0x0d,0x2d,0xe5,0x7a,0x9f,0x93,0xc9,0x9c,0xef,
    0xa0,0xe0,0x3b,0x4d,0xae,0x2a,0xf5,0xb0,0xc8,0xeb,0xbb,0x3c,0x83,0x53,0x99,0x61,
    0x17,0x2b,0x04,0x7e,0xba,0x77,0xd6,0x26,0xe1,0x69,0x14,0x63,0x55,0x21,0x0c,0x7d])
_RCON = [0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36]
_KS = {}

def _gf(a, b):
    r = 0
    for _ in range(8):
        if b & 1:
            r ^= a
        a = ((a << 1) ^ 0x1b) & 0xff if a & 0x80 else (a << 1) & 0xff
        b >>= 1
    return r

_MUL = {c: bytes(_gf(c, i) for i in range(256)) for c in (2, 3, 9, 11, 13, 14)}

def _ks(key):
    k = bytes(key)
    if k in _KS:
        return _KS[k]
    nk = len(k) // 4
    nr = nk + 6
    w = [[k[4 * i], k[4 * i + 1], k[4 * i + 2], k[4 * i + 3]] for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        t = w[i - 1][:]
        if i % nk == 0:
            t = [_SBOX[b] for b in (t[1:] + t[:1])]
            t[0] ^= _RCON[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            t = [_SBOX[b] for b in t]
        w.append([w[i - nk][j] ^ t[j] for j in range(4)])
    _KS[k] = (nr, w)
    return nr, w

def _enc_block(block, nr, w):
    s = [block[i] ^ w[i // 4][i % 4] for i in range(16)]
    for rnd in range(1, nr):
        t = [_SBOX[s[i]] for i in range(16)]
        t = [t[(i % 4) + 4 * ((i // 4 + i % 4) % 4)] for i in range(16)]
        s = [0] * 16
        for c in range(4):
            a = t[c * 4:(c + 1) * 4]
            s[c * 4 + 0] = _MUL[2][a[0]] ^ _MUL[3][a[1]] ^ a[2] ^ a[3]
            s[c * 4 + 1] = a[0] ^ _MUL[2][a[1]] ^ _MUL[3][a[2]] ^ a[3]
            s[c * 4 + 2] = a[0] ^ a[1] ^ _MUL[2][a[2]] ^ _MUL[3][a[3]]
            s[c * 4 + 3] = _MUL[3][a[0]] ^ a[1] ^ a[2] ^ _MUL[2][a[3]]
        s = [s[i] ^ w[rnd * 4 + i // 4][i % 4] for i in range(16)]
    t = [_SBOX[s[i]] for i in range(16)]
    t = [t[(i % 4) + 4 * ((i // 4 + i % 4) % 4)] for i in range(16)]
    return bytes(t[i] ^ w[nr * 4 + i // 4][i % 4] for i in range(16))

def _dec_block(block, nr, w):
    s = [block[i] ^ w[nr * 4 + i // 4][i % 4] for i in range(16)]
    for rnd in range(nr - 1, 0, -1):
        t = [_INV[s[(i % 4) + 4 * ((i // 4 - i % 4) % 4)]] for i in range(16)]
        t = [t[i] ^ w[rnd * 4 + i // 4][i % 4] for i in range(16)]
        s = [0] * 16
        for c in range(4):
            a = t[c * 4:(c + 1) * 4]
            s[c * 4 + 0] = _MUL[14][a[0]] ^ _MUL[11][a[1]] ^ _MUL[13][a[2]] ^ _MUL[9][a[3]]
            s[c * 4 + 1] = _MUL[9][a[0]] ^ _MUL[14][a[1]] ^ _MUL[11][a[2]] ^ _MUL[13][a[3]]
            s[c * 4 + 2] = _MUL[13][a[0]] ^ _MUL[9][a[1]] ^ _MUL[14][a[2]] ^ _MUL[11][a[3]]
            s[c * 4 + 3] = _MUL[11][a[0]] ^ _MUL[13][a[1]] ^ _MUL[9][a[2]] ^ _MUL[14][a[3]]
    t = [_INV[s[(i % 4) + 4 * ((i // 4 - i % 4) % 4)]] for i in range(16)]
    return bytes(t[i] ^ w[i // 4][i % 4] for i in range(16))

def aes_cbc_encrypt(data, key, iv):
    pad = 16 - (len(data) % 16)
    data = data + bytes([pad]) * pad
    nr, w = _ks(key)
    out, prev = bytearray(), iv
    for i in range(0, len(data), 16):
        block = bytes(data[i + j] ^ prev[j] for j in range(16))
        enc = _enc_block(block, nr, w)
        out.extend(enc)
        prev = enc
    return bytes(out)

def aes_cbc_decrypt(data, key, iv):
    if not data or len(data) % 16:
        return data
    nr, w = _ks(key)
    out, prev = bytearray(len(data)), iv
    for i in range(len(data) // 16):
        block = data[i * 16:(i + 1) * 16]
        dec = _dec_block(block, nr, w)
        for j in range(16):
            out[i * 16 + j] = dec[j] ^ prev[j]
        prev = block
    p = out[-1]
    if 1 <= p <= 16 and out[-p:] == bytes([p]) * p:
        return bytes(out[:-p])
    return bytes(out)

def aes_ecb_decrypt(data, key):
    if not data or len(data) % 16:
        return data
    nr, w = _ks(key)
    out = bytearray()
    for i in range(0, len(data), 16):
        out.extend(_dec_block(data[i:i + 16], nr, w))
    p = out[-1]
    if 1 <= p <= 16 and out[-p:] == bytes([p]) * p:
        return bytes(out[:-p])
    return bytes(out)


class Spider(_Base):
    name = "草莓视频"
    api = "https://mapi.aecjmx.com"
    web = "https://m.pfphkw.cn"
    client = "4"
    salt = "KasdasxadanSQPdhhghjtyjttBh"
    aes_key = b"W$S8PkNEm0zkJKqU"
    aes_iv = b"ZV8^Vg!kpYh!uKKh"
    m3u8_key = b"dvR9K^MZaFA3XQPz"
    # 网页 UA
    UA = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )

    def __init__(self):
        self.extend = {}
        self._ssl = ssl._create_unverified_context()
        self._channel_list = []
        self._m3u8 = "https://idx.jzxfay.com"
        self._ts = "https://segs.jzxfay.com"
        self._pic = "https://mmt.maimaitom.com"
        self._proxy_base_url = None
        self._ok = False

    def getName(self):
        return self.name

    def getDependence(self):
        return ""

    def getProxyUrl(self):
        return self._proxy_root() + "?do=py"

    def _proxy_root(self):
        """自动识别本机壳子实际监听的代理端口。

        FongMi 系壳子（OK影视/影视仓等）的本地代理从 9978 起占用，
        如果机器上还装了别的同类 App，端口会顺延（9979/9980…）。
        写死 9978 会打到别的 App 的代理上，播放立刻 404。
        这里按 /proc/net/tcp{,6} 中「本进程 uid 正在监听」的端口来判断。
        """
        if self._proxy_base_url:
            return self._proxy_base_url
        port = None
        uid = None
        try:
            uid = os.getuid()
        except Exception:
            try:
                with open("/proc/self/status", "r") as fp:
                    for ln in fp:
                        if ln.startswith("Uid:"):
                            uid = int(ln.split()[1])
                            break
            except Exception:
                uid = None
        found = []
        for path in ("/proc/net/tcp", "/proc/net/tcp6"):
            try:
                with open(path, "r") as fp:
                    lines = fp.read().splitlines()[1:]
            except Exception:
                continue
            for ln in lines:
                p = ln.split()
                if len(p) < 8 or p[3] != "0A":  # 0A = LISTEN
                    continue
                try:
                    port_hex = p[1].split(":")[1]
                    listen_port = int(port_hex, 16)
                    owner = int(p[7])
                except Exception:
                    continue
                if 9977 <= listen_port <= 10020 and (uid is None or owner == uid):
                    found.append(listen_port)
        if found:
            port = sorted(found)[0]
        self._proxy_base_url = "http://127.0.0.1:%d/proxy/x.m3u8" % (port or 9978)
        return self._proxy_base_url

    def isVideoFormat(self, url):
        if not url:
            return False
        u = str(url).lower()
        return any(x in u for x in (".m3u8", ".mp4", ".flv", "proxy?do=py"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.extend = extend
        elif isinstance(extend, str) and extend.strip():
            try:
                self.extend = json.loads(extend)
            except Exception:
                self.extend = {}
        else:
            self.extend = {}
        try:
            self._cfg()
        except Exception:
            pass

    # ---------- 请求 ----------
    def _canon(self, o):
        if isinstance(o, list):
            return "[" + ",".join(self._canon(x) for x in o) + "]"
        if isinstance(o, dict):
            return "{" + ",".join(
                '"%s":%s' % (k, self._canon("" if o[k] is None else o[k]))
                for k in sorted(o.keys())
            ) + "}"
        s = str("" if o is None else o).replace("\\", "\\\\").replace('"', '\\"')
        return '"%s"' % s

    def _sign(self, data):
        body = dict(data)
        body["sjStr"] = "".join(random.choice(string.ascii_letters + string.digits) for _ in range(16))
        body["sign"] = hashlib.md5((self._canon(body) + self.salt).encode()).hexdigest().lower()
        return body

    def _api(self, path, data=None):
        data = dict(data or {})
        mid = str(int(time.time() * 1000)) + "".join(
            random.choice(string.ascii_lowercase + string.digits) for _ in range(12)
        )
        payload = dict(data)
        payload["client"] = self.client
        payload["matchId"] = mid
        for k in list(payload):
            if payload[k] is None:
                del payload[k]
        signed = self._sign(payload)
        plain = json.dumps(
            {k: signed[k] for k in sorted(signed.keys())},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        ct = base64.b64encode(
            aes_cbc_encrypt(plain.encode(), self.aes_key, self.aes_iv)
        ).decode()
        req = urllib.request.Request(
            self.api + path,
            data=json.dumps({"ct": ct}).encode(),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "User-Agent": self.UA,
                "client": self.client,
                "matchId": mid,
                "Origin": self.web,
                "Referer": self.web + "/",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=20, context=self._ssl) as r:
                text = r.read().decode("utf-8", "replace").strip()
        except Exception:
            return {}
        if text.startswith("{") and '"code"' in text[:40]:
            try:
                return json.loads(text)
            except Exception:
                return {}
        if text.startswith('"') and text.endswith('"'):
            try:
                text = json.loads(text)
            except Exception:
                return {}
        try:
            plain = aes_cbc_decrypt(
                base64.b64decode(text), self.aes_key, self.aes_iv
            ).decode("utf-8", "replace")
        except Exception:
            return {}
        try:
            plain = gzip.decompress(base64.b64decode(plain)).decode("utf-8", "replace")
        except Exception:
            pass
        try:
            return json.loads(plain)
        except Exception:
            return {}

    def _cfg(self):
        if self._ok:
            return
        r = self._api("/iosApi/iosOther/getIosPubConfig")
        routes = (r.get("data") or {}).get("newMultiChannel") or []
        pick = None
        for it in routes:
            if str(it.get("defaultRoute")) == "1":
                pick = it
                break
        if not pick and routes:
            pick = routes[0]
        if pick:
            if pick.get("urlM3u8"):
                self._m3u8 = str(pick["urlM3u8"]).rstrip("/")
            if pick.get("urlTs"):
                self._ts = str(pick["urlTs"]).rstrip("/")
        self._pic = "https://mmt.maimaitom.com"
        self._ok = True

    def _pic_url(self, url):
        if not url:
            return ""
        try:
            path = urllib.parse.urlparse(str(url).strip()).path or ""
            return self._pic + path if path else str(url)
        except Exception:
            return str(url)

    def _m3u8_url(self, path):
        path = str(path or "").strip()
        if not path:
            return ""
        if path.startswith("http"):
            try:
                path = urllib.parse.urlparse(path).path
            except Exception:
                pass
        if not path.startswith("/"):
            path = "/" + path
        return self._m3u8 + path

    def _load_channels(self):
        if self._channel_list:
            return self._channel_list
        r = self._api("/iosApi/iosChannel/iosMasterChannel")
        out = []
        for g in r.get("data") or []:
            for ch in g.get("channelResultList") or []:
                cid = str(ch.get("channelId") or "")
                name = str(ch.get("channelName") or "").strip()
                if cid and name:
                    out.append({"type_id": cid, "type_name": name})
        self._channel_list = out
        return out

    # ---------- 蜂蜜接口 ----------
    def homeContent(self, filter=False):
        cl = self._load_channels()
        return {"class": cl, "filters": {c["type_id"]: [] for c in cl}}

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        pg = int(pg) if pg else 1
        r = self._api(
            "/iosApi/iosChannel/getIosProductListByChannelId",
            {
                "channelId": str(tid),
                "isFlag": "0",
                "oprationType": "0",
                "pageIndex": pg,
                "pageSize": 20,
            },
        )
        data = r.get("data") or {}
        videos = []
        for it in data.get("records") or []:
            vid = str(it.get("id") or "")
            title = str(it.get("title") or "").strip()
            if not vid or not title:
                continue
            videos.append(
                {
                    "vod_id": "%s|%s|%s" % (vid, tid, it.get("type") or "2"),
                    "vod_name": title,
                    "vod_pic": self._pic_url(it.get("cover") or ""),
                    "vod_remarks": str(it.get("times") or ""),
                }
            )
        return {
            "list": videos,
            "page": pg,
            "pagecount": int(data.get("pages") or pg),
            "limit": 20,
            "total": int(data.get("total") or len(videos)),
        }

    def detailContent(self, ids):
        if isinstance(ids, str):
            ids = [ids]
        elif not isinstance(ids, (list, tuple)):
            ids = [str(ids)]
        self._cfg()
        out = []
        for raw in ids:
            try:
                p = str(raw).split("|")
                vid, ch, typ = p[0], (p[1] if len(p) > 1 else "0"), (p[2] if len(p) > 2 else "2")
                r = self._api(
                    "/iosApi/iosDetail/getIosVideoDetail",
                    {"id": vid, "channelId": ch, "type": typ},
                )
                d = r.get("data") or {}
                if not d:
                    continue
                m3u8 = self._m3u8_url(d.get("url") or "")
                if not m3u8:
                    continue
                # 详情只放密文地址，播放时再走代理
                out.append(
                    {
                        "vod_id": raw,
                        "vod_name": str(d.get("title") or ("视频" + vid)),
                        "vod_pic": self._pic_url(d.get("cover") or ""),
                        "vod_remarks": str(d.get("times") or ""),
                        "vod_content": str(d.get("channelName") or ""),
                        "vod_actor": "",
                        "vod_director": "",
                        "vod_year": "",
                        "vod_area": "",
                        "vod_play_from": self.name,
                        "vod_play_url": "正片$%s" % m3u8,
                    }
                )
            except Exception:
                continue
        return {"list": out}

    def searchContent(self, key, quick=False, pg=1):
        pg = int(pg) if pg else 1
        groups = self._api("/iosApi/iosChannel/iosMasterChannel").get("data") or []
        gid = str(groups[0].get("channelGroupId") or "") if groups else ""
        r = self._api(
            "/iosApi/iosDetail/iosSearchLongVideoPage",
            {
                "channelGroupId": gid,
                "keyWord": str(key),
                "orderFlag": "0",
                "pageIndex": pg,
                "pageSize": 20,
            },
        )
        data = r.get("data") or {}
        videos = []
        for it in data.get("records") or []:
            vid = str(it.get("id") or "")
            title = str(it.get("title") or "").strip()
            if not vid or not title:
                continue
            videos.append(
                {
                    "vod_id": "%s|%s|%s"
                    % (vid, it.get("channelId") or "0", it.get("type") or "2"),
                    "vod_name": title,
                    "vod_pic": self._pic_url(it.get("cover") or ""),
                    "vod_remarks": str(it.get("times") or ""),
                }
            )
        return {
            "list": videos,
            "page": pg,
            "pagecount": int(data.get("pages") or (pg if videos else 0)),
            "limit": 20,
            "total": int(data.get("total") or len(videos)),
        }

    def playerContent(self, flag, id, vipFlags=None):
        """蜂蜜标准：id=密文 m3u8 → 包本地代理（末尾带 .m3u8，播放器才会按 HLS 解析）。"""
        if not id:
            return {"parse": 0, "url": "", "header": {}}
        url = str(id).strip()
        if "proxy?do=py" in url or "/proxy?do=py" in url:
            play = url
        else:
            play = "%s?do=py&url=%s" % (self._proxy_root(), urllib.parse.quote(url, safe=""))
        return {
            "parse": 0,
            "jx": 0,
            "url": play,
            "header": {
                "User-Agent": self.UA,
                "Referer": self.web + "/",
                "Origin": self.web,
            },
        }

    def _rewrite(self, text, src):
        """相对分片：先相对密文 m3u8 路径解析，再换到 urlTs 域名（与站内 JS 一致）。"""
        base = src.rsplit("/", 1)[0] + "/"
        lines = []
        for line in text.splitlines():
            s = line.strip()
            if s.startswith("#EXT-X-KEY:"):
                m = re.search(r'URI="([^"]+)"', line)
                if m:
                    uri = m.group(1)
                    if uri.startswith("/keys"):
                        abs_u = self._m3u8.rstrip("/") + uri
                    elif uri.startswith("http"):
                        abs_u = uri
                    else:
                        abs_u = urllib.parse.urljoin(base, uri)
                    line = re.sub(r'URI="[^"]+"', 'URI="%s"' % abs_u, line)
                lines.append(line)
                continue
            if not s or s.startswith("#"):
                lines.append(line)
                continue
            if s.startswith("http"):
                lines.append(s)
                continue
            # 相对路径：按 m3u8 所在目录展开，pathname 挂到 ts 域
            try:
                resolved = urllib.parse.urljoin(base, s)
                path = urllib.parse.urlparse(resolved).path
            except Exception:
                path = "/" + s.lstrip("/")
            if not path.startswith("/"):
                path = "/" + path
            lines.append(self._ts.rstrip("/") + path)
        return "\n".join(lines) + "\n"

    def localProxy(self, param):
        """解密密文 m3u8，返回明文列表（四元组）。"""
        if not param:
            return [404, "text/plain", "", None]
        url = param.get("url") or param.get("path") or ""
        if not url:
            return [404, "text/plain", "", None]
        try:
            url = urllib.parse.unquote(str(url))
        except Exception:
            url = str(url)
        try:
            self._cfg()
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": self.UA,
                    "Referer": self.web + "/",
                    "Origin": self.web,
                    "Accept": "*/*",
                },
            )
            with urllib.request.urlopen(req, timeout=25, context=self._ssl) as r:
                raw = r.read()
            text = raw.decode("utf-8", "replace").strip()
            plain = aes_ecb_decrypt(base64.b64decode(text), self.m3u8_key).decode(
                "utf-8", "replace"
            )
            if "#EXTM3U" not in plain:
                return [404, "text/plain", "", None]
            body = self._rewrite(plain, url).encode("utf-8")
            return [200, "application/vnd.apple.mpegurl", body, None]
        except Exception:
            return [404, "text/plain", "", None]


if __name__ == "__main__":
    sp = Spider()
    sp.init("{}")
    print("蜂蜜版 草莓视频 自测")
    h = sp.homeContent()
    print("分类", len(h.get("class", [])))
    if h.get("class"):
        c = sp.categoryContent(h["class"][0]["type_id"], 1)
        print("列表", len(c.get("list", [])), (c["list"][0]["vod_pic"][:50] if c.get("list") else ""))
        if c.get("list"):
            d = sp.detailContent([c["list"][0]["vod_id"]])
            item = (d.get("list") or [{}])[0]
            enc = (item.get("vod_play_url") or "").split("$", 1)[-1]
            print("密文", enc[:70])
            pc = sp.playerContent(sp.name, enc)
            print("代理", (pc.get("url") or "")[:90])
            code, mime, body, _ = sp.localProxy({"url": enc})
            print("解密", code, mime, (body[:40] if body else None))
    print("搜索", len(sp.searchContent("丝袜", False, 1).get("list", [])))
