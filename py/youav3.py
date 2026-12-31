#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
源名称：YouAVHub v3
说明：FongMi 新语法（宿主 net SDK：self.net.req），不依赖 requests/bs4
"""

import base64
import html as html_lib
import json
import re
import urllib.parse

from base.spider import Spider as BaseSpider


class Spider(BaseSpider):
    name = "YouAVHub v3"
    base_url = "https://youavhub.com"

    class_name = [
        '日本AV', '巨乳', '熟女人妻', '中文字幕',
        '翹臀美尻', '亂倫、誘惑', '制服誘惑', '高潮潮吹', '多P群交',
        'SM調教', '抖陰短片', '激情口交', 'AV女優無碼', '野外性愛',
        '麻豆', '歐美無碼', '國產素人自拍', '同性戀', '18+成人激情電影'
    ]
    class_url = [
        '22', '20', '21', '23',
        '26', '29', '34', '27', '41',
        '38', '25', '39', '33', '40',
        '37', '28', '30', '32', '43'
    ]

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        'Referer': 'https://youavhub.com/',
    }
    timeout_ms = 15000
    page_size = 20

    def getName(self):
        return self.name

    def init(self, extend=""):
        pass

    def isVideoFormat(self, url):
        path = urllib.parse.urlsplit(str(url or '')).path.lower()
        return path.endswith(('.m3u8', '.mp4', '.mkv', '.flv'))

    def manualVideoCheck(self):
        return True

    # ---------- 网络：宿主 net SDK ----------
    def _get(self, url):
        try:
            resp = self.net.req(url, {
                'method': 'GET',
                'headers': self.headers,
                'timeout': self.timeout_ms,
                'callTimeout': self.timeout_ms,
                'cookie': True,
            })
            self._last_net = 'code=%s error=%s' % (resp.get('code') if resp else None, resp.get('error') if resp else 'no resp')
            if not resp or resp.get('error'):
                return None
            content = resp.get('content')
            if isinstance(content, bytes):
                return content.decode('utf-8', 'ignore')
            return content or None
        except Exception as e:
            self._last_net = 'exception=%s' % e
            return None

    def _proxy_pic(self, pic):
        # 封面走宿主代理带 Referer 拉取，绕图片防盗链
        if pic and pic.startswith('http'):
            try:
                return self.proxyUrl({'pic': pic})
            except Exception:
                return pic
        return pic

    # ---------- 解析工具 ----------
    @staticmethod
    def _attr(tag, name):
        m = re.search(name + r'\s*=\s*"([^"]*)"', tag) or re.search(name + r"\s*=\s*'([^']*)'", tag)
        return html_lib.unescape(m.group(1)).strip() if m else ''

    @staticmethod
    def _text(fragment):
        text = re.sub(r'<script.*?</script>', '', fragment or '', flags=re.S | re.I)
        text = re.sub(r'<[^>]+>', ' ', text)
        return re.sub(r'\s+', ' ', html_lib.unescape(text)).strip()

    @staticmethod
    def _extract_json_object(text, start):
        """从 start 处的 { 开始按括号配平提取 JSON 对象（处理嵌套 vod_data）。"""
        depth = 0
        in_str = False
        escape = False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                if escape:
                    escape = False
                elif ch == '\\':
                    escape = True
                elif ch == '"':
                    in_str = False
            elif ch == '"':
                in_str = True
            elif ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    return text[start:i + 1]
        return None

    def _player_data(self, html):
        m = re.search(r'var\s+(?:player_aaaa|player_data|MacPlayer)\s*=\s*\{', html or '')
        if not m:
            return {}
        raw = self._extract_json_object(html, m.end() - 1)
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except Exception:
            return {}

    def _parse_list(self, html):
        vod_list = []
        if not html:
            return vod_list
        seen = {}
        # 每个带 /id/数字 的 a 标签是一个卡片入口，按 id 去重保留信息最全的一条
        for m in re.finditer(r'<a\b([^>]*)>(.*?)</a>', html, re.S | re.I):
            attrs, inner = m.group(1), m.group(2)
            href = self._attr(attrs, 'href')
            # 只认详情/播放链接，排除分类导航（/vod/show/id/、/vod/type/id/）
            if '/show/' in href or '/type/' in href:
                continue
            if '/detail/' not in href and '/play/' not in href:
                continue
            id_match = re.search(r'/id/(\d+)', href)
            if not id_match:
                continue
            vod_id = id_match.group(1)
            title = self._attr(attrs, 'title')
            if not title:
                inner_no_span = re.sub(r'<span.*?</span>', '', inner, flags=re.S | re.I)
                title = self._text(inner_no_span)
            pic = ''
            for key in ('data-original', 'data-src', 'data-lazyload'):
                pic = self._attr(attrs, key)
                if pic:
                    break
            if not pic:
                style = self._attr(attrs, 'style')
                bg = re.search(r'url\(([^)]+)\)', style)
                if bg:
                    pic = bg.group(1).strip(' \'\"')
            if not pic:
                img = re.search(r'<img\b([^>]*)>', inner, re.I) or re.search(
                    r'<img\b([^>]*)>', html[m.end():m.end() + 800], re.I)
                if img:
                    for key in ('data-original', 'data-src', 'data-lazyload', 'src'):
                        pic = self._attr(img.group(1), key)
                        if pic:
                            break
            if pic:
                if pic.startswith('//'):
                    pic = 'https:' + pic
                pic = urllib.parse.urljoin(self.base_url, pic)
            remarks = ''
            tail = html[m.end():m.end() + 600]
            sub = re.search(r'class="[^"]*(?:pic_text|pic-text|vodlist_sub|pack-subtitle)[^"]*"[^>]*>(.*?)<', tail, re.S | re.I)
            if sub:
                remarks = self._text(sub.group(1))
            if not title and not pic:
                continue
            old = seen.get(vod_id)
            item = {
                'vod_id': vod_id,
                'vod_name': title,
                'vod_pic': self._proxy_pic(pic),
                'vod_remarks': remarks,
            }
            if old is None:
                seen[vod_id] = item
                vod_list.append(item)
            else:
                for key in ('vod_name', 'vod_pic', 'vod_remarks'):
                    if not old[key] and item[key]:
                        old[key] = item[key]
        return [v for v in vod_list if v['vod_name'] and v['vod_name'] not in self.class_name]

    @staticmethod
    def _diag(message):
        return {'vod_id': 'diag', 'vod_name': message, 'vod_pic': '', 'vod_remarks': '诊断'}

    # ---------- 接口 ----------
    def homeContent(self, filter=False):
        classes = [
            {'type_name': name, 'type_id': tid}
            for name, tid in zip(self.class_name, self.class_url)
        ]
        try:
            items = self._parse_list(self._get(self.base_url))
            if not items:
                items = [self._diag('YouAVHub v3 首页无数据（网络或页面结构变化）')]
        except Exception as e:
            items = [self._diag('YouAVHub v3 首页失败: %s' % e)]
        return {'class': classes, 'list': items}

    def homeVideoContent(self):
        return {'list': self._parse_list(self._get(self.base_url))}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        result = {'list': [], 'page': int(pg), 'pagecount': 99, 'limit': self.page_size, 'total': 999}
        try:
            url = '%s/index.php/vod/show/id/%s/page/%s/' % (self.base_url, tid, pg)
            result['list'] = self._parse_list(self._get(url))
            if not result['list']:
                result['list'] = [self._diag('YouAVHub v3 分类无数据 tid=%s pg=%s' % (tid, pg))]
        except Exception as e:
            result['list'] = [self._diag('YouAVHub v3 分类失败: %s' % e)]
        return result

    def detailContent(self, ids):
        try:
            vod_id = str(ids[0] if isinstance(ids, list) else ids)
            if vod_id.startswith('http'):
                url = vod_id
            elif vod_id.isdigit():
                url = '%s/index.php/vod/play/id/%s/sid/1/nid/1/' % (self.base_url, vod_id)
            else:
                url = urllib.parse.urljoin(self.base_url, vod_id)

            html = self._get(url)
            if not html:
                return {'list': [self._diag('YouAVHub v3 详情无数据 id=%s' % vod_id)]}

            pdata = self._player_data(html)
            title = (pdata.get('vod_data') or {}).get('vod_name', '')
            if not title:
                m = re.search(r'class="[^"]*(?:play_namebox|vodlist_title)[^"]*"[^>]*>(.*?)</', html, re.S | re.I) \
                    or re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S | re.I)
                title = self._text(m.group(1)) if m else ''

            pic = ''
            img = re.search(r'<img\b([^>]*class="[^"]*(?:play_vlist_thumb|vodlist_thumb)[^"]*"[^>]*)>', html, re.I) \
                or re.search(r'<img\b([^>]*)>', html, re.I)
            if img:
                for key in ('data-original', 'data-src', 'src'):
                    pic = self._attr(img.group(1), key)
                    if pic:
                        break
                if pic:
                    pic = urllib.parse.urljoin(self.base_url, pic)

            play_from_list = []
            play_url_list = []
            bofy = re.search(r'id="bofy"(.*)', html, re.S | re.I)
            section = bofy.group(1) if bofy else html
            tabs = [self._text(t) for t in re.findall(
                r'<li[^>]*class="[^"]*tab-play[^"]*"[^>]*>(.*?)</li>', section, re.S | re.I)]
            playlists = re.findall(
                r'<ul[^>]*class="[^"]*content_playlist[^"]*"[^>]*>(.*?)</ul>', section, re.S | re.I)
            for i, playlist in enumerate(playlists):
                episodes = []
                for m in re.finditer(r'<a\b([^>]*)>(.*?)</a>', playlist, re.S | re.I):
                    href = self._attr(m.group(1), 'href')
                    if not href:
                        continue
                    ep_title = self._text(m.group(2)) or '播放'
                    ep_url = urllib.parse.urljoin(self.base_url, href)
                    episodes.append('%s$%s' % (ep_title, ep_url))
                if episodes:
                    play_from_list.append(tabs[i] if i < len(tabs) and tabs[i] else '线路%d' % (i + 1))
                    play_url_list.append('#'.join(episodes))

            if not play_url_list:
                play_from_list.append('默认线路')
                play_url_list.append('正片$%s' % url)

            vod = {
                'vod_id': vod_id,
                'vod_name': title,
                'vod_pic': self._proxy_pic(pic),
                'vod_remarks': '',
                'vod_content': '',
                'vod_play_from': '$$$'.join(play_from_list),
                'vod_play_url': '$$$'.join(play_url_list),
            }
            return {'list': [vod]}
        except Exception as e:
            return {'list': [self._diag('YouAVHub v3 详情失败: %s' % e)]}

    def searchContent(self, key, quick=False, pg='1'):
        result = {'list': [], 'page': int(pg), 'pagecount': 1, 'limit': self.page_size, 'total': 0}
        if not key:
            return result
        try:
            encoded_key = key if '%' in key else urllib.parse.quote(key)
            # 预热首页拿 Cookie（宿主 cookie jar 持久化）
            self._get(self.base_url)
            url = '%s/vodsearch/-------------/?wd=%s&page=%s' % (self.base_url, encoded_key, pg)
            items = self._parse_list(self._get(url))
            if not items:
                alt_url = '%s/index.php/vod/search/?wd=%s&page=%s' % (self.base_url, encoded_key, pg)
                items = self._parse_list(self._get(alt_url))
            result['list'] = items
        except Exception as e:
            result['list'] = [self._diag('YouAVHub v3 搜索失败: %s' % e)]
        return result

    def playerContent(self, flag, id, vipFlags=None):
        result = {
            'parse': 1,
            'url': id,
            'header': {
                'User-Agent': self.headers['User-Agent'],
                'Referer': self.base_url,
            },
        }
        try:
            if '.m3u8' in id or '.mp4' in id:
                result['parse'] = 0
                return result
            url = id if id.startswith('http') else urllib.parse.urljoin(self.base_url, id)
            html = self._get(url)
            if html:
                pdata = self._player_data(html)
                play_url = pdata.get('url', '')
                if play_url:
                    # MacCMS encrypt: 1=unescape, 2=base64 后 unescape
                    encrypt = str(pdata.get('encrypt', '0'))
                    if encrypt == '2':
                        try:
                            play_url = base64.b64decode(play_url).decode('utf-8', 'ignore')
                        except Exception:
                            pass
                    play_url = urllib.parse.unquote(play_url).replace('\\/', '/')
                    if play_url.startswith('//'):
                        play_url = 'https:' + play_url
                    play_url = urllib.parse.urljoin(self.base_url, play_url)
                    result['url'] = play_url
                    result['parse'] = 0 if ('.m3u8' in play_url or '.mp4' in play_url) else 1
                    return result
                result['msg'] = 'v2 未提取到播放地址 html=%d player_keys=%s net=%s' % (
                    len(html), ','.join(pdata.keys()), getattr(self, '_last_net', ''))
                m = re.search(r'(https?://[^\s"\']+\.m3u8[^\s"\']*)', html)
                if m:
                    result['parse'] = 0
                    result['url'] = m.group(1).replace('\\/', '/')
                    return result
            if not html:
                result['msg'] = 'v2 播放页拉取失败 net=%s' % getattr(self, '_last_net', '')
            result['url'] = url
            return result
        except Exception:
            return result

    def proxy(self, params):
        pic = (params or {}).get('pic')
        if pic:
            try:
                resp = self.net.stream(pic, {
                    'headers': self.headers,
                    'timeout': self.timeout_ms,
                    'callTimeout': self.timeout_ms,
                    'cookie': True,
                })
                return [resp.get('code', 200), resp.get('contentType', 'image/jpeg'),
                        resp.get('stream'), resp.get('headers') or {}]
            except Exception as e:
                return [502, 'text/plain; charset=utf-8', 'pic proxy failed: %s' % e, {}]
        return [404, 'text/plain; charset=utf-8', 'not found', {}]
