# 官方聚合 FongMi 爬虫 v2.0.0 免部署版（nl373，2026-12-21；基底 Roman v1.0.1）
#‍​​‌‌​​‌​​​‌‌​​​‌​​‌‌​​‌‌​​‌‌​​‌​​​‌‌​​‌‌​​‌‌​​​‌​​‌‌​​​‌​​‌‌​​‌‌​​‌‌‌​​​​​‌‌‌​​​‍
import base64
import gzip
import hashlib
import hmac
import json
import os
import re
import time
from html import unescape
from urllib.parse import quote
from urllib.parse import unquote
from urllib.parse import urljoin
from urllib.parse import urlparse

from lxml import etree

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36"
)
TIMEOUT_MS = 0X1F40
PAGE_SIZE = 30



ENTRY_ORIGIN = ("https"+"://aibox.eu.org")
ENTRY_HOST = ('aibox.'+'eu.org')
RELAY_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
    "Mobile/15E148 Safari/604.1"
)
DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
PREFIX_TTL = 600
PLAYLIST_TTL = 1_800
RESULT_TTL = 1_800
HEALTH_TTL = 0X708
MAIN_TIMEOUT_MS = 8000
AUX_TIMEOUT_MS = 4000
SEG_TIMEOUT_MS = 8000
LINE_ORDER = ["aibox", "789", "wsyzy"]


def _b64url(raw):
    text = base64.b64encode(raw).decode("ascii")
    return text.replace("+", "-").replace("/", "_").rstrip("=")


def _b64_decode_text(value):
    text = str(value or "").strip()
    text = text.replace("-", "+").replace("_", "/")
    pad = len(text) % 4
    if pad:
        text += "=" * (4 - pad)
    return base64.b64decode(text).decode("utf-8", "ignore")


def _hkdf_sha256(ikm, salt, info, length):
    if not salt:
        salt = bytes(32)
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    out = b""
    block = b""
    counter = 1
    while len(out) < length:
        block = hmac.new(
            prk, block + info + bytes([counter]), hashlib.sha256
        ).digest()
        out += block
        counter += 1
    return out[:length]


_P256_P = int(
    ('ff'+'ffffff00000001000000000000000000000000ffffffffffffffffffffffff'),
    16
)
_P256_A = _P256_P - 3
_P256_B = int(
    ("5ac635d8"+"aa3a93e7b3ebbd55769886bc651d06b0cc53b0f63bce3c3e27d2604b"),
    16
)
_P256_GX = int(
    ("6b17d"+"1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296"),
    16
)
_P256_GY = int(
    ('4fe342e'+'2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5'),
    16
)
_P256_N = int(
    ('ff'+'ffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551'),
    16
)


def _p256_jac_double(point):
    x, y, z = point
    if z == 0 or y == 0:
        return (0, 1, 0)
    y2 = y * y % _P256_P
    s = 4 * x * y2 % _P256_P
    z2 = z * z % _P256_P
    m = (3 * (x - z2) * (x + z2)) % _P256_P
    x3 = (m * m - 2 * s) % _P256_P
    y3 = (m * (s - x3) - 8 * y2 * y2) % _P256_P
    z3 = 2 * y * z % _P256_P
    return (x3, y3, z3)


def _p256_jac_add(p1, p2):
    x1, y1, z1 = p1
    x2, y2, z2 = p2
    if z1 == 0:
        return p2
    if z2 == 0:
        return p1
    z1z1 = z1 * z1 % _P256_P
    z2z2 = z2 * z2 % _P256_P
    u1 = x1 * z2z2 % _P256_P
    u2 = x2 * z1z1 % _P256_P
    s1 = y1 * z2 % _P256_P * z2z2 % _P256_P
    s2 = y2 * z1 % _P256_P * z1z1 % _P256_P
    if u1 == u2:
        if s1 != s2:
            return (0, 1, 0)
        return _p256_jac_double(p1)
    h = (u2 - u1) % _P256_P
    r = (s2 - s1) % _P256_P
    h2 = h * h % _P256_P
    h3 = h * h2 % _P256_P
    x3 = (r * r - h3 - 2 * u1 * h2) % _P256_P
    y3 = (r * (u1 * h2 - x3) - s1 * h3) % _P256_P
    z3 = h * z1 % _P256_P * z2 % _P256_P
    return (x3, y3, z3)


def _p256_mul(scalar, point):
    result = (0, 1, 0)
    addend = (point[0], point[1], 1)
    value = scalar
    while value:
        if value & 1:
            result = _p256_jac_add(result, addend)
        addend = _p256_jac_double(addend)
        value >>= 1
    if result[2] == 0:
        return None
    z_inv = pow(result[2], -1, _P256_P)
    z_inv2 = z_inv * z_inv % _P256_P
    x = result[0] * z_inv2 % _P256_P
    y = result[1] * z_inv2 % _P256_P * z_inv % _P256_P
    return (x, y)


def _p256_parse_pub(raw):
    data = bytes(raw)
    if len(data) != 65 or data[0] != 4:
        raise ValueError(("bad publ"+"ic key"))
    x = int.from_bytes(data[1:33], "big")
    y = int.from_bytes(data[33:65], "big")
    if x >= _P256_P or y >= _P256_P:
        raise ValueError(('public'+' key coordinate out of range'))
    if (y * y - (x * x * x + _P256_A * x + _P256_B)) % _P256_P != 0:
        raise ValueError(('public k'+'ey not on curve'))
    return (x, y)


def _gen_keypair():
    while True:
        private = int.from_bytes(os.urandom(32), "big") % _P256_N
        if private:
            break
    point = _p256_mul(private, (_P256_GX, _P256_GY))
    public = b"\x04" + point[0].to_bytes(32, "big")
    public += point[1].to_bytes(32, "big")
    return (private, point, public)


def _derive_shared(keypair, server_public):
    point = _p256_mul(keypair[0], _p256_parse_pub(server_public))
    if point is None:
        raise ValueError(('sha'+'red secret failed'))
    return point[0].to_bytes(32, "big")


def _gf_mul(a, b):
    result = 0
    while b:
        if b & 1:
            result ^= a
        a = ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else (a << 1) & 0xFF
        b >>= 1
    return result


def _build_sbox():
    table = []
    for value in range(256):
        inverse = 0
        if value:
            inverse = 1
            base = value
            exponent = 254
            while exponent:
                if exponent & 1:
                    inverse = _gf_mul(inverse, base)
                base = _gf_mul(base, base)
                exponent >>= 1
        mixed = inverse
        rotated = inverse
        for _round in range(4):
            rotated = ((rotated << 1) | (rotated >> 7)) & 0xFF
            mixed ^= rotated
        table.append(mixed ^ 0x63)
    return table


_SBOX = _build_sbox()
_RCON = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54, 108, 216, 171, 77]


def _aes_expand_key(key):
    words = []
    for index in range(0, len(key), 4):
        words.append(list(key[index:index + 4]))
    total = 4 * (len(key) // 4 + 7)
    for index in range(len(words), total):
        temp = list(words[index - 1])
        if index % (len(key) // 4) == 0:
            temp = [
                _SBOX[temp[1]] ^ _RCON[index // (len(key) // 4) - 1],
                _SBOX[temp[2]],
                _SBOX[temp[3]],
                _SBOX[temp[0]]
            ]
#‍​​‌‌​​‌​​​‌‌​​​‌​​‌‌​​‌‌​​‌‌​​‌​​​‌‌​​‌‌​​‌‌​​​‌​​‌‌​​​‌​​‌‌​​‌‌​​‌‌‌​​​​​‌‌‌​​​‍
        elif len(key) > 24 and index % (len(key) // 4) == 4:
            temp = [_SBOX[byte] for byte in temp]
        words.append([
            words[index - len(key) // 4][pos] ^ temp[pos]
            for pos in range(4)
        ])
    return words


def _aes_encrypt_block(key_words, block):
    state = [block[index] ^ key_words[index // 4][index % 4]
             for index in range(16)]
    rounds = len(key_words) // 4 - 1
    for round_index in range(1, rounds + 1):
        state = [_SBOX[byte] for byte in state]
        shifted = [0] * 16
        for row in range(4):
            for col in range(4):
                shifted[row + 4 * col] = state[
                    row + 4 * ((col + row) % 4)
                ]
        state = shifted
        if round_index < rounds:
            mixed = [0] * 16
            for col in range(4):
                base = 4 * col
                a0 = state[base]
                a1 = state[base + 1]
                a2 = state[base + 2]
                a3 = state[base + 3]
                mixed[base] = (
                    _gf_mul(a0, 2) ^ _gf_mul(a1, 3) ^ a2 ^ a3
                )
                mixed[base + 1] = (
                    a0 ^ _gf_mul(a1, 2) ^ _gf_mul(a2, 3) ^ a3
                )
                mixed[base + 2] = (
                    a0 ^ a1 ^ _gf_mul(a2, 2) ^ _gf_mul(a3, 3)
                )
                mixed[base + 3] = (
                    _gf_mul(a0, 3) ^ a1 ^ a2 ^ _gf_mul(a3, 2)
                )
            state = mixed
        state = [
            state[index] ^ key_words[4 * round_index + index // 4][
                index % 4
            ]
            for index in range(16)
        ]
    return bytes(state)


def _ghash_mul(x, y):
    result = 0
    value = y
    for index in range(128):
        if (x >> (127 - index)) & 1:
            result ^= value
        if value & 1:
            value = (value >> 1) ^ 0xE1000000000000000000000000000000
        else:
            value >>= 1
    return result


def _pad16(data):
    rest = len(data) % 16
    if rest:
        return data + bytes(16 - rest)
    return data


def _aes_gcm_decrypt(key, iv, aad, cipher_and_tag):
    if len(cipher_and_tag) < 16:
        raise ValueError(("ciph"+"ertext too short"))
    cipher = cipher_and_tag[:-16]
    tag = cipher_and_tag[-16:]
    words = _aes_expand_key(key)
    hash_key = int.from_bytes(
        _aes_encrypt_block(words, bytes(16)), "big"
    )
    if len(iv) == 12:
        counter0 = iv + b"\x00\x00\x00\x01"
    else:
        padded = _pad16(iv)
        length_block = (len(iv) * 8).to_bytes(16, "big")
        acc = 0
        for index in range(0, len(padded), 16):
            block = int.from_bytes(padded[index:index + 16], "big")
            acc = _ghash_mul(acc ^ block, hash_key)
        acc = _ghash_mul(acc ^ int.from_bytes(length_block, "big"),
                         hash_key)
        counter0 = acc.to_bytes(16, "big")
    acc = 0
    for chunk in (_pad16(aad), _pad16(cipher)):
        for index in range(0, len(chunk), 16):
            block = int.from_bytes(chunk[index:index + 16], "big")
            acc = _ghash_mul(acc ^ block, hash_key)
    length_block = (len(aad) * 8).to_bytes(8, "big")
    length_block += (len(cipher) * 8).to_bytes(8, "big")
    acc = _ghash_mul(acc ^ int.from_bytes(length_block, "big"), hash_key)
    mask = _aes_encrypt_block(words, counter0)
    expected = bytes(
        acc.to_bytes(16, "big")[index] ^ mask[index]
        for index in range(16)
    )
    if not hmac.compare_digest(expected, tag):
        raise ValueError(("gcm tag"+" mismatch"))
    plain = bytearray()
    counter = int.from_bytes(counter0, "big")
    for index in range(0, len(cipher), 16):
        counter = (counter & ~4_294_967_295) | ((counter + 1) & 4_294_967_295)
        stream = _aes_encrypt_block(words, counter.to_bytes(16, "big"))
        chunk = cipher[index:index + 16]
        for pos in range(len(chunk)):
            plain.append(chunk[pos] ^ stream[pos])
    return bytes(plain)


def _gcm_decrypt(key, iv, aad, cipher_and_tag):
    return _aes_gcm_decrypt(key, iv, aad, cipher_and_tag)


def _registrable_domain(host):
    parts = str(host or "").lower().split(".")
    if len(parts) <= 2:
        return ".".join(parts)
    return ".".join(parts[-2:])


def _is_proxy_seg_host(host):
    domain = _registrable_domain(host)
    return domain == ('tyghyj.'+'com')


def _detect_platform(page_url):
    host = (urlparse(str(page_url or "")).hostname or "").lower()
    if "mgtv.com" in host:
        return "mgtv"
    if ("iqiyi"+".com") in host:
        return "iqiyi"
    if "v.qq.com" in host:
        return "qq"
    if ('youku.'+'com') in host:
        return "youku"
    if ("bilibili"+".com") in host:
        return "bili"
    return ""


def _normalize_title(value):
    text = str(value or "").lower()
    text = re.sub(r"[\s\-_·:：,，.。!！?？'\"“”‘’()（）\[\]【】]", "", text)
    return text


def _title_candidates(title):
    text = str(title or "").strip()
    candidates = []
    if text:
        candidates.append(_normalize_title(text))
    stripped = re.sub(r"第[一二三四五六七八九十\d]+季.*$", "", text)
    stripped = stripped.strip()
    if stripped and _normalize_title(stripped) not in candidates:
        candidates.append(_normalize_title(stripped))
    return candidates


def _parse_episode_number(ep_name, ep_index):
    text = str(ep_name or "")
    match = re.search(r"第\s*(\d+)\s*[集话期]", text)
    if match:
        return int(match.group(1))
    match = re.search(r"(\d+)", text)
    if match:
        return int(match.group(1))
    try:
        return int(ep_index)
    except Exception:
        return None


def _parse_wsyzy_episodes(play_url):
    episodes = []
    for chunk in str(play_url or "").split("#"):
        if "$" not in chunk:
            continue
        name, uri = chunk.split("$", 1)
        name = name.strip()
        uri = uri.strip()
        if name and re.match(r"https?://", uri):
            episodes.append((name, uri))
    return episodes


_PL_CACHE = {}



CATEGORIES = [
    ["iqiyi_tv", "爱奇艺·电视剧"],
    [("i"+"qiyi_movie"), "爱奇艺·电影"],
    [('i'+'qiyi_variety'), "爱奇艺·综艺"],
    [('iq'+'iyi_anime'), "爱奇艺·动漫"],
    [("iqiyi_do"+"cu"), "爱奇艺·纪录片"],
    [("iqiyi"+"_short"), "爱奇艺·短剧"],
    ["qq_tv", "腾讯·电视剧"],
    ["qq_movie", "腾讯·电影"],
    [('qq_vari'+'ety'), "腾讯·综艺"],
    ["qq_anime", "腾讯·动漫"],
    ["qq_docu", "腾讯·纪录片"],
    ["youku_tv", "优酷·电视剧"],
    [('yo'+'uku_movie'), "优酷·电影"],
    [("youku_va"+"riety"), "优酷·综艺"],
    [('youku_'+'anime'), "优酷·动漫"],
    [('youku_do'+'cu'), "优酷·纪录片"],
    [('mgt'+'v_variety'), "芒果·综艺"],
    ["mgtv_tv", "芒果·电视剧"],
    [("mgtv"+"_movie"), "芒果·电影"],
    [("bili_an"+"ime"), "B站·番剧"],
    [("bili_guo"+"chuang"), "B站·国创"],
    ["bili_tv", "B站·电视剧"],
    [('bili_mo'+'vie'), "B站·电影"],
    [("bili_"+"docu"), "B站·纪录片"],
    [('bili_v'+'ariety'), "B站·综艺"]
]
IQIYI_CHANNELS = {
    "iqiyi_tv": "2",
    ("iqiyi_mo"+"vie"): "1",
    ("i"+"qiyi_variety"): "6",
    ('i'+'qiyi_anime'): "4",
    ('iq'+'iyi_docu'): "3",
    ("iqiyi_sh"+"ort"): "35"
}
MGTV_CHANNELS = {
    ("mgtv_"+"variety"): "1",
    "mgtv_tv": "2",
    ('mgtv_mo'+'vie'): "3"
}
BILI_TYPES = {
    ('bi'+'li_anime'): "1",
    ("bili_guo"+"chuang"): "4",
    "bili_tv": "5",
    ('bili_m'+'ovie'): "2",
    ('bili_doc'+'u'): "3",
    ('bil'+'i_variety'): "7"
}
QQ_CHANNELS = {
    "qq_tv": "100113",
    "qq_movie": "100173",
    ("qq_v"+"ariety"): "100109",
    "qq_anime": "100119",
    "qq_docu": "100105"
}
YOUKU_SLUGS = {
    "youku_tv": "webtv",
    ("youku_m"+"ovie"): "webmovie",
    ("youku_va"+"riety"): ('webvari'+'ety'),
    ("youku"+"_anime"): "webcomic",
    ('youku_'+'docu'): ("webdocum"+"entary")
}
QQ_OPTIONS = {
    "qq_tv": [
        ["sort", "排序", [
            ["最热", "75"],
            ["最新上架", "79"],
            ["高分好评", "85"],
        ]],
        ["itype", "类型", [
            ["类型", "-1"],
            ["爱情", "1"],
            ["都市", "2"],
            ["青春", "3"],
            ["奇幻", "4"],
            ["武侠", "5"],
            ["古装", "6"],
            ["科幻", "7"],
            ["猎奇", "8"],
            ["竞技", "9"],
            ["传奇", "10"],
            ["逆袭", "19"],
            ["军旅", "11"],
            ["家庭", "12"],
            ["喜剧", "13"],
            ["悬疑", "14"],
            ["权谋", "15"],
            ["革命", "16"],
            ["现实", "17"],
            ["刑侦", "18"],
            ["民国", "20"],
            ["IP改编", "21"],
        ]],
        ["ipay", "资费", [
            ["资费", "-1"],
            ["免费", "1"],
            ["限免", "2"],
            ["会员", "3"],
        ]],
        ["iarea", "地区", [
            ["地区", "-1"],
            ["内地", "0"],
            ["中国香港", "14"],
            ["中国台湾", "4"],
            ["美国", "8"],
            ["泰国", "9"],
            ["英国", "1"],
            ["韩国", "5"],
            ["日本", "10"],
            ["其他", "9999"],
        ]],
        ["iyear", "年份", [
            ["年份", "-1"],
            ["即将上线", "1"],
            ["2026", "2026"],
            ["2025", "2025"],
            ["2024", "2"],
            ["2023", "3"],
            ["2022", "4"],
            ["2021", "5"],
            [("2"+"020-2016"), "6"],
            [('2'+'015-2011'), "7"],
            [('20'+'10-2000'), "8"],
            ["更早", "9"],
        ]],
        ["theater", "剧场", [
            ["剧场", "-1"],
            ["X剧场", "1"],
            ["板凳单元", "2"],
            ["萤火单元", "3"],
            ["十分剧场", "4"],
        ]],
        ["award", "获奖", [
            ["奖项", "-1"],
            ["白玉兰奖", "1"],
            ["飞天奖", "2"],
            ["金鹰奖", "3"],
        ]],
    ],
    "qq_movie": [
        ["sort", "排序", [
            ["最热", "75"],
            ["最新", "83"],
            ["高分好评", "81"],
        ]],
        ["itype", "类型", [
            ["类型", "-1"],
            ["动作", "4"],
            ["喜剧", "3"],
            ["爱情", "5"],
            ["科幻", "12"],
            ["犯罪", "6"],
            ["冒险", "7"],
            ["恐怖", "11"],
            ["动画", "15"],
            ["战争", "8"],
            ["悬疑", "10"],
            ["灾难", "25"],
            ["青春", "26"],
        ]],
        ["ipay", "免费/VIP", [
            ["资费", "-1"],
            ["免费", "1"],
            ["会员", "8"],
            ["付费", "4"],
            ["限免", "3300"],
        ]],
        ["iarea", "地区", [
            ["地区", "-1"],
            ["内地", "100024"],
            ["中国香港", "100025"],
            ["中国台湾", "100026"],
            ["美国", "100029"],
            ["日本", "100027"],
            ["韩国", "100028"],
            ["泰国", "100031"],
            ["印度", "100030"],
            ["英国", "15"],
            ["法国", "16"],
            ["德国", "17"],
            ["加拿大", "18"],
            ["西班牙", "19"],
            ["意大利", "20"],
            ["澳大利亚", "21"],
            ["其他", "100033"],
        ]],
        ["iyear", "年份", [
            ["年份", "-1"],
            ["即将上线", "999"],
            ["2026", "2026"],
            ["2025", "2025"],
            ["2024", "2024"],
            ["2023", "2023"],
            ["2022", "2022"],
            ["2021", "2021"],
            ["2020", "2020"],
            ["2019", "20"],
            ["2018", "2018"],
            ["2017", "1"],
            ["2016", "2"],
            ["2015", "3"],
            ["2014", "4"],
            [("2013-201"+"1"), "5"],
            [("2010-"+"2006"), "6"],
            [('2005-20'+'00'), "7"],
            ["90年代", "8"],
            ["80年代", "9"],
            ["其他", "10"],
        ]],
        ["producer", "出品方", [
            ["出品", "-1"],
            ["腾讯出品", "1"],
            ["索尼", "2"],
            ["派拉蒙", "3"],
            ["迪士尼", "4"],
            ["环球", "5"],
            ["华谊", "6"],
            ["华纳", "7"],
            ["光线", "8"],
            ["BBC", "10"],
            ["20世纪影业", "11"],
            ["开心麻花", "12"],
        ]],
        [('ch'+'aracteristic'), "院线/网络", [
            ["其他", "-1"],
            ["院线电影", "1"],
            ["网络电影", "2"],
            ["独播", "5"],
            ["原声", "8"],
            ["粤语", "9"],
            ["获奖佳片", "6"],
        ]],
    ],
    ("qq_varie"+"ty"): [
        ["sort", "排序", [
            ["最热", "75"],
            ["最近更新", "23"],
            ["高分好评", "85"],
        ]],
        ["itype", "类型", [
            ["类型", "-1"],
            ["游戏", "10"],
            ["脱口秀", "2"],
            ["音乐舞台", "11"],
            ["情感", "12"],
            ["生活", "22"],
            ["职场", "20"],
            ["喜剧", "14"],
            ["美食", "19"],
            ["潮流运动", "21"],
            ["竞技", "24"],
            ["影视", "16"],
            ["电竞", "15"],
            ["推理", "25"],
            ["访谈", "3"],
            ["亲子", "17"],
            ["文化", "26"],
            ["互动", "23"],
            ["晚会", "6"],
            ["资讯", "7"],
        ]],
        ["ipay", "资费", [
            ["资费", "-1"],
            ["免费", "1"],
            ["会员", "6"],
        ]],
        [('exclus'+'ive'), "自制/独播", [
            ["出品", "-1"],
            ["腾讯自制", "1"],
            ["独播", "2"],
        ]],
        ["iarea", "地区", [
            ["地区", "-1"],
            ["国内", "1"],
            ["海外", "2"],
        ]],
        ["iyear", "年份", [
            ["年份", "-1"],
            ["2026", "2026"],
            ["2025", "2025"],
            ["2024", "2024"],
            ["2023", "2023"],
            ["2022", "2022"],
            ["2021", "2021"],
            ["2020", "50"],
            ["2019", "7"],
            ["2018", "1"],
            ["2017", "2"],
            ["2016", "3"],
            ["2015", "4"],
            ["2014", "5"],
            ["2013", "6"],
            ["2012", "2012"],
            ["2011", "2011"],
            ["2010", "2010"],
            ["更早", "99"],
        ]],
    ],
    "qq_anime": [
        ["sort", "排序", [
            ["最热", "75"],
            ["最近更新", "23"],
            ["高分好评", "85"],
        ]],
        ["iarea", "地区", [
            ["地区", "-1"],
            ["内地", "1"],
            ["日本", "2"],
            ["欧美", "3"],
            ["其他", "4"],
        ]],
        ["ipay", "免费/VIP", [
            ["资费", "-1"],
            ["免费", "867"],
            ["会员", "6"],
            ["限免", "3300"],
        ]],
        ["itype", "类型", [
            ["类型", "-1"],
            ["玄幻", "9"],
            ["科幻", "4"],
            ["奇幻", "21"],
            ["武侠", "13"],
            ["仙侠", "23"],
            ["都市", "24"],
            ["恋爱", "7"],
            ["搞笑", "1"],
            ["冒险", "2"],
            ["悬疑", "17"],
            ["竞技", "20"],
            ["日常", "15"],
            ["真人", "18"],
            ["治愈", "25"],
            ["游戏", "26"],
            ["异能", "27"],
            ["历史", "19"],
            ["古风", "28"],
            ["智斗", "29"],
            ["恐怖", "30"],
            ["美食", "31"],
            ["音乐", "32"],
            ["其他", "12"],
        ]],
        ["iyear", "年份", [
            ["年份", "-1"],
            ["2026", "2026"],
            ["2025", "2025"],
            ["2024", "2024"],
            ["2023", "2023"],
            ["2022", "2022"],
            ["2021", "2021"],
            ["2020", "50"],
            ["2019", "11"],
            ["2018", "2018"],
            ["2017", "2017"],
            ["2016", "1"],
            ["2015", "2"],
            ["2014", "3"],
            ["2013", "4"],
            ["2012", "5"],
            ["2011", "6"],
            ["00年代", "7"],
            ["90年代", "8"],
            ["80年代", "9"],
            ["更早", "10"],
        ]],
        [('anime_st'+'atus'), "连载/完结", [
            ["状态", "-1"],
            ["即将上线", "46"],
            ["更新中", "44"],
            ["已完结", "45"],
        ]],
        ["item", "3D/2D", [
            ["画风", "1"],
            ["3D动画", "2"],
            ["2D动画", "3"],
            ["特摄", "4"],
            ["其他", "5"],
        ]],
    ],
    "qq_docu": [
        ["sort", "排序", [
            ["最热", "75"],
            ["最新", "74"],
            ["高分好评", "85"],
        ]],
        ["itrailer", "出品机构", [
            ["出品", "-1"],
            ["腾讯出品", "15"],
            ["央视", "8"],
            ["BBC", "1"],
            ["国家地理", "4"],
            ["探索频道", "3174"],
            ["HBO", "3175"],
            ["NHK", "2"],
            ["ITV", "3530"],
            ["历史频道", "7"],
        ]],
        ["itype", "分类", [
            ["类型", "-1"],
            ["自然", "4"],
            ["美食", "10"],
            ["社会", "3"],
            ["人文", "6"],
            ["历史", "1"],
            ["军事", "2"],
            ["科技", "8"],
            ["财经", "14"],
            ["探险", "15"],
            ["罪案", "7"],
            ["竞技", "12"],
            ["旅游", "11"],
        ]],
        ["iregion", "地区", [
            ["地区", "0"],
            ["国内", "1"],
            ["国外", "2"],
        ]],
        ["pay", "资费", [
            ["资费", "-1"],
            ["免费", "1"],
            ["会员", "2"],
            ["限免", "3"],
        ]],
#‍​​‌‌​​‌​​​‌‌​​​‌​​‌‌​​‌‌​​‌‌​​‌​​​‌‌​​‌‌​​‌‌​​​‌​​‌‌​​​‌​​‌‌​​‌‌​​‌‌‌​​​​​‌‌‌​​​‍
        ["iyear", "年份", [
            ["年份", "-1"],
            ["2026", "2026"],
            ["2025", "2025"],
            ["2024", "1"],
            ["2023", "2"],
            ["2022", "3"],
            ["2021", "4"],
            ["2020", "5"],
            [('201'+'9-2015'), "6"],
            [("2014"+"-2010"), "7"],
            [("2009-20"+"05"), "8"],
            ["更早", "9"],
        ]],
    ],
}


class _UpstreamError(RuntimeError):
    def __init__(self, message, status=0, payload=None):
        RuntimeError.__init__(self, message)
        self.status = status
        self.payload = payload


def _clean(value):
    text = str(value or "")
    text = re.sub(r"<[^>]*>", " ", text)
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _clean_name(value):
    text = _clean(value).replace("$", " ").replace("#", " ")
    return re.sub(r"\s+", " ", text).strip()


def _https_url(url):
    text = str(url or "").strip()
    if text.startswith("//"):
        text = "https:" + text
    if text.startswith("http://"):
        text = "https://" + text[7:]
    return text


def _make_id(platform, page_url, title, poster):
    parts = [
        platform,
        quote(str(page_url or ""), safe=""),
        quote(str(title or ""), safe=""),
        quote(str(poster or ""), safe="")
    ]
    return "@@".join(parts)


def _parse_id(video_id):
    parts = str(video_id or "").split("@@")
    if len(parts) < 2:
        return None
    try:
        url = unquote(parts[1] or "")
        title = unquote(parts[2]) if len(parts) > 2 else ""
        poster = unquote(parts[3]) if len(parts) > 3 else ""
    except Exception:
        return None
    if not url.startswith("http"):
        return None
    return {
        "platform": parts[0],
        "url": url,
        "title": title,
        "poster": poster
    }


def _platform_name(platform):
    names = {
        "iqiyi": "爱奇艺",
        "mgtv": "芒果TV",
        "bili": "B站",
        "youku": "优酷",
        "migu": "咪咕",
        "qq": "腾讯视频"
    }
    return names.get(platform) or "官方站"


def _play_lines(platform):
    lines = [
        ("aibox", "官方线"),
        ("789", "789备线"),
        ("wsyzy", "云库备线")
    ]
    if platform == "mgtv":
        return lines[1:]
    return lines


def _via_for_flag(flag, platform):
    for via, name in _play_lines(platform):
        if flag == name or flag == via:
            return via
    return "auto"


def _episode_value(ep_url, title, ep_index, ep_name):
    return "@@".join([
        quote(ep_url, safe=""),
        quote(title or "", safe=""),
        str(ep_index or 1),
        quote(ep_name or "", safe="")
    ])




def _card(platform, page_url, title, poster, remarks):
    return {
        "vod_id": _make_id(platform, page_url, title, poster),
        "vod_name": _clean(title),
        "vod_pic": _https_url(poster),
        ("vod_rema"+"rks"): _clean(remarks),
        "style": {
            "type": "rect",
            "ratio": 0.75
        }
    }




class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = ENTRY_ORIGIN
        self.options = {}
        self.youku_cache = {}

    def init(self, extend=""):
        self.options = {}
        self.siteUrl = ENTRY_ORIGIN
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text and not text.startswith("http"):
                try:
                    parsed = json.loads(text)
                except Exception:
                    parsed = {}
                self.options = parsed if isinstance(parsed, dict) else {}
        return None




    def isVideoFormat(self, url):
        path = str(url or "").split("?")[0].lower()
        return path.endswith(
            (".m3u8", ".mp4", ".mpd", ".mkv", ".flv", ".ts")
        )

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        self.youku_cache = {}
        return None

    def _headers(self, accept):
        return {
            ('User-Ag'+'ent'): UA,
            "Accept": accept,
            ("Accep"+"t-Language"): ('zh-CN,'+'zh;q=0.9')
        }

    def _request(self, url, accept, method="GET", body=None, extra=None):
        headers = self._headers(accept)
        if extra:
            headers.update(extra)
        options = {
            "headers": headers,
            "timeout": TIMEOUT_MS,
            ("callTime"+"out"): TIMEOUT_MS
        }
        if method == "POST":
            options["method"] = "POST"
            options["postType"] = "json"
            options["data"] = body
        resp = self.net.req(url, options)
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        return resp

    def _content_text(self, resp):
        content = resp.get("content") or ""
        if isinstance(content, bytes):
            return content.decode("utf-8", "ignore")
        return str(content)

    def _fetch_json(self, url, method="GET", body=None, extra=None):
        resp = self._request(
            url,
            ("a"+"pplication/json,text/plain,*/*"),
            method,
            body,
            extra
        )
        return self._json_from_resp(resp, url)

    def _json_from_resp(self, resp, url):
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        code = resp.get("code") or 0
        text = self._content_text(resp)
        try:
            data = json.loads(text)
        except Exception:
            data = None
        if code < 200 or code >= 300:
            message = ""
            if isinstance(data, dict):
                error = data.get("error")
                if isinstance(error, dict) and error.get("message"):
                    message = str(error.get("message"))
            raise _UpstreamError(
                message or ("请求失败 HTTP %s" % code),
                code,
                data
            )
        if not isinstance(data, dict):
            raise RuntimeError("响应不是 JSON: " + url)
        return data

    def _fetch_text(self, url):
        resp = self._request(
            url,
            ('t'+'ext/html,application/xhtml+xml,*/*')
        )
        code = resp.get("code") or 0
        if code < 200 or code >= 300:
            raise _UpstreamError("请求失败 HTTP %s" % code, code)
        return self._content_text(resp)

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _page_result(self, items, page, raw_count, has_next, exact=0):
        if exact and exact > 0:
            pagecount = -(-exact // PAGE_SIZE)
            if pagecount < 1:
                pagecount = 1
            return {
                "list": items,
                "page": page,
                ('pa'+'gecount'): pagecount,
                "limit": PAGE_SIZE,
                "total": exact
            }
        if not items:
            return {
                "list": [],
                "page": page,
                ("pagecoun"+"t"): page if raw_count else 1,
                "limit": PAGE_SIZE,
                "total": 0
            }
        if has_next or (has_next is None and raw_count >= PAGE_SIZE):
            pagecount = page + 1
        else:
            pagecount = page
        return {
            "list": items,
            "page": page,
            ("pagec"+"ount"): pagecount,
            "limit": PAGE_SIZE,
            "total": len(items)
        }

    def _iqiyi_category(self, channel_id, page):
        url = (
            "https://pcw-api.iqiyi.com/search/recommend/list"
            "?channel_id=%s&data_type=1&mode=24&page_id=%s&ret_num=30"
            % (channel_id, page)
        )
        data = self._fetch_json(url)
        if data.get("code") != "A00000":
            raise RuntimeError(
                "爱奇艺目录接口异常: %s"
                % (data.get("code") or "无业务码")
            )
        payload = data.get("data") or {}
        rows = payload.get("list") or []
        items = []
        for row in rows:
            row = row or {}
            play_url = _https_url(row.get("playUrl") or "")
            title = _clean(row.get("name") or row.get("title") or "")
            if not play_url or not title:
                continue
            remarks = "爱奇艺"
            if row.get(('latestO'+'rder')) and row.get(('vi'+'deoCount')):
                remarks += " · 更新至%s/%s集" % (
                    row.get(("latestOr"+"der")),
                    row.get(('videoC'+'ount'))
                )
            elif row.get("focus"):
                remarks += " · " + _clean(row.get("focus"))
            items.append(_card(
                "iqiyi",
                play_url,
                title,
                row.get("imageUrl") or "",
                remarks
            ))
        has_next = False
        try:
            has_next = int(payload.get("has_next") or 0) == 1
        except Exception:
            has_next = False
        return self._page_result(items, page, len(rows), has_next)

    def _mgtv_category(self, channel_id, page):
        url = (
            "https://pianku.api.mgtv.com/rider/list/pcweb/v3"
            "?allowedRC=1&platform=pcweb&channelId=%s&pn=%s"
            "&pc=30&hudong=1&_support=10000000"
            % (channel_id, page)
        )
        data = self._fetch_json(url)
        try:
            code = int(data.get("code") or 0)
        except Exception:
            code = 0
        if code != 200:
            raise RuntimeError(
                "芒果目录接口异常: %s"
                % (data.get("code") or "无业务码")
            )
        payload = data.get("data") or {}
        rows = payload.get("hitDocs") or []
        items = []
        for row in rows:
            row = row or {}
            if not row.get("clipId") or not row.get(('playPart'+'Id')):
                continue
            play_url = ('htt'+'ps://www.mgtv.com/b/%s/%s.html') % (
                row.get("clipId"),
                row.get(("play"+"PartId"))
            )
            title = _clean(row.get("title") or "")
            if not title:
                continue
            remarks = "芒果TV"
            if row.get(("updateI"+"nfo")):
                remarks += " · " + _clean(row.get(("updateIn"+"fo")))
            items.append(_card(
                "mgtv",
                play_url,
                title,
                row.get("img") or row.get("imgUrlH") or "",
                remarks
            ))
        return self._page_result(
            items,
            page,
            len(rows),
            bool(payload.get("hasMore"))
        )

    def _bili_category(self, season_type, page):
        url = (
            "https://api.bilibili.com/pgc/season/index/result"
            "?season_type=%s&page=%s&pagesize=30&order=3"
            "&sort=0&st=1&type=1"
            % (season_type, page)
        )
        data = self._fetch_json(url)
        try:
            code = int(data.get("code"))
        except Exception:
            code = -1
        if code != 0:
            raise RuntimeError(
                "B站目录接口异常: %s"
                % (data.get("message") or "无业务码")
            )
        payload = data.get("data") or {}
        rows = payload.get("list") or []
        items = []
        for row in rows:
            row = row or {}
            link = _https_url(row.get("link") or "").split("?")[0]
            title = _clean(row.get("title") or "")
            if not link or not title:
                continue
            remarks = "B站"
            if row.get(('index_s'+'how')):
                remarks += " · " + _clean(row.get(("index"+"_show")))
            items.append(_card(
                "bili",
                link,
                title,
                row.get("cover") or "",
                remarks
            ))
        has_next = False
        try:
            has_next = int(payload.get("has_next") or 0) == 1
        except Exception:
            has_next = False
        try:
            total = int(payload.get("total") or 0)
        except Exception:
            total = 0
        return self._page_result(
            items,
            page,
            len(rows),
            has_next,
            total
        )

    def _qq_category(self, channel_id, page, extend):
        pairs = []
        seen_sort = False
        if isinstance(extend, dict):
            for key in extend:
                raw = extend.get(key)
                value = str("" if raw is None else raw).strip()
                if not value:
                    continue
                if not re.match(r"^[A-Za-z0-9_]+$", str(key)):
                    continue
                if not re.match(r"^-?[A-Za-z0-9_]+$", value):
                    continue
                if key == "sort":
                    seen_sort = True
                pairs.append("%s=%s" % (key, value))
        if not seen_sort:
            pairs.insert(0, "sort=75")
        body = {
            ('page_p'+'arams'): {
                ("channel_"+"id"): channel_id,
                ("f"+"ilter_params"): "&".join(pairs),
                ('p'+'age_type'): ('op'+'eration'),
                "page_id": ("channel_"+"list")
            },
            ("page_"+"context"): {
                ('_ds_cli'+'_6970df954e7a9803_poster_offset'): str(
                    (page - 1) * PAGE_SIZE
                ),
                ('_d'+'s_cli_6970df954e7a9803_poster_size'): str(PAGE_SIZE)
            }
        }
        url = (
            "https://pbaccess.video.qq.com/"
            "trpc.multi_vector_layout.mvl_controller."
            "MVLPageHTTPService/getMVLPage?&vversion_platform=2"
        )
        extra = {
            "Referer": ("https://"+"v.qq.com/"),
            "Origin": ('https:'+'//v.qq.com')
        }
        data = self._fetch_json(url, "POST", body, extra)
        try:
            ret = int(data.get("ret"))
        except Exception:
            ret = -1
        if ret != 0 or not data.get("data"):
            raise RuntimeError(
                "腾讯目录接口异常: %s"
                % (data.get("msg") or "无业务码")
            )
        payload = data.get("data") or {}
        modules = payload.get("modules") or {}
        normal = modules.get("normal") or {}
        cards = normal.get("cards") or []
        rows = []
        for entry in cards:
            children = (entry or {}).get(('children'+'_list')) or {}
            poster_card = children.get(('pos'+'ter_card')) or {}
            for row in poster_card.get("cards") or []:
                rows.append(row)
        items = []
        for row in rows:
            row = row or {}
            params = row.get("params") or {}
            cid = _clean(params.get("cid") or row.get("id") or "")
            title = _clean(params.get("title") or "")
            if not cid or not title:
                continue
            play_url = ("http"+"s://v.qq.com/x/cover/%s.html") % cid
            first_vid = _clean(params.get(("first_v"+"id_in_set")) or "")
            if first_vid:
                play_url = (
                    ("https://"+"v.qq.com/x/cover/%s/%s.html")
                    % (cid, first_vid)
                )
            remarks = "腾讯视频"
            note = _clean(
                params.get("timelong") or params.get(('third_t'+'itle')) or ""
            )
            if note:
                remarks += " · " + note
            items.append(_card(
                "qq",
                play_url,
                title,
                params.get(("new_p"+"ic_vt"))
                or params.get(('new_pi'+'c_hz'))
                or "",
                remarks
            ))
        if not items and page == 1:
            raise RuntimeError("腾讯目录接口未返回卡片")
        return self._page_result(
            items,
            page,
            len(rows),
            bool(payload.get(("has_next"+"_page")))
        )

    def _collect_youku_cards(self, node, out):
        if isinstance(node, list):
            for child in node:
                self._collect_youku_cards(child, out)
            return
        if not isinstance(node, dict):
            return
        preview = node.get(("p"+"reviewInfo"))
        if isinstance(preview, dict):
            if preview.get("videoId") and node.get("title"):
                out.append(node)
        for key in node:
            self._collect_youku_cards(node.get(key), out)

    def _youku_initial_data(self, html_text):
        root = etree.HTML(html_text) if html_text else None
        script_text = ""
        if root is not None:
            for script in root.xpath("//script"):
                text = "".join(script.itertext())
                if ('w'+'indow.__INITIAL_DATA__') in text:
                    script_text = text
                    break
        if not script_text:
            raise RuntimeError("优酷目录页结构异常")
        marker = script_text.find(('wi'+'ndow.__INITIAL_DATA__'))
        start = script_text.find("=", marker) + 1
        if start <= 0:
            raise RuntimeError("优酷目录页结构异常")
        text = script_text[start:].strip()
        if text.endswith(";"):
            text = text[:-1]
        try:
            return json.loads(text.replace(("undefine"+"d"), "null"))
        except Exception:
            raise RuntimeError("优酷目录页解析失败")

    def _youku_category(self, slug, page):
        cached = self.youku_cache.get(slug)
        items = None
        if cached and time.time() - cached.get("at", 0) < 600:
            items = cached.get("list")
        else:
            html_text = self._fetch_text(
                ("https"+"://www.youku.com/ku/") + slug
            )
            data = self._youku_initial_data(html_text)
            rows = []
            self._collect_youku_cards(data, rows)
            items = []
            seen = {}
            for row in rows:
                action_value = str(row.get(('action_'+'value')) or "")
                mark = row.get("mark") or {}
                mark_text = _clean(mark.get("text") or "")
                if not action_value or action_value in seen:
                    continue
                if mark_text == "广告" or mark_text == "预告":
                    continue
                if row.get(('ac'+'tion_type')) == ("JUMP_TO_"+"SHOW"):
                    play_url = (
                        ('https:'+'//www.youku.com/show_page/id_z%s.html')
                        % action_value
                    )
                elif row.get(('action_t'+'ype')) == ('JUM'+'P_TO_VIDEO'):
                    play_url = (
                        ("http"+"s://v.youku.com/v_show/id_%s.html")
                        % action_value
                    )
                else:
                    continue
                seen[action_value] = True
                title = _clean(row.get("title") or "")
                if not title:
                    continue
                remarks = "优酷"
                note = _clean(row.get("lbTexts") or mark_text or "")
                if note:
                    remarks += " · " + note
                items.append(_card(
                    "youku",
                    play_url,
                    title,
                    row.get("img") or row.get("hImg") or "",
                    remarks
                ))
            if not items:
                raise RuntimeError("优酷目录页未返回卡片")
            self.youku_cache[slug] = {
                "at": time.time(),
                "list": items
            }
        pagecount = -(-len(items) // PAGE_SIZE)
        if pagecount < 1:
            pagecount = 1
        if page <= pagecount:
            page_items = items[
                (page - 1) * PAGE_SIZE:page * PAGE_SIZE
            ]
        else:
            page_items = []
        return {
            "list": page_items,
            "page": page,
            ("pagecou"+"nt"): pagecount,
            "limit": PAGE_SIZE,
            "total": len(items)
        }

    def _youku_search(self, data):
        if data.get("message") != "success":
            raise RuntimeError(
                "优酷搜索接口异常: %s"
                % (data.get("message") or "无业务码")
            )
        components = data.get(("pageComp"+"onentList")) or []
        items = []
        for component in components:
            common = (component or {}).get(('commonD'+'ata'))
            if not isinstance(common, dict):
                continue
            button = common.get(("leftB"+"uttonDTO")) or {}
            action = button.get("action") or {}
            play_url = _https_url(action.get("value") or "")
            title_dto = common.get("titleDTO") or {}
            title = _clean(title_dto.get(('displa'+'yName')) or "")
            if not play_url or not title:
                continue
            poster_dto = common.get(("posterDT"+"O")) or {}
            poster = poster_dto.get(("v"+"ThumbUrl")) or ""
            remarks = _clean(common.get(('s'+'ourceName')) or "优酷")
            notice = _clean(
                common.get(('st'+'ripeBottom'))
                or common.get(("updateNo"+"tice"))
                or ""
            )
            if notice:
                remarks += " · " + notice
            platform = "official"
            if ("youku"+".com") in play_url:
                platform = "youku"
            elif ('miguvid'+'eo.com') in play_url:
                platform = "migu"
            elif "v.qq.com" in play_url:
                platform = "qq"
            elif "mgtv.com" in play_url:
                platform = "mgtv"
            elif ('iq'+'iyi.com') in play_url:
                platform = "iqiyi"
            elif ("bilibili"+".com") in play_url:
                platform = "bili"
            items.append(_card(
                platform,
#‍​​‌‌​​‌​​​‌‌​​​‌​​‌‌​​‌‌​​‌‌​​‌​​​‌‌​​‌‌​​‌‌​​​‌​​‌‌​​​‌​​‌‌​​‌‌​​‌‌‌​​​​​‌‌‌​​​‍
                play_url,
                title,
                poster,
                remarks
            ))
        return items, len(components)

    def _iqiyi_search(self, data, keyword):
        payload = data.get("data") or {}
        try:
            code = int(payload.get("code"))
        except Exception:
            code = -1
        if code != 0:
            raise RuntimeError("爱奇艺搜索接口异常")
        docs = payload.get("docinfos") or []
        raw_count = len(docs)
        items = []
        for doc in docs:
            info = (doc or {}).get(('albumD'+'ocInfo'))
            if not isinstance(info, dict):
                continue
            if info.get("siteId") != "iqiyi":
                continue
            videos = info.get(('videoinf'+'os')) or []
            play_url = ""
            if videos:
                play_url = _https_url(
                    (videos[0] or {}).get("itemLink") or ""
                )
            title = _clean(info.get(('alb'+'umTitle')) or "")
            if not play_url or not title:
                continue
            if keyword not in title:
                continue
            remarks = "爱奇艺"
            if info.get(("item"+"TotalNumber")):
                remarks += " · %s集" % info.get(("itemTot"+"alNumber"))
            items.append(_card(
                "iqiyi",
                play_url,
                title,
                info.get(("albumVIm"+"age"))
                or info.get(('albumHI'+'mage'))
                or "",
                remarks
            ))
        return items, raw_count

    def _bili_search(self, data, keyword):
        try:
            code = int(data.get("code"))
        except Exception:
            code = -1
        if code != 0:
            raise RuntimeError(
                "B站搜索接口异常: %s"
                % (data.get("message") or "无业务码")
            )
        payload = data.get("data") or {}
        groups = payload.get("result") or []
        raw_count = 0
        for group in groups:
            if isinstance(group, dict):
                raw_count += len(group.get("data") or [])
        items = []
        for group in groups:
            group = group or {}
            rows = group.get("data") or []
            result_type = group.get("result_type")
            for row in rows:
                row = row or {}
                if result_type in ("media_bangumi", "media_ft"):
                    season_id = row.get("season_id") or row.get("media_id")
                    title = _clean(row.get("title") or "")
                    if not season_id or not title:
                        continue
                    link = (
                        "https://www.bilibili.com/bangumi/play/ss%s"
                        % season_id
                    )
                    remarks = "B站"
                    eps = row.get("eps") or []
                    if eps:
                        remarks += " · %s集" % len(eps)
                    items.append(_card(
                        "bili",
                        link,
                        title,
                        row.get("cover") or "",
                        remarks
                    ))
                elif result_type == "video":
                    bvid = row.get("bvid") or ""
                    title = _clean(row.get("title") or "")
                    if not bvid or not title:
                        continue
                    if keyword not in title:
                        continue
                    link = "https://www.bilibili.com/video/" + str(bvid)
                    remarks = "B站 · " + _clean(row.get("author") or "")
                    items.append(_card(
                        "bili",
                        link,
                        title,
                        row.get("pic") or "",
                        remarks
                    ))
        return items, raw_count

    def _summary_element(self, value):
        text = _clean(value).replace("━", " ")
        text = text.replace("导演", "导·演")
        text = re.sub(r"已为您解析汇聚|已解析汇聚", " ", text)
        text = re.sub(
            r"共\s*\d+\s*(集|部|首|期|个片段)",
            " ",
            text
        )
        return re.sub(r"\s+", " ", text).strip()

    def _summary_banned(self, body):
        if re.search(
            r"已为您解析汇聚|已解析汇聚|共\s*\d+\s*(集|部|首|期|个片段)",
            body
        ):
            return True
        if re.match(r"^导演[:：]", body):
            return True
        if "━" in body:
            return True
        if "\r" in body or "\n" in body:
            return True
        return False

    def _build_summary(self, title, platform, page_url=""):
        separator = ""
        for _index in range(28):
            separator += "━"
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.siteUrl,
            separator
        ]
        body_lines = []
        clean_title = self._summary_element(title)
        if clean_title:
            body_lines.append("标题：" + clean_title)
        platform_name = self._summary_element(_platform_name(platform))
        if platform_name:
            body_lines.append("分类：" + platform_name)
        line_names = []
        for _via, name in _play_lines(platform):
            line_names.append(name)
        if line_names:
            body_lines.append("片源：" + "、".join(line_names))
        code = self._summary_element(page_url)
        if code:
            body_lines.append("编号：" + code)
        for body_line in body_lines:
            if not self._summary_banned(body_line):
                lines.append(body_line)
        return "\n".join(lines)
    def homeContent(self, filter):
        classes = []
        for category in CATEGORIES:
            classes.append({
                "type_id": category[0],
                "type_name": category[1]
            })
        result = {"class": classes}
        if filter:
            filters = {}
            for tid in QQ_OPTIONS:
                items = []
                for group in QQ_OPTIONS[tid]:
                    values = []
                    for option in group[2]:
                        values.append({
                            "n": option[0],
                            "v": option[1]
                        })
                    items.append({
                        "key": group[0],
                        "name": group[1],
                        "value": values,
                        "init": values[0]["v"] if values else ""
                    })
                filters[tid] = items
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        result = self._iqiyi_category("2", 1)
        return {"list": result.get("list") or []}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        tid = str(tid or "")
        if tid in IQIYI_CHANNELS:
            return self._iqiyi_category(IQIYI_CHANNELS[tid], page)
        if tid in MGTV_CHANNELS:
            return self._mgtv_category(MGTV_CHANNELS[tid], page)
        if tid in BILI_TYPES:
            return self._bili_category(BILI_TYPES[tid], page)
        if tid in QQ_CHANNELS:
            return self._qq_category(QQ_CHANNELS[tid], page, extend)
        if tid in YOUKU_SLUGS:
            return self._youku_category(YOUKU_SLUGS[tid], page)
        return {
            "list": [],
            "page": page,
            "pagecount": 1,
            "limit": 20,
            "total": 0,
            "msg": "未找到该分类"
        }

    def _youku_show_first_video(self, page_url, deadline=None):
        resp = self._raw_request(
            page_url,
            headers=self._headers(
                "text/html,application/xhtml+xml,*/*"
            ),
            timeout_ms=AUX_TIMEOUT_MS,
            deadline=deadline
        )
        code = resp.get("code") or 0
        if code < 200 or code >= 300:
            raise _UpstreamError("请求失败 HTTP %s" % code, code)
        html_text = self._content_text(resp)
        root = etree.HTML(html_text) if html_text else None
        found = ""
        if root is not None:
            for element in root.iter():
                texts = []
                for attr_value in element.attrib.values():
                    texts.append(str(attr_value))
                if element.text:
                    texts.append(str(element.text))
                if element.tail:
                    texts.append(str(element.tail))
                for text_value in texts:
                    match = re.search(
                        r"v_show/id_([A-Za-z0-9=_-]+)\.html",
                        text_value
                    )
                    if match:
                        found = match.group(1)
                        break
                if found:
                    break
        if not found:
            raise RuntimeError("优酷正片页解析失败")
        return "https://v.youku.com/v_show/id_%s.html" % found



    def _local_get(self, key, default=None):
        value = self.local.get(key, default)
        return default if value is None else value

    def _local_set(self, key, value):
        self.local.set(key, value)
        return None

    def _pl_cache_get(self, key):
        entry = _PL_CACHE.get(key)
        if not isinstance(entry, dict):
            return {}
        at = entry.get("at") or 0
        ttl = PLAYLIST_TTL if entry.get("kind") == "hls" else RESULT_TTL
        if time.time() - at >= ttl:
            _PL_CACHE.pop(key, None)
            return {}
        return entry

    def _pl_cache_set(self, key, entry):
        entry = dict(entry)
        entry["at"] = int(time.time())
        _PL_CACHE[key] = entry
        while len(_PL_CACHE) > 40:
            oldest = min(
                _PL_CACHE,
                key=lambda name: _PL_CACHE[name].get("at") or 0
            )
            _PL_CACHE.pop(oldest, None)
        return None

    def _check_budget(self, deadline):
        if deadline and time.time() > deadline:
            raise _UpstreamError("line budget exceeded", 502)
        return None

    def _clamped_timeout(self, timeout_ms, deadline):
        if not deadline:
            return timeout_ms
        remaining = int((deadline - time.time()) * 1000)
        if remaining < 500:
            raise _UpstreamError("line budget exceeded", 502)
        return min(timeout_ms, remaining)

    def _raw_request(self, url, headers=None, method="GET", body=None,
                     timeout_ms=MAIN_TIMEOUT_MS, buffer_mode=None,
                     deadline=None):
        clamped = self._clamped_timeout(timeout_ms, deadline)
        options = {
            "headers": headers or {},
            "timeout": clamped,
            "callTimeout": clamped
        }
        if method == "POST":
            options["method"] = "POST"
            if isinstance(body, (dict, list)):
                options["postType"] = "json"
                options["data"] = body
            elif body is not None:
                options["body"] = body
        if buffer_mode is not None:
            options["buffer"] = buffer_mode
        resp = self.net.req(url, options)
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        return resp

    def _fetch_prefix(self, deadline=None):
        entry_url = ENTRY_ORIGIN + "/?url=" + quote(
            "https://v.qq.com/", safe=""
        )
        resp = self._raw_request(
            entry_url,
            headers={"User-Agent": RELAY_UA},
            timeout_ms=AUX_TIMEOUT_MS,
            deadline=deadline
        )
        code = resp.get("code") or 0
        if code < 200 or code >= 300:
            raise RuntimeError("entry page http %s" % code)
        html_text = self._content_text(resp)
        encoded = None
        patterns = [
            r'<meta[^>]*name=["\']x-r2["\'][^>]*content=["\']([^"\']+)["\']',
            r'<meta[^>]*content=["\']([^"\']+)["\'][^>]*name=["\']x-r2["\']'
        ]
        for pattern in patterns:
            match = re.search(pattern, html_text, re.I)
            if match:
                encoded = match.group(1)
                break
        if not encoded:
            raise RuntimeError("x-r2 meta not found on entry page")
        prefix = _b64_decode_text(encoded).rstrip("/")
        if not prefix.startswith("https://"):
            raise RuntimeError("x-r2 prefix is not https")
        self._local_set("soplayer_prefix", {
            "prefix": prefix,
            "at": int(time.time())
        })
        return prefix

    def _get_prefix(self, force_refresh=False, deadline=None):
        cached = self._local_get("soplayer_prefix", {})
        if isinstance(cached, dict) and not force_refresh:
            prefix = cached.get("prefix") or ""
            at = cached.get("at") or 0
            if prefix and time.time() - at < PREFIX_TTL:
                return prefix
        self._check_budget(deadline)
        return self._fetch_prefix(deadline)

    def _soplayer_once(self, prefix, path, method="GET", body=None,
                       extra_headers=None, deadline=None):
        keypair = _gen_keypair()
        headers = {
            "Accept": "application/vnd.soplayer.v1;key=" + _b64url(
                keypair[2]
            ),
            "Origin": ENTRY_ORIGIN,
            "Referer": ENTRY_ORIGIN + "/",
            "User-Agent": RELAY_UA
        }
        if extra_headers:
            headers.update(extra_headers)
        resp = self._raw_request(
            prefix + path,
            headers=headers,
            method=method,
            body=body,
            timeout_ms=MAIN_TIMEOUT_MS,
            buffer_mode=3,
            deadline=deadline
        )
        code = resp.get("code") or 0
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        resp_headers = resp.get("headers") or {}
        content_type = ""
        for name in resp_headers:
            if str(name).lower() == "content-type":
                content_type = str(resp_headers[name])
                break
        if content_type and "soplayer" not in content_type:
            snippet = raw[:200].decode("utf-8", "ignore")
            raise _UpstreamError(
                "upstream non-soplayer response http %s: %s"
                % (code, snippet),
                code
            )
        if len(raw) < 79:
            raise RuntimeError(
                "upstream encrypted body too short: %s" % len(raw)
            )
        shared = _derive_shared(keypair, raw[1:66])
        aes_key = _hkdf_sha256(shared, b"", b"SoPlayer response v1", 32)
        plain = _gcm_decrypt(aes_key, raw[66:78], raw[0:78], raw[78:])
        if plain[:2] == b"\x1f\x8b":
            plain = gzip.decompress(plain)
        text = plain.decode("utf-8", "ignore")
        try:
            data = json.loads(text)
        except Exception:
            raise RuntimeError(
                "upstream plaintext is not json: " + text[:200]
            )
        return code, data

    def _soplayer_call(self, path, method="GET", body=None,
                       extra_headers=None, deadline=None):
        started = time.time()
        prefix = self._get_prefix(False, deadline=deadline)
        try:
            code, data = self._soplayer_once(
                prefix, path, method, body, extra_headers,
                deadline=deadline
            )
        except Exception:
            if time.time() - started > 5:
                raise
            fresh = self._get_prefix(True, deadline=deadline)
            if fresh == prefix:
                raise
            self._check_budget(deadline)
            return self._soplayer_once(
                fresh, path, method, body, extra_headers,
                deadline=deadline
            )
        if code in (403, 404, 406) and time.time() - started <= 5:
            fresh = self._get_prefix(True, deadline=deadline)
            if fresh != prefix:
                self._check_budget(deadline)
                return self._soplayer_once(
                    fresh, path, method, body, extra_headers,
                    deadline=deadline
                )
        return code, data

    def _episodes_direct(self, page_url, deadline=None):
        try:
            code, data = self._soplayer_call(
                "/public/episodes?url=" + quote(page_url, safe=""),
                method="GET",
                deadline=deadline
            )
        except Exception as error:
            raise _UpstreamError(
                str(error),
                getattr(error, "status", 0),
                {"error": {
                    "code": "upstream_error",
                    "message": str(error)
                }}
            )
        if code != 200 or (isinstance(data, dict) and data.get("error")):
            upstream_error = {}
            if isinstance(data, dict):
                upstream_error = data.get("error") or {}
            raise _UpstreamError(
                str(upstream_error.get("message")
                    or "upstream episodes failed"),
                code,
                {"error": {
                    "code": upstream_error.get("code")
                    or "episodes_failed",
                    "message": upstream_error.get("message")
                    or "upstream episodes failed"
                }}
            )
        if isinstance(data, list):
            return {"episodes": data}
        return dict(data or {})

    def _detail(self, video_id, deadline=None):
        detail_started = time.time()
        detail_deadline = detail_started + 11
        if deadline:
            detail_deadline = min(detail_deadline, deadline)
        parsed = _parse_id(video_id)
        if not parsed:
            raise ValueError("未找到该内容: " + str(video_id or ""))
        title = parsed.get("title") or _platform_name(
            parsed.get("platform")
        )
        poster = parsed.get("poster") or ""
        page_url = parsed.get("url") or ""
        if "youku.com/show_page/" in page_url:
            page_url = self._youku_show_first_video(
                page_url,
                deadline=min(detail_started + 4, detail_deadline)
            )
        episodes = []
        episodes_error = None
        try:
            data = self._episodes_direct(
                page_url,
                deadline=min(detail_started + 7, detail_deadline)
            )
            if data.get("title"):
                title = _clean(data.get("title")) or title
            if data.get("poster_url"):
                poster = _https_url(data.get("poster_url"))
            rows = data.get("episodes") or []
            for index in range(len(rows)):
                row = rows[index] or {}
                ep_url = _https_url(row.get("url") or "")
                if not ep_url:
                    continue
                ep_name = _clean_name(
                    row.get("label")
                    or row.get("title")
                    or ("第%s集" % (index + 1))
                )
                if not ep_name:
                    ep_name = "第%s集" % (index + 1)
                episodes.append(
                    ep_name + "$" + _episode_value(
                        ep_url,
                        title,
                        len(episodes) + 1,
                        ep_name
                    )
                )
        except Exception as error:
            episodes_error = error
        if not episodes:
            code = ""
            payload = getattr(episodes_error, "payload", None)
            if isinstance(payload, dict):
                error_data = payload.get("error")
                if isinstance(error_data, dict):
                    code = str(error_data.get("code") or "")
            if code in ("upstream_error", "invalid") or (
                episodes_error is None
                and parsed.get("platform") == "youku"
            ):
                probe = None
                if time.time() - detail_started < 4:
                    try:
                        probe = self._resolve_lines(
                            page_url,
                            "auto",
                            title,
                            "1",
                            _clean_name(title),
                            deadline=detail_deadline
                        )
                    except Exception:
                        probe = None
                if not probe:
                    if episodes_error is not None:
                        raise episodes_error
                    raise RuntimeError("选集接口未返回剧集")
            elif episodes_error is None:
                raise RuntimeError("选集接口未返回剧集")
            else:
                raise episodes_error
            episodes.append(
                _clean_name(title) + "$" + _episode_value(
                    page_url,
                    title,
                    1,
                    _clean_name(title)
                )
            )
        poster = _https_url(poster)
        vod = {
            "vod_id": video_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "type_name": _platform_name(parsed.get("platform")),
            "vod_year": "",
            "vod_area": "",
            "vod_director": "",
            "vod_actor": "",
            "vod_remarks": _platform_name(parsed.get("platform")),
            "vod_content": self._build_summary(
                title,
                parsed.get("platform"),
                page_url
            ),
            "vod_play_from": "$$$".join(
                name for via, name in _play_lines(parsed.get("platform"))
            ),
            "vod_play_url": "$$$".join(
                "#".join(episodes)
                for via, name in _play_lines(parsed.get("platform"))
            ),
            "style": {
                "type": "rect",
                "ratio": 0.75
            }
        }
        return {"list": [vod]}

    def _fetch_playlist_text(self, url, headers=None, deadline=None):
        resp = self._raw_request(
            url,
            headers=headers or {"User-Agent": RELAY_UA},
            timeout_ms=AUX_TIMEOUT_MS,
            buffer_mode=3,
            deadline=deadline
        )
        code = resp.get("code") or 0
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        if code < 200 or code >= 300:
            raise _UpstreamError(
                "playlist http %s" % code, code
            )
        text = raw.decode("utf-8", "ignore")
        if "#EXTM3U" not in text[:200]:
            raise _UpstreamError("playlist body is not m3u8", code)
        return text

    def _fetch_media_playlist(self, url, headers=None, deadline=None):
        text = self._fetch_playlist_text(url, headers, deadline)
        if "#EXT-X-STREAM-INF" in text:
            best_url = ""
            best_bandwidth = -1
            lines = text.splitlines()
            for index in range(len(lines)):
                line = lines[index].strip()
                if not line.startswith("#EXT-X-STREAM-INF"):
                    continue
                match = re.search(r"BANDWIDTH=(\d+)", line)
                bandwidth = int(match.group(1)) if match else 0
                for follow in range(index + 1, len(lines)):
                    candidate = lines[follow].strip()
                    if candidate and not candidate.startswith("#"):
                        if bandwidth >= best_bandwidth:
                            best_bandwidth = bandwidth
                            best_url = urljoin(url, candidate)
                        break
            if best_url:
                self._check_budget(deadline)
                return self._fetch_playlist_text(
                    best_url, headers, deadline
                ), best_url
        return text, url

    def _rewrite_playlist(self, text, base_url):
        ad_filter = str(self.options.get("ad_filter", "1")) not in (
            "0", "false", "False"
        )
        entries = []
        header_lines = []
        pending_tags = []
        seen_segment = False
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("#"):
                if line.startswith("#EXTINF:"):
                    pending_tags.append(line)
                elif line.startswith((
                    "#EXT-X-DISCONTINUITY",
                    "#EXT-X-KEY",
                    "#EXT-X-MAP",
                    "#EXT-X-BYTERANGE",
#‍​​‌‌​​‌​​​‌‌​​​‌​​‌‌​​‌‌​​‌‌​​‌​​​‌‌​​‌‌​​‌‌​​​‌​​‌‌​​​‌​​‌‌​​‌‌​​‌‌‌​​​​​‌‌‌​​​‍
                    "#EXT-X-PROGRAM-DATE-TIME"
                )):
                    if seen_segment or pending_tags:
                        pending_tags.append(line)
                    else:
                        header_lines.append(line)
                elif not seen_segment:
                    header_lines.append(line)
                else:
                    pending_tags.append(line)
                continue
            seen_segment = True
            absolute = urljoin(base_url, line)
            entries.append((list(pending_tags), absolute))
            pending_tags = []
        domains = {}
        for _tags, uri in entries:
            domain = _registrable_domain(urlparse(uri).hostname or "")
            domains[domain] = domains.get(domain, 0) + 1
        main_domain = ""
        main_count = -1
        for domain, count in domains.items():
            if count > main_count:
                main_count = count
                main_domain = domain
        out = []
        for line in header_lines:
            out.append(self._absolutize_tag_uri(line, base_url))
        kept = 0
        first_proxied = ""
        for tags, uri in entries:
            domain = _registrable_domain(urlparse(uri).hostname or "")
            if ad_filter and main_domain and domain != main_domain:
                continue
            for tag in tags:
                out.append(self._absolutize_tag_uri(tag, base_url))
            if _is_proxy_seg_host(urlparse(uri).hostname or ""):
                proxied = self.proxyUrl({
                    "type": "seg",
                    "u": uri
                })
                if proxied:
                    if not first_proxied:
                        first_proxied = uri
                    out.append(proxied)
                    kept += 1
                    continue
            out.append(uri)
            kept += 1
        if pending_tags:
            for tag in pending_tags:
                out.append(self._absolutize_tag_uri(tag, base_url))
        if "#EXT-X-ENDLIST" not in "\n".join(out):
            out.append("#EXT-X-ENDLIST")
        return "\n".join(out) + "\n", first_proxied, kept

    def _absolutize_tag_uri(self, line, base_url):
        match = re.search(r'URI="([^"]+)"', line)
        if not match:
            return line
        absolute = urljoin(base_url, match.group(1))
        return line[:match.start(1)] + absolute + line[match.end(1):]

    def _probe_uri(self, uri, deadline=None, headers=None):
        probe_headers = dict(headers or {})
        probe_headers.setdefault("User-Agent", RELAY_UA)
        probe_headers["Range"] = "bytes=0-1023"
        try:
            self._check_budget(deadline)
            resp = self._raw_request(
                uri,
                headers=probe_headers,
                timeout_ms=AUX_TIMEOUT_MS,
                buffer_mode=3,
                deadline=deadline
            )
            return resp.get("code") or 0
        except Exception as error:
            if "budget exceeded" in str(error):
                return -1
            return 0

    def _line_aibox(self, page_url, meta):
        deadline = meta.get("deadline")
        try:
            code, data = self._soplayer_call(
                "/public/resolve",
                method="POST",
                extra_headers={"Content-Type": "application/json"},
                body={
                    "page_url": page_url,
                    "generation": 1,
                    "line_id": 0,
                    "reason": "initial"
                },
                deadline=deadline
            )
        except Exception as error:
            raise _UpstreamError(
                str(error),
                getattr(error, "status", 0),
                {"error": {
                    "code": "upstream_error",
                    "message": str(error)
                }}
            )
        if not isinstance(data, dict):
            data = {}
        line = data.get("line") or {}
        if code != 200 or data.get("error") or not line.get("url"):
            upstream_error = data.get("error") or {}
            raise _UpstreamError(
                str(upstream_error.get("message")
                    or "upstream resolve failed"),
                code,
                {"error": {
                    "code": upstream_error.get("code")
                    or "resolve_failed",
                    "message": upstream_error.get("message")
                    or "upstream resolve failed"
                }}
            )
        media = None
        if line.get("url_kind") == "hls":
            self._check_budget(deadline)
            media = self._fetch_media_playlist(line["url"], deadline=deadline)
        if line.get("url_kind") == "mp4":
            return {
                "kind": "mp4",
                "url": line["url"],
                "headers": {"User-Agent": RELAY_UA}
            }
        if line.get("url_kind") != "hls":
            raise _UpstreamError(
                "unknown url_kind: %s" % line.get("url_kind"), 502
            )
        media_text, media_url = media
        rewritten, first_proxied, kept = self._rewrite_playlist(
            media_text, media_url
        )
        if kept == 0:
            raise _UpstreamError("playlist has no segments", 502)
        if first_proxied:
            status = self._probe_uri(first_proxied, deadline)
            if status == -1:
                raise _UpstreamError("line budget exceeded", 502)
            if status not in (200, 206):
                raise _UpstreamError(
                    "proxied segment probe http %s" % status, 502
                )
        return {
            "kind": "hls",
            "playlist": rewritten,
            "headers": {"User-Agent": RELAY_UA}
        }

    def _backup_text(self, url, headers, method="GET", body=None,
                     deadline=None):
        resp = self._raw_request(
            url,
            headers=headers,
            method=method,
            body=body,
            timeout_ms=AUX_TIMEOUT_MS,
            deadline=deadline
        )
        code = resp.get("code") or 0
        if code < 200 or code >= 300:
            raise _UpstreamError(
                "backup http %s %s"
                % (code, urlparse(url).hostname or ""),
                code
            )
        return self._content_text(resp)

    def _backup_json(self, url, deadline=None):
        text = self._backup_text(url, {
            "User-Agent": DESKTOP_UA,
            "Accept": "application/json,text/plain,*/*"
        }, deadline=deadline)
        try:
            data = json.loads(text)
        except Exception:
            raise _UpstreamError("backup response is not json", 502)
        return data if isinstance(data, dict) else {}

    def _line_789(self, page_url, meta):
        deadline = meta.get("deadline")
        shell_url = "https://jiexi.789jiexi.com/?url=" + page_url
        inner_url = "https://api-api.789jiexi.net/jiexi.php?url=" + page_url
        inner_html = None
        try:
            candidate = self._backup_text(inner_url, {
                "User-Agent": DESKTOP_UA,
                "Referer": shell_url,
                "Accept-Language": "zh-CN,zh;q=0.9"
            }, deadline=deadline)
            if '"key"' in candidate:
                inner_html = candidate
        except Exception:
            inner_html = None
        if not inner_html:
            self._check_budget(deadline)
            shell_html = self._backup_text(shell_url, {
                "User-Agent": DESKTOP_UA,
                "Referer": page_url,
                "Accept-Language": "zh-CN,zh;q=0.9"
            }, deadline=deadline)
            iframe = re.search(
                r"<iframe[^>]+src=[\"']([^\"']+)[\"']",
                shell_html,
                re.I
            )
            if not iframe:
                raise _UpstreamError("789 shell iframe not found", 502)
            inner_url = urljoin(
                shell_url, iframe.group(1).replace("&amp;", "&")
            )
            inner_html = self._backup_text(inner_url, {
                "User-Agent": DESKTOP_UA,
                "Referer": shell_url,
                "Accept-Language": "zh-CN,zh;q=0.9"
            }, deadline=deadline)
        config = {}
        for field in ("url", "time", "key"):
            match = re.search(
                r'"%s"\s*:\s*"([^"]*)"' % field, inner_html
            )
            if match:
                config[field] = match.group(1).replace("\\/", "/")
        if not (config.get("url") and config.get("time")
                and config.get("key")):
            raise _UpstreamError("789 inner config incomplete", 502)
        inner_origin = "%s://%s" % (
            urlparse(inner_url).scheme,
            urlparse(inner_url).hostname
        )
        self._check_budget(deadline)
        form = "url=%s&time=%s&key=%s" % (
            quote(config["url"], safe=""),
            quote(config["time"], safe=""),
            quote(config["key"], safe="")
        )
        api_text = self._backup_text(
            urljoin(inner_url, "api.php"),
            {
                "User-Agent": DESKTOP_UA,
                "Referer": inner_url,
                "Origin": inner_origin,
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json,text/plain,*/*"
            },
            method="POST",
            body=form,
            deadline=deadline
        )
        try:
            data = json.loads(api_text)
        except Exception:
            raise _UpstreamError("789 api response is not json", 502)
        play_url = ""
        if isinstance(data, dict):
            play_url = str(data.get("url") or "")
        if not play_url:
            raise _UpstreamError("789 api returned no url", 502)
        headers = {
            "User-Agent": DESKTOP_UA,
            "Referer": inner_origin + "/"
        }
        path = play_url.split("?")[0].lower()
        if path.endswith(".mp4"):
            return {
                "kind": "mp4",
                "url": play_url,
                "headers": headers
            }
        self._check_budget(deadline)
        media_text, media_url = self._fetch_media_playlist(
            play_url, headers, deadline
        )
        rewritten, first_proxied, kept = self._rewrite_playlist(
            media_text, media_url
        )
        if kept == 0:
            raise _UpstreamError("789 playlist has no segments", 502)
        if first_proxied:
            status = self._probe_uri(
                first_proxied, deadline, headers=headers
            )
            if status == -1:
                raise _UpstreamError("line budget exceeded", 502)
            if status not in (200, 206):
                raise _UpstreamError(
                    "proxied segment probe http %s" % status, 502
                )
        return {
            "kind": "hls",
            "playlist": rewritten,
            "headers": headers
        }

    def _line_wsyzy(self, page_url, meta):
        deadline = meta.get("deadline")
        title = str(meta.get("title") or "").strip()
        if not title:
            raise _UpstreamError("wsyzy line needs title", 502)
        candidates = _title_candidates(title)
        search_title = re.sub(
            r"第[一二三四五六七八九十\d]+季.*$", "", title
        ).strip()
        suggest = self._backup_json(
            "https://wsyzy.cc/index.php/ajax/suggest?mid=1&limit=100&wd="
            + quote(search_title or title, safe=""),
            deadline=deadline
        )
        rows = suggest.get("list") or []
        if not isinstance(rows, list):
            rows = []
        exact = []
        for row in rows:
            if isinstance(row, dict) and _normalize_title(
                row.get("name")
            ) in candidates:
                exact.append(row)
        if not exact:
            raise _UpstreamError(
                "wsyzy no exact title match for %s" % title, 502
            )
        self._check_budget(deadline)
        ids = ",".join(str(row.get("id")) for row in exact[:20])
        detail = self._backup_json(
            "https://api.wsyzy.net/api.php/provide/vod/?ac=detail&ids="
            + ids,
            deadline=deadline
        )
        items = detail.get("list") or []
        if not isinstance(items, list) or not items:
            raise _UpstreamError("wsyzy detail empty", 502)
        wanted = _parse_episode_number(
            meta.get("ep_name"), meta.get("ep_index")
        )
        part_mark = ""
        trimmed = str(meta.get("ep_name") or "").strip()
        if re.search(r"[上下中]\s*$", trimmed):
            part_mark = trimmed[-1]
        best = None
        best_score = -1
        for item in items:
            if not isinstance(item, dict):
                continue
            episodes = _parse_wsyzy_episodes(item.get("vod_play_url"))
            if not episodes:
                continue
            chosen = None
            if len(episodes) == 1:
                chosen = episodes[0]
            elif wanted is not None:
                for name, uri in episodes:
                    number = _parse_episode_number(name, None)
                    if number != wanted:
                        continue
                    if part_mark and not name.rstrip().endswith(
                        part_mark
                    ):
                        continue
                    chosen = (name, uri)
                    break
            if chosen is None:
                continue
            score = 0
            if _normalize_title(item.get("vod_name")) in candidates:
                score += 2
            if len(episodes) > 1:
                score += 1
            if score > best_score:
                best_score = score
                best = chosen
        if best is None:
            raise _UpstreamError("wsyzy episode not matched", 502)
        play_url = best[1]
        headers = {"User-Agent": DESKTOP_UA}
        path = play_url.split("?")[0].lower()
        if path.endswith(".mp4"):
            return {
                "kind": "mp4",
                "url": play_url,
                "headers": headers
            }
        self._check_budget(deadline)
        media_text, media_url = self._fetch_media_playlist(
            play_url, headers, deadline
        )
        rewritten, first_proxied, kept = self._rewrite_playlist(
            media_text, media_url
        )
        if kept == 0:
            raise _UpstreamError("wsyzy playlist has no segments", 502)
        if first_proxied:
            status = self._probe_uri(
                first_proxied, deadline, headers=headers
            )
            if status == -1:
                raise _UpstreamError("line budget exceeded", 502)
            if status not in (200, 206):
                raise _UpstreamError(
                    "proxied segment probe http %s" % status, 502
                )
        return {
            "kind": "hls",
            "playlist": rewritten,
            "headers": headers
        }

    def _line_health(self):
        health = self._local_get("line_health", {})
        return health if isinstance(health, dict) else {}

    def _mark_line(self, line_name, ok):
        health = self._line_health()
        health[line_name] = {
            "ok": bool(ok),
            "at": int(time.time())
        }
        self._local_set("line_health", health)
        return None

    def _line_dead(self, line_name):
        entry = self._line_health().get(line_name) or {}
        if entry.get("ok"):
            return False
        at = entry.get("at") or 0
        return bool(at) and time.time() - at < HEALTH_TTL

    def _resolve_lines(self, page_url, via, title, ep_index, ep_name,
                       deadline=None):
        platform = _detect_platform(page_url)
        via_param = str(via or "auto").lower()
        order = list(LINE_ORDER)
        if platform == "mgtv":
            order = ["789", "wsyzy"]
        if via_param in order:
            start = order.index(via_param)
            order = order[start:] + order[:start]
        meta = {
            "title": title,
            "ep_index": ep_index,
            "ep_name": ep_name
        }
        live_lines = []
        for line_name in order:
            if not self._line_dead(line_name):
                live_lines.append(line_name)
        if not live_lines:
            live_lines = order

        def run_line(line_name, _index):
            line_meta = dict(meta)
            line_deadline = time.time() + 10.0
            if deadline:
                line_deadline = min(line_deadline, deadline)
            line_meta["deadline"] = line_deadline
            try:
                if line_name == "aibox":
                    result = self._line_aibox(page_url, line_meta)
                elif line_name == "789":
                    result = self._line_789(page_url, line_meta)
                else:
                    result = self._line_wsyzy(page_url, line_meta)
                result["via"] = line_name
                return result
            except Exception as error:
                return {
                    "via": line_name,
                    "error": str(error)
                }

        results = self.net.map(live_lines, run_line, 3)
        errors = []
        for line_name in order:
            for result in results or []:
                if not isinstance(result, dict):
                    continue
                if result.get("via") != line_name:
                    continue
                if result.get("error"):
                    errors.append(
                        "%s: %s" % (line_name, result.get("error"))
                    )
                    if "budget exceeded" not in str(
                        result.get("error")
                    ):
                        self._mark_line(line_name, False)
                    continue
                self._mark_line(line_name, True)
                return result
        raise RuntimeError(
            "解析失败，该片源当前不可播（%s）" % "；".join(errors)
        )

    def _playlist_key(self, page_url, via, title, ep_index, ep_name):
        raw = "\n".join([
            str(page_url or ""),
            str(via or ""),
            str(title or ""),
            str(ep_index or ""),
            str(ep_name or ""),
            str(self.options.get("ad_filter", "1"))
        ])
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _mp4_url(self, url):
        text = str(url or "")
        path = text.split("?")[0].lower()
        if path.endswith(".mp4"):
            return text
        separator = "&" if "?" in text else "?"
        return text + separator + "format=.mp4"

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        parts = str(id or "").split("@@")
        try:
            page_url = unquote(parts[0] if parts else "")
            title = unquote(parts[1]) if len(parts) > 1 else ""
            ep_index = parts[2] if len(parts) > 2 else ""
            ep_name = unquote(parts[3]) if len(parts) > 3 else ""
        except Exception:
            page_url = str(id or "")
            title = ""
            ep_index = ""
            ep_name = ""
        if not page_url.startswith("http"):
            raise RuntimeError("播放地址无效")
        platform = "mgtv" if "mgtv.com" in page_url else ""
        via = _via_for_flag(str(flag or ""), platform)
        key = self._playlist_key(page_url, via, title, ep_index, ep_name)
        cached = self._pl_cache_get(key)
        if cached.get("kind") == "mp4" and cached.get("url"):
            return {
                "parse": 0,
                "url": self._mp4_url(cached.get("url")),
                "header": cached.get("headers") or {
                    "User-Agent": UA
                }
            }
        if not cached.get("playlist"):
            try:
                result = self._resolve_lines(
                    page_url, via, title, ep_index, ep_name
                )
            except Exception as error:
                return {
                    "parse": 0,
                    "url": "",
                    "header": {"User-Agent": UA},
                    "msg": str(error)
                }
            if result.get("kind") == "mp4":
                self._pl_cache_set(key, {
                    "kind": "mp4",
                    "url": result.get("url"),
                    "headers": result.get("headers") or {}
                })
                return {
                    "parse": 0,
                    "url": self._mp4_url(result.get("url")),
                    "header": result.get("headers") or {
                        "User-Agent": UA
                    }
                }
            cached = {
                "kind": "hls",
                "playlist": result.get("playlist") or "",
                "headers": result.get("headers") or {}
            }
            if not cached["playlist"]:
                return {
                    "parse": 0,
                    "url": "",
                    "header": {"User-Agent": UA},
                    "msg": "解析失败，该片源当前不可播"
                }
            self._pl_cache_set(key, cached)
        play_url = self.proxyUrl({
            "type": "pl",
            "key": key,
            "u": page_url,
            "via": via,
            "t": title,
            "ep": str(ep_index or ""),
            "en": ep_name
        })
        if not play_url:
            raise RuntimeError("本地代理不可用，无法下发清单")
        separator = "&" if "?" in play_url else "?"
        play_url = play_url + separator + "format=.m3u8"
        return {
            "parse": 0,
            "url": play_url,
            "header": cached.get("headers") or {
                "User-Agent": UA
            }
        }

    def _proxy_playlist(self, params):
        proxy_deadline = time.time() + 11
        key = str(params.get("key") or "")
        page_url = str(params.get("u") or "")
        via = str(params.get("via") or "auto")
        title = str(params.get("t") or "")
        ep_index = str(params.get("ep") or "")
        ep_name = str(params.get("en") or "")
        if not key and page_url:
            key = self._playlist_key(
                page_url, via, title, ep_index, ep_name
            )
        cached = self._pl_cache_get(key) if key else {}
        if cached.get("playlist"):
            first_seg = ""
            for line in cached.get("playlist").splitlines():
                stripped = line.strip()
                if stripped.startswith("https://"):
#‍​​‌‌​​‌​​​‌‌​​​‌​​‌‌​​‌‌​​‌‌​​‌​​​‌‌​​‌‌​​‌‌​​​‌​​‌‌​​​‌​​‌‌​​‌‌​​‌‌‌​​​​​‌‌‌​​​‍
                    first_seg = stripped
                    break
            alive = True
            if first_seg and page_url:
                status = self._probe_uri(
                    first_seg,
                    min(time.time() + 3, proxy_deadline),
                    headers=cached.get("headers")
                )
                alive = status in (200, 206, -1)
            if alive:
                return [
                    200,
                    "application/vnd.apple.mpegurl",
                    cached.get("playlist"),
                    {"Cache-Control": "public, max-age=60"}
                ]
        if not page_url:
            return [404, "text/plain; charset=utf-8",
                    "playlist expired", {}]
        try:
            result = self._resolve_lines(
                page_url, via, title, ep_index, ep_name,
                deadline=proxy_deadline
            )
        except Exception as error:
            return [502, "text/plain; charset=utf-8",
                    str(error), {}]
        if result.get("kind") == "mp4":
            self._pl_cache_set(key, {
                "kind": "mp4",
                "url": result.get("url"),
                "headers": result.get("headers") or {}
            })
            return [
                302,
                "text/plain; charset=utf-8",
                "",
                {"Location": self._mp4_url(result.get("url"))}
            ]
        playlist = result.get("playlist") or ""
        if not playlist:
            return [502, "text/plain; charset=utf-8",
                    "playlist empty", {}]
        self._pl_cache_set(key, {
            "kind": "hls",
            "playlist": playlist,
            "headers": result.get("headers") or {}
        })
        return [
            200,
            "application/vnd.apple.mpegurl",
            playlist,
            {"Cache-Control": "public, max-age=60"}
        ]

    def _proxy_segment(self, params):
        target = str(params.get("u") or params.get("url") or "")
        parsed = urlparse(target)
        if parsed.scheme != "https" or not _is_proxy_seg_host(
            parsed.hostname or ""
        ):
            return [403, "text/plain; charset=utf-8",
                    "host not allowed", {}]
        headers = {"User-Agent": RELAY_UA}
        range_value = ""
        for name in ("Range", "range"):
            if params.get(name):
                range_value = str(params[name])
                break
        if not range_value:
            header_param = params.get("header")
            if isinstance(header_param, str):
                try:
                    header_param = json.loads(header_param)
                except Exception:
                    header_param = None
            if isinstance(header_param, dict):
                for name in ("Range", "range"):
                    if header_param.get(name):
                        range_value = str(header_param[name])
                        break
        if range_value:
            headers["Range"] = range_value
        try:
            result = self.net.stream(target, {
                "headers": headers,
                "timeout": SEG_TIMEOUT_MS
            })
        except Exception as error:
            return [502, "text/plain; charset=utf-8",
                    str(error), {}]
        code = result.get("code") or 0
        stream = result.get("stream")
        if code not in (200, 206):
            if stream is not None:
                try:
                    stream.close()
                except Exception:
                    pass
            return [502, "text/plain; charset=utf-8",
                    "upstream segment http %s" % code, {}]
        resp_headers = result.get("headers") or {}
        extra = {}
        for name in resp_headers:
            lowered = str(name).lower()
            if lowered in ("content-range", "accept-ranges"):
                value = resp_headers[name]
                if isinstance(value, list):
                    value = value[0] if value else ""
                extra[lowered] = str(value)
        mime = result.get("contentType") or "video/mp2t"
        return [code, mime, stream, extra]

    def proxy(self, params):
        if not isinstance(params, dict):
            params = {}
        ptype = str(params.get("type") or "")
        if ptype == "pl":
            return self._proxy_playlist(params)
        if ptype == "seg":
            return self._proxy_segment(params)
        return [404, "text/plain; charset=utf-8",
                "Proxy not configured", {}]



    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        batch_deadline = time.time() + 11

        def run_detail(video_id, _index):
            return self._detail(video_id, deadline=batch_deadline)

        try:
            responses = self.net.map(ids, run_detail, 4)
        except Exception as error:
            return {"list": [], "msg": str(error)}
        if not responses:
            return {"list": [], "msg": "详情接口未返回结果"}
        merged = []
        for response in responses:
            merged.extend(response.get("list") or [])
        result = dict(responses[0])
        result["list"] = merged
        return result
    def searchContent(self, key, quick, pg="1"):
        keyword = _clean(key)
        page = self._page_num(pg)
        if not keyword:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
                "msg": "未找到相关内容"
            }
        urls = [
            "https://search.youku.com/api/search?keyword=%s&pg=%s"
            % (quote(keyword, safe=""), page),
            "https://search.video.iqiyi.com/o?if=html5&key=%s"
            "&pageNum=%s&pageSize=20"
            % (quote(keyword, safe=""), page),
            "https://api.bilibili.com/x/web-interface/search/all/v2"
            "?keyword=%s&page=%s"
            % (quote(keyword, safe=""), page)
        ]
        parsers = [
            lambda data: self._youku_search(data),
            lambda data: self._iqiyi_search(data, keyword),
            lambda data: self._bili_search(data, keyword)
        ]
        search_deadline = time.time() + 11

        def run_route(url, index):
            try:
                resp = self._raw_request(
                    url,
                    headers=self._headers(
                        "application/json,text/plain,*/*"
                    ),
                    timeout_ms=8000,
                    deadline=search_deadline
                )
                data = self._json_from_resp(resp, url)
                rows, raw_count = parsers[index](data)
                return {"rows": rows, "raw": raw_count}
            except Exception as error:
                return {"error": str(error)}

        route_results = self.net.map(urls, run_route, 3)
        merged = []
        seen = {}
        failures = 0
        last_error = None
        raw_full = False
        for index in range(len(urls)):
            outcome = {}
            if route_results and index < len(route_results):
                outcome = route_results[index]
            if not isinstance(outcome, dict) or outcome.get("error"):
                failures += 1
                if isinstance(outcome, dict) and outcome.get("error"):
                    last_error = outcome.get("error")
                continue
            rows = outcome.get("rows") or []
            if (outcome.get("raw") or 0) >= 20:
                raw_full = True
            for row in rows:
                vod_id = row.get("vod_id")
                if vod_id in seen:
                    continue
                seen[vod_id] = True
                merged.append(row)
        if not merged and failures:
            raise RuntimeError(
                last_error or "搜索接口未返回结果"
            )
        if merged:
            result = {
                "list": merged,
                "page": page,
                "pagecount": page + 1 if raw_full else page,
                "limit": 20,
                "total": len(merged)
            }
        else:
            result = {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
                "msg": "未找到相关内容"
            }
        return result



    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}


# --- System Signature ---
#‍​​‌‌​​‌​​​‌‌​​​‌​​‌‌​​‌‌​​‌‌​​‌​​​‌‌​​‌‌​​‌‌​​​‌​​‌‌​​​‌​​‌‌​​‌‌​​‌‌‌​​​​​‌‌‌​​​‍
