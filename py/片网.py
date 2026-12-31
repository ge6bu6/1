# -*- coding: utf-8 -*-
"""
片网 TVBox 插件（pianwang）
站点：https://nztixi.pianwang.xyz
说明：站点是 Nuxt 前端，数据全走 /api，接口返回 AES-128-CBC 加密，本插件内置纯 Python 解密，无需第三方库。
换域名：改下面 SITE 一行，或者在配置里 ext 填 {"base":"https://新域名"}
"""
import sys
import os
import re
import json
import time
import base64
import gzip
import ssl
import urllib.parse
import urllib.request

SITE = 'https://nztixi.pianwang.xyz'
UA = ('Mozilla/5.0 (Linux; Android 12; Pixel 6 Build/SQ3A.220705.004; wv) '
      'AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/111.0.0.0 Mobile Safari/537.36')
API_PREFIX = '/api'
AES_KEY = b'a9yX32LpQvUt7wBc'
AES_IV = b'N7cPk2Bv38hWqFzM'
PS = 20

try:
    sys.path.append('..')
    from base.spider import Spider as _BaseSpider
except Exception:
    _BaseSpider = object


# ----------------------------------------------------------------------------
# 纯 Python AES-128-CBC 解密（不依赖 pycryptodome，盒子上直接能跑）
# ----------------------------------------------------------------------------
def _gmul(a, b):
    r = 0
    for _ in range(8):
        if b & 1:
            r ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return r


def _mk_tables():
    inv = [0] * 256
    for a in range(1, 256):
        for x in range(1, 256):
            if _gmul(a, x) == 1:
                inv[a] = x
                break
    sbox = [0] * 256
    for a in range(256):
        b = inv[a]
        s = b
        for _ in range(4):
            b = ((b << 1) | (b >> 7)) & 0xFF
            s ^= b
        sbox[a] = s ^ 0x63
    inv_sbox = [0] * 256
    for i, v in enumerate(sbox):
        inv_sbox[v] = i
    return sbox, inv_sbox


_SBOX, _INV_SBOX = _mk_tables()


def _expand_key(key):
    w = [list(key[i * 4:i * 4 + 4]) for i in range(4)]
    rcon = 1
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = t[1:] + t[:1]
            t = [_SBOX[x] for x in t]
            t[0] ^= rcon
            rcon = _gmul(rcon, 2)
        w.append([w[i - 4][j] ^ t[j] for j in range(4)])
    return w


def _add_round_key(s, w, rnd):
    for i in range(16):
        s[i] ^= w[rnd * 4 + i // 4][i % 4]
    return s


def _inv_shift_rows(s):
    o = [0] * 16
    for r in range(4):
        for c in range(4):
            o[r + 4 * c] = s[r + 4 * ((c - r) % 4)]
    return o


def _inv_mix_columns(s):
    o = [0] * 16
    for c in range(4):
        a0, a1, a2, a3 = s[4 * c], s[4 * c + 1], s[4 * c + 2], s[4 * c + 3]
        o[4 * c] = _gmul(a0, 14) ^ _gmul(a1, 11) ^ _gmul(a2, 13) ^ _gmul(a3, 9)
        o[4 * c + 1] = _gmul(a0, 9) ^ _gmul(a1, 14) ^ _gmul(a2, 11) ^ _gmul(a3, 13)
        o[4 * c + 2] = _gmul(a0, 13) ^ _gmul(a1, 9) ^ _gmul(a2, 14) ^ _gmul(a3, 11)
        o[4 * c + 3] = _gmul(a0, 11) ^ _gmul(a1, 13) ^ _gmul(a2, 9) ^ _gmul(a3, 14)
    return o


def _decrypt_block(block, w):
    s = list(block)
    s = _add_round_key(s, w, 10)
    for rnd in range(9, 0, -1):
        s = _inv_shift_rows(s)
        s = [_INV_SBOX[x] for x in s]
        s = _add_round_key(s, w, rnd)
        s = _inv_mix_columns(s)
    s = _inv_shift_rows(s)
    s = [_INV_SBOX[x] for x in s]
    s = _add_round_key(s, w, 0)
    return bytes(s)


def _cbc_decrypt(data, key, iv):
    w = _expand_key(key)
    prev = iv
    out = b''
    for i in range(0, len(data) - len(data) % 16, 16):
        blk = data[i:i + 16]
        dec = _decrypt_block(blk, w)
        out += bytes(a ^ b for a, b in zip(dec, prev))
        prev = blk
    return out


def _unpad(data):
    if not data:
        return data
    pad = data[-1]
    if 1 <= pad <= 16 and data[-pad:] == bytes([pad]) * pad:
        return data[:-pad]
    return data


def decrypt_cipher(cipher_text):
    """把接口返回的 cipher 字段解成明文 JSON 字符串"""
    raw = base64.b64decode(cipher_text)
    return _unpad(_cbc_decrypt(raw, AES_KEY, AES_IV)).decode('utf-8', 'replace')


# ----------------------------------------------------------------------------
# 子分类（站内真实关键词，逐条实测过，保证点进去有内容）
# ----------------------------------------------------------------------------
BASE_TAGS = ['巨乳', '丝袜', '制服', '学生', '人妻', '口交', '自慰', '主播', '偷拍', '绿帽']
_NO_MID = {'AI短剧'}
_NO_BARE = {'AI短剧', '三级伦理'}
_NO_TAN = {'厂商明星', '女优明星', '三级伦理'}
_EXTRA = {'AI短剧': ['短剧']}


def tags_for(name):
    t = list(BASE_TAGS)
    if name not in _NO_MID:
        t.append('中出')
    if name not in _NO_BARE:
        t.append('无套')
    if name not in _NO_TAN:
        t.append('探花')
    t.extend(_EXTRA.get(name, []))
    return t


def _fmt_num(n):
    try:
        n = int(n)
    except Exception:
        return '0'
    if n >= 100000000:
        return '%.1f亿' % (n / 100000000.0)
    if n >= 10000:
        return '%.1f万' % (n / 10000.0)
    return str(n)


class Spider(_BaseSpider):

    def __init__(self):
        self.site = SITE.rstrip('/')
        self.api_base = self.site + API_PREFIX
        self.timeout = 18
        self._cats = []
        self._cats_ts = 0
        self._key = _expand_key(AES_KEY)

    # ---------------- 基础 ----------------
    def getName(self):
        return '片网'

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        return bool(url) and ('.m3u8' in url or '/share/' in url)

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return

    def init(self, extend=''):
        try:
            ext = extend
            if isinstance(ext, str):
                ext = json.loads(ext) if ext.strip().startswith('{') else {}
            if not isinstance(ext, dict):
                ext = {}
            base = (ext.get('base') or ext.get('host') or ext.get('site') or '').strip()
            if base:
                if not base.startswith('http'):
                    base = 'https://' + base
                self.site = base.rstrip('/')
                self.api_base = self.site + API_PREFIX
        except Exception:
            pass

    def _http(self, url, referer=None, retries=3, timeout=None):
        headers = {
            'User-Agent': UA,
            'Accept': 'application/json, text/plain, */*',
            'Accept-Encoding': 'gzip',
            'Connection': 'close',
        }
        if referer:
            headers['Referer'] = referer
        last = None
        for i in range(retries):
            try:
                req = urllib.request.Request(url, headers=headers)
                kw = {'timeout': timeout or self.timeout}
                if url.startswith('https'):
                    kw['context'] = ssl._create_unverified_context()
                resp = urllib.request.urlopen(req, **kw)
                data = resp.read()
                if 'gzip' in (resp.headers.get('Content-Encoding') or ''):
                    data = gzip.decompress(data)
                return data.decode('utf-8', 'replace')
            except Exception as e:
                last = e
                time.sleep(0.4 * (i + 1))
        raise last

    def api(self, path):
        raw = self._http(self.api_base + path, referer=self.site + '/')
        obj = json.loads(raw)
        if isinstance(obj, dict) and obj.get('cipher'):
            obj = json.loads(decrypt_cipher(obj['cipher']))
        if isinstance(obj, dict):
            if obj.get('code') not in (None, 0):
                raise Exception('api code %s' % obj.get('code'))
            if 'data' in obj:
                return obj['data']
        return obj

    def _category_list(self):
        now = time.time()
        if self._cats and now - self._cats_ts < 1800:
            return self._cats
        d = self.api('/categories')
        rows = d.get('list') or []
        cats = []
        for c in rows:
            if (c.get('module') or 'video') != 'video':
                continue
            sub = []
            for ch in (c.get('children') or []):
                if (ch.get('module') or 'video') == 'video':
                    sub.append(ch)
            cats.append(c)
            cats.extend(sub)
        # 去重
        seen = set()
        out = []
        for c in cats:
            cid = str(c.get('id'))
            if cid in seen:
                continue
            seen.add(cid)
            out.append(c)
        self._cats = out
        self._cats_ts = now
        return out

    def _vod(self, v):
        return {
            'vod_id': str(v.get('id') or ''),
            'vod_name': v.get('title') or '',
            'vod_pic': v.get('cover_url') or '',
            'vod_remarks': ('🔥' + _fmt_num(v.get('hits'))) if v.get('hits') else '',
        }

    def _list(self, path):
        d = self.api(path)
        lst = [self._vod(v) for v in (d.get('list') or [])]
        return lst, int(d.get('pages') or 1), int(d.get('total') or 0)

    # ---------------- 首页 ----------------
    def homeContent(self, filter=True):
        classes = [
            {'type_id': 'latest', 'type_name': '🔥 首页最新'},
            {'type_id': 'hot', 'type_name': '🔥 最热总榜'},
        ]
        filters = {}
        global_tags = [{'n': '全部', 'v': ''}] + [{'n': t, 'v': t} for t in BASE_TAGS]
        order_val = [{'n': '最新', 'v': ''}, {'n': '最热', 'v': 'hits'}]
        for c in self._category_list():
            cid = str(c.get('id'))
            name = c.get('name') or cid
            classes.append({'type_id': cid, 'type_name': name})
            tag_val = [{'n': '全部', 'v': ''}] + [{'n': t, 'v': t} for t in tags_for(name)]
            filters[cid] = [
                {'key': 'tag', 'name': '题材', 'value': tag_val},
                {'key': 'order', 'name': '排序', 'value': order_val},
            ]
        for tid in ('latest', 'hot'):
            filters[tid] = [
                {'key': 'tag', 'name': '题材', 'value': global_tags},
                {'key': 'order', 'name': '排序', 'value': order_val},
            ]
        videos = []
        try:
            videos, _, _ = self._list('/videos?page=1&ps=%d' % PS)
        except Exception:
            pass
        return {'class': classes, 'filters': filters, 'list': videos}

    def homeVideoContent(self):
        try:
            videos, _, _ = self._list('/videos?page=1&ps=%d' % PS)
            return {'list': videos}
        except Exception:
            return {'list': []}

    # ---------------- 分类 ----------------
    def categoryContent(self, tid, pg, filter=False, extend=None):
        tid = str(tid or 'latest')
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        order = ''
        tag = ''
        if isinstance(extend, dict):
            order = (extend.get('order') or '').strip()
            tag = (extend.get('tag') or '').strip()
        params = ['page=%d' % page, 'ps=%d' % PS]
        if tid in ('latest', 'hot'):
            if tid == 'hot' or order == 'hits':
                params.append('order=hits')
        else:
            params.append('category_id=%s' % urllib.parse.quote(tid))
            if order == 'hits':
                params.append('order=hits')
        if tag:
            params.append('kw=' + urllib.parse.quote(tag))
        path = '/videos?' + '&'.join(params)
        try:
            lst, pages, total = self._list(path)
        except Exception:
            lst, pages, total = [], 1, 0
        return {'list': lst, 'page': page, 'pagecount': pages, 'limit': PS, 'total': total}

    # ---------------- 详情 ----------------
    def _episodes(self, play_url):
        out = []
        parts = [p for p in (play_url or '').split('#') if p.strip()]
        for i, seg in enumerate(parts):
            seg = seg.strip()
            if '$' in seg:
                name, url = seg.rsplit('$', 1)
            else:
                name, url = '', seg
            name = re.sub(r'^https?://[^/]+/', '', name).strip()
            url = url.strip()
            if not url.startswith('http'):
                continue
            out.append([name, url])
        if len(out) == 1:
            out[0][0] = '正片'
        for i, e in enumerate(out):
            if not e[0]:
                e[0] = '第%d集' % (i + 1)
        return out

    def detailContent(self, ids):
        vid = ids[0] if isinstance(ids, (list, tuple)) else str(ids)
        vid = str(vid).split(',')[0].strip()
        d = self.api('/movie?id=' + urllib.parse.quote(vid))
        info = d.get('info') or {}
        eps = self._episodes(info.get('play_url') or '')
        lines = []
        lines.append('分类：%s' % (info.get('category') or '—'))
        lines.append('播放：%s 次    点赞：%s    收藏：%s' % (
            _fmt_num(info.get('hits')), _fmt_num(info.get('likes')), _fmt_num(info.get('favorites'))))
        created = (info.get('created_at') or '')[:10]
        if created:
            lines.append('上架：%s' % created)
        if len(eps) > 1:
            lines.append('集数：共 %d 集' % len(eps))
        lines.append('片源：m3u8 直链，无需解析')
        vod = {
            'vod_id': vid,
            'vod_name': info.get('title') or '',
            'vod_pic': info.get('cover_url') or '',
            'vod_remarks': ('🔥' + _fmt_num(info.get('hits'))) if info.get('hits') else '',
            'vod_year': created[:4] if created else '',
            'vod_area': info.get('category') or '',
            'vod_content': '\n'.join(lines),
            'vod_play_from': '片网',
            'vod_play_url': '#'.join('%s$%s' % (n, u) for n, u in eps),
        }
        return {'list': [vod]}

    # ---------------- 搜索 ----------------
    def searchContent(self, key, quick=False, pg='1'):
        try:
            page = int(pg)
        except Exception:
            page = 1
        path = '/videos?page=%d&ps=%d&kw=%s' % (page, PS, urllib.parse.quote(key or ''))
        try:
            lst, pages, total = self._list(path)
        except Exception:
            lst, pages, total = [], 1, 0
        return {'list': lst, 'page': page, 'pagecount': pages, 'limit': PS, 'total': total}

    # ---------------- 播放 ----------------
    def _resolve_share(self, url):
        try:
            html = self._http(url, referer=self.site + '/')
        except Exception:
            return url
        for pat in (r'loadSource\(\s*["\']([^"\']+)["\']',
                    r'url\s*:\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
                    r'["\'](https?://[^"\']+\.m3u8[^"\']*)["\']'):
            m = re.search(pat, html)
            if m:
                return m.group(1)
        return url

    def _resolve_master(self, url):
        """master 列表挑码率最高的一路，避免部分盒子播 master 黑屏"""
        try:
            txt = self._http(url, referer=self.site + '/', retries=1, timeout=12)
        except Exception:
            return url
        if '#EXTM3U' not in txt:
            return url
        if '#EXT-X-STREAM-INF' not in txt:
            return url
        lines = [l.strip() for l in txt.splitlines() if l.strip()]
        best = None
        best_bw = -1
        for i, l in enumerate(lines):
            if l.startswith('#EXT-X-STREAM-INF'):
                m = re.search(r'BANDWIDTH=(\d+)', l)
                bw = int(m.group(1)) if m else 0
                nxt = ''
                for j in range(i + 1, len(lines)):
                    if not lines[j].startswith('#'):
                        nxt = lines[j]
                        break
                if nxt and bw > best_bw:
                    best_bw = bw
                    best = nxt
        if not best:
            return url
        return urllib.parse.urljoin(url, best)

    def playerContent(self, flag, id, vipFlags=None):
        url = (id or '').strip()
        final = url
        if '/share/' in url:
            final = self._resolve_share(url)
        if '.m3u8' in final:
            final = self._resolve_master(final)
        header = {'User-Agent': UA, 'Referer': self.site + '/'}
        return {'parse': 0, 'playUrl': '', 'url': final, 'header': header, 'jx': 0}


# ----------------------------------------------------------------------------
# 本机自测：python3 片网TVBox插件.py
# ----------------------------------------------------------------------------
if __name__ == '__main__':
    sp = Spider()
    sp.init('')
    home = sp.homeContent(True)
    print('分类数：', len(home['class']))
    print('首页条数：', len(home['list']))
    print('前几个分类：', ', '.join(c['type_name'] for c in home['class'][:6]))
    cid = home['class'][2]['type_id']
    page1 = sp.categoryContent(cid, '1', True, {'tag': '', 'order': ''})
    page2 = sp.categoryContent(cid, '2', True, {'tag': '', 'order': ''})
    hot = sp.categoryContent(cid, '1', True, {'tag': '巨乳', 'order': 'hits'})
    print('分类 %s：第1页 %d 条 / 共 %s 页 / 第2页 %d 条 / 巨乳+最热 %d 条' % (
        cid, len(page1['list']), page1['pagecount'], len(page2['list']), len(hot['list'])))
    sr = sp.searchContent('学生', False, '1')
    print('搜索「学生」：', len(sr['list']), '条 / 共', sr['pagecount'], '页')
    if page1['list']:
        det = sp.detailContent([page1['list'][0]['vod_id']])['list'][0]
        print('详情：', det['vod_name'][:30])
        print('播放：', det['vod_play_url'][:120])
        first = det['vod_play_url'].split('#')[0].split('$')[-1]
        print('最终地址：', sp.playerContent('', first)['url'][:120])
    print('自测结束')
