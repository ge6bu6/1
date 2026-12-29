# -*- coding: utf-8 -*-
# 海角社区 haijiao.com 猴油版
#by 过客
import sys, re, json, base64, time
sys.path.append('..')
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        def getProxyUrl(self):
            return 'http://127.0.0.1:9978/proxy?do=py'
        def getCache(self, k):
            return getattr(self, '_cache', {}).get(k)
        def setCache(self, k, v):
            if not hasattr(self, '_cache'):
                self._cache = {}
            self._cache[k] = v

try:
    import requests
except Exception:
    requests = None

VERSION = 'v5'
# 内嵌免费账号（2026-12-29 注册），令牌失效自动重登
BUILTIN_USER = 'hj51ebc244'
BUILTIN_PASS = 'hhOwYd6mX3tv9u'
FREE_TOPIC_ID = 2174028
# login/conf 下发的大陆域名排前，主域名兜底；运行时拉 conf 更新
SEED_DOMAINS = ['https://ma590s524hgm.top', 'https://5yqtr2xb2lm7.top',
                'https://mu0lb143p9zr.top', 'https://8d37a50d75f0ced.top',
                'https://www.haijiao.com', 'https://haijiao.com']
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
# 分片预取缓存：站方分片1秒一片、单连接速度≈码率必然卡，代理并发预取后面几片喂播放器
import threading as _threading
_SEG_CACHE = {}
_SEG_INFLIGHT = set()
_SEG_LIST = []
_SEG_LOCK = _threading.Lock()
_SEG_SESSION = None
_COVER_CACHE = {}

# 帖子视频板块（实探有视频的才进；番号大全0视频、猫咪AV/草榴社区空，已去掉）
TOPIC_NODES = [
    ('node_1001', '收费视频', 1001),
    ('node_2020', '海角视频', 2020),
    ('node_1288', '伦理之爱', 1288),
    ('node_217', '绿帽影视', 217),
    ('node_972', '销魂视频', 972),
    ('node_971', '耳目盛宴', 971),
    ('node_973', '激情时刻', 973),
]
# V视频父分类 + 子分类（video-center/category/list 全量）
VC_CATS = [
    (23, '内容', [(24, '乱伦'), (25, '口交'), (26, '肛交'), (27, '中出'), (28, '多人群P'),
                  (29, 'SM'), (30, '绿帽'), (31, '人妻'), (32, '出轨'), (33, '自慰')]),
    (12, '服装', [(13, '教师'), (14, '空姐'), (15, 'OL'), (16, '丝袜'), (17, '高跟鞋'),
                  (18, '内衣比基尼'), (19, '秘书'), (20, '学生'), (21, '警察'), (22, 'COSPLAY')]),
    (1, '类型', [(2, 'AV'), (3, '动漫'), (4, '素人'), (5, '街拍'), (6, 'AI'),
                 (7, '偷拍'), (8, '演员'), (10, '恋物癖'), (11, '玩具')]),
    (34, '特色', [(35, '野战'), (36, '重口味'), (37, '贫乳'), (38, '脱衣舞'), (39, '按摩'),
                  (40, '校园'), (41, '巨屌'), (42, '巨乳'), (43, '巨臀'), (44, '胖女'), (45, '第一视角')]),
    (46, '特殊', [(47, '老少'), (48, 'SHEMALE'), (49, '女同'), (50, '男男'), (51, '变性人')]),
    (52, '地区', [(53, '东南亚'), (54, '欧美'), (55, '港澳台'), (56, '俄罗斯'), (57, '国产'),
                  (58, '非洲'), (59, '印度'), (60, '日韩'), (61, '黑人')]),
]

CUSTOM_B64 = "ABCD*EFGHIJKLMNOPQRSTUVWX#YZabcdefghijklmnopqrstuvwxyz1234567890"
STD_B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
_B64_TRANS = str.maketrans(CUSTOM_B64, STD_B64)


def _dec3(data):
    if not isinstance(data, str):
        return data
    d = data
    for _ in range(3):
        d = base64.b64decode(d).decode('utf-8')
    return json.loads(d)


def _dur(sec):
    try:
        sec = int(sec)
    except Exception:
        return ''
    if sec <= 0:
        return ''
    h, m, s = sec // 3600, (sec % 3600) // 60, sec % 60
    return '%d:%02d:%02d' % (h, m, s) if h else '%d:%02d' % (m, s)


def _date(s, full=False):
    s = str(s or '')[:10]
    if len(s) < 10:
        return ''
    return s if full else s[5:]


def _price(sale):
    # 钻石 amount 是分（1000=10.00钻石，内容售价实证），金币是面值
    amt = sale.get('amount')
    if sale.get('money_type') == 1:
        return '💰%s金币' % amt
    v = amt / 100.0
    return '💰%s钻石' % ('%g' % v)


class Spider(BaseSpider):
    def __init__(self):
        self._log = []
        self._session = requests.Session() if requests else None
        self._token = ''
        self._uid = ''
        self._domains = list(SEED_DOMAINS)

    def getName(self):
        return '海角社区'

    def getDependence(self):
        return []

    def init(self, extend=''):
        ext = str(extend or '').strip()
        if '$$$' in ext:
            parts = ext.split('$$$')
            self._token = parts[0].strip()
            self._uid = parts[1].strip() if len(parts) > 1 else ''
        elif ext and len(ext) >= 16 and ' ' not in ext:
            self._token = ext
        if not self._token:
            try:
                cached_auth = self.getCache('haijiao_auth_' + VERSION)
                if cached_auth:
                    auth = json.loads(cached_auth)
                    self._token = auth.get('token') or ''
                    self._uid = str(auth.get('uid') or '')
            except Exception:
                pass
        try:
            cached = self.getCache('haijiao_domains_' + VERSION)
            if cached:
                doms = json.loads(cached)
                if isinstance(doms, list) and doms:
                    self._domains = doms
        except Exception:
            pass

    # ---------- 基础请求 ----------
    def _log_add(self, msg):
        try:
            self._log.append('%s %s' % (time.strftime('%H:%M:%S'), msg))
            self._log = self._log[-60:]
            self.setCache('haijiao_log_' + VERSION, '\n'.join(self._log))
        except Exception:
            pass

    def _headers(self, auth=False):
        h = {'User-Agent': UA, 'Referer': 'https://haijiao.com/home',
             'pcVer': '2', 'X-HJ-Internal': '1'}
        if auth and self._token:
            h['x-user-token'] = self._token
            if self._uid:
                h['x-user-id'] = self._uid
        return h

    def _raw(self, method, url, params=None, body=None, auth=False, timeout=12):
        if requests and self._session is not None:
            r = self._session.request(method, url, headers=self._headers(auth),
                                       params=params, json=body, timeout=timeout)
            return r.status_code, r.content
        import urllib.request, urllib.parse
        if params:
            url = url + '?' + urllib.parse.urlencode(params)
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        for k, v in self._headers(auth).items():
            req.add_header(k, v)
        if data:
            req.add_header('Content-Type', 'application/json')
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()

    def _api(self, path, params=None, body=None, auth=False, timeout=12):
        """走域名池，成功把走通域名挪到最前并缓存。返回解码后的 data，失败 None。"""
        last = ''
        for dom in list(self._domains):
            try:
                method = 'POST' if body is not None else 'GET'
                code, content = self._raw(method, dom + '/api' + path, params, body, auth, timeout)
                j = json.loads(content.decode('utf-8'))
                if not isinstance(j, dict) or 'success' not in j:
                    last = 'bad json'
                    continue
                if self._domains[0] != dom:
                    self._domains.remove(dom)
                    self._domains.insert(0, dom)
                    try:
                        self.setCache('haijiao_domains_' + VERSION, json.dumps(self._domains))
                    except Exception:
                        pass
                if not j.get('success'):
                    self._log_add('%s success=false errorCode=%s %s' % (path, j.get('errorCode'), j.get('message') or ''))
                    return None
                return _dec3(j.get('data'))
            except Exception as e:
                last = str(e)[:120]
                continue
        self._log_add('%s 全域名失败 %s' % (path, last))
        return None

    def _refresh_domains(self):
        try:
            conf = self._api('/login/conf', timeout=8)
            if isinstance(conf, dict):
                doms = []
                for k in ('domain', 'domain2', 'backupDomain', 'finalRedirectDomain', 'domainAbroad'):
                    v = str(conf.get(k) or '').strip().rstrip('/')
                    if v.startswith('http') and v not in doms:
                        doms.append(v)
                for d in SEED_DOMAINS:
                    if d not in doms:
                        doms.append(d)
                if doms:
                    self._domains = doms
                    self.setCache('haijiao_domains_' + VERSION, json.dumps(doms))
        except Exception:
            pass

    # ---------- 海报 ----------
    def _poster(self, url):
        if not url:
            return ''
        try:
            base = self.getProxyUrl()
        except Exception:
            base = 'http://127.0.0.1:9978/proxy?do=py'
        from urllib.parse import quote
        sep = '&' if '?' in base else '?'
        u = base + sep + 'type=image&url=' + quote(str(url), safe='')
        site_key = getattr(self, 'siteKey', '') or ''
        if site_key:
            u += '&siteKey=' + quote(str(site_key), safe='')
        return u

    def _topic_cover(self, topic):
        for a in topic.get('attachments') or []:
            if a.get('category') == 'video' and a.get('coverUrl'):
                return a['coverUrl']
        for a in topic.get('attachments') or []:
            if a.get('category') == 'images' and a.get('remoteUrl'):
                return a['remoteUrl']
        return ''

    def _topic_item(self, t):
        sale = t.get('sale') if isinstance(t.get('sale'), dict) else None
        remarks = []
        if sale and sale.get('amount'):
            remarks.append(_price(sale))
        elif t.get('type') == 1 or t.get('money_type'):
            remarks.append('💰出售')
        else:
            remarks.append('免费')
        d = _date(t.get('createTime'))
        if d:
            remarks.append(d)
        dur = ''
        for a in t.get('attachments') or []:
            if a.get('category') == 'video' and a.get('video_time_length'):
                dur = _dur(a['video_time_length'])
                break
        if dur:
            remarks.append(dur)
        return {'vod_id': 't_%s' % t.get('topicId'), 'vod_name': t.get('title') or '',
                'vod_pic': self._poster(self._topic_cover(t) or _COVER_CACHE.get(str(t.get('topicId'))) or ''),
                'vod_remarks': ' · '.join(remarks)}

    def _vc_item(self, v):
        remarks = []
        remarks.append('🎟观影券' if v.get('access_type') == 2 else '免费')
        d = _date(v.get('created_at'))
        if d:
            remarks.append(d)
        dur = _dur(v.get('duration_seconds'))
        if dur:
            remarks.append(dur)
        return {'vod_id': 'v_%s' % v.get('id'), 'vod_name': v.get('title') or '',
                'vod_pic': self._poster(v.get('cover_url') or ''),
                'vod_remarks': ' · '.join(remarks)}

    def _fill_covers(self, topics):
        # 出售帖列表 attachments 为空没海报，详情里有视频 coverUrl，并发补（匿名可拿）
        missing = [t for t in topics if not self._topic_cover(t)
                   and str(t.get('topicId')) not in _COVER_CACHE]
        if missing:
            dom = self._domains[0] if self._domains else ''
            def fetch(t):
                try:
                    code, content = self._raw('GET', dom + '/api/topic/%s' % t.get('topicId'), timeout=8)
                    j = json.loads(content.decode('utf-8'))
                    det = _dec3(j.get('data')) if j.get('success') else None
                    cov = self._topic_cover(det) if isinstance(det, dict) else ''
                    _COVER_CACHE[str(t.get('topicId'))] = cov
                except Exception:
                    _COVER_CACHE[str(t.get('topicId'))] = ''
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=8) as ex:
                list(ex.map(fetch, missing[:24]))

    def _topic_list(self, data, page=1):
        res = []
        if isinstance(data, dict):
            res = data.get('results') or []
        elif isinstance(data, list):
            res = data
        hv = [t for t in res if t.get('hasVideo')]
        self._fill_covers(hv[:36])
        items = [self._topic_item(t) for t in hv]
        total = 10000
        if isinstance(data, dict) and isinstance(data.get('page'), dict):
            total = data['page'].get('total') or total
        return {'list': items, 'page': page, 'pagecount': max(1, (int(total) + 29) // 30),
                'limit': 30, 'total': int(total)}

    def _vc_list(self, data, page=1):
        res = data.get('results') or [] if isinstance(data, dict) else []
        total = 10000
        if isinstance(data, dict) and isinstance(data.get('page'), dict):
            total = data['page'].get('total') or total
        return {'list': [self._vc_item(v) for v in res], 'page': page,
                'pagecount': max(1, (int(total) + 29) // 30), 'limit': 30, 'total': int(total)}

    # ---------- 首页 / 分类 ----------
    def homeContent(self, filter=False):
        classes = [{'type_id': 'latest', 'type_name': '最新'},
                   {'type_id': 'hot', 'type_name': '热门'},
                   {'type_id': 'cream', 'type_name': '精华'},
                   {'type_id': 'sale', 'type_name': '出售'}]
        for tid, name, _nid in TOPIC_NODES:
            classes.append({'type_id': tid, 'type_name': name})
        classes.append({'type_id': 'vc_latest', 'type_name': 'V视频最新'})
        for pid, pname, _children in VC_CATS:
            classes.append({'type_id': 'vc_%d' % pid, 'type_name': 'V·' + pname})
        # 子分类全部排在父分类后面，按父顺序分组，只显原名
        for pid, _pname, children in VC_CATS:
            for cid, cname in children:
                classes.append({'type_id': 'vcs_%d' % cid, 'type_name': cname})
        sort_filter = [{'key': 'type', 'name': '排序', 'value': [
            {'n': '最新', 'v': '1'}, {'n': '热门', 'v': '2'},
            {'n': '精华', 'v': '3'}, {'n': '出售', 'v': '5'}]}]
        vc_sort = [{'key': 'sort', 'name': '排序', 'value': [
            {'n': '最新', 'v': 'desc'}, {'n': '最旧', 'v': 'asc'}]}]
        filters = {}
        for tid, _name, _nid in TOPIC_NODES:
            filters[tid] = sort_filter
        filters['vc_latest'] = vc_sort
        for pid, _pname, children in VC_CATS:
            sub = [{'n': '全部', 'v': ''}] + [{'n': cname, 'v': str(cid)} for cid, cname in children]
            filters['vc_%d' % pid] = [{'key': 'sub', 'name': '子分类', 'value': sub}] + vc_sort
            for cid, _cname in children:
                filters['vcs_%d' % cid] = vc_sort
        return {'class': classes, 'filters': filters}

    def homeVideoContent(self):
        data = self._api('/topic/node/topics', {'nodeId': 0, 'type': 1, 'page': 1, 'limit': 80})
        return self._topic_list(data, 1)

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        extend = extend or {}
        tid = str(tid)
        if tid == 'latest':
            return self._topic_list(self._api('/topic/node/topics',
                                    {'nodeId': 0, 'type': 1, 'page': pg, 'limit': 80}), pg)
        if tid == 'hot':
            return self._topic_list(self._api('/topic/hot/topics',
                                    {'page': pg, 'limit': 80}), pg)
        if tid == 'cream':
            return self._topic_list(self._api('/topic/node/topics',
                                    {'nodeId': 0, 'type': 3, 'page': pg, 'limit': 80}), pg)
        if tid == 'sale':
            return self._topic_list(self._api('/topic/node/topics',
                                    {'nodeId': 0, 'type': 5, 'page': pg, 'limit': 80}), pg)
        if tid.startswith('node_'):
            node_id = tid[5:]
            ty = str(extend.get('type') or '1')
            return self._topic_list(self._api('/topic/node/topics',
                                    {'nodeId': node_id, 'type': ty, 'page': pg, 'limit': 80}), pg)
        if tid == 'vc_latest' or tid.startswith('vc_') or tid.startswith('vcs_'):
            params = {'page': pg, 'limit': 30, 'sort': str(extend.get('sort') or 'desc')}
            if tid.startswith('vcs_'):
                params['category_id'] = tid[4:]
            elif tid.startswith('vc_'):
                if extend.get('sub'):
                    params['category_id'] = extend['sub']
                else:
                    params['top_category_id'] = tid[3:]
            return self._vc_list(self._api('/video-center/video/list', params), pg)
        if tid.startswith('tag_'):
            from urllib.parse import unquote
            tag = unquote(tid[4:])
            data = self._api('/topic/search_topic_by_tag', {'tag': tag, 'page': pg, 'limit': 80})
            out = self._topic_list(data, pg)
            # 标签接口按旧到新给，页内按日期倒序
            res = (data.get('results') or []) if isinstance(data, dict) else []
            dated = {str(t.get('topicId')): str(t.get('createTime') or '') for t in res}
            out['list'].sort(key=lambda x: dated.get(x['vod_id'][2:], ''), reverse=True)
            return out
        if tid.startswith('vtag_'):
            from urllib.parse import unquote
            tag = unquote(tid[5:])
            return self._vc_list(self._api('/video-center/video/list',
                                 {'tag_name': tag, 'page': pg, 'limit': 30, 'sort': 'desc'}), pg)
        if tid.startswith('author_'):
            # author_<uid>：node/topics 带 userId 就是该作者全部帖子（实测 total=作者帖数、日期倒序）
            uid = tid[7:]
            data = self._api('/topic/node/topics',
                             {'nodeId': 0, 'type': 1, 'page': pg, 'limit': 80, 'userId': uid})
            return self._topic_list(data, pg)
        if tid.startswith('vauthor_'):
            # vauthor_<种子视频id>_<uid>：V视频列表不认作者参数，related-list 给同作者12部，过滤+日期倒序
            rest = tid[8:]
            seed, _, uid = rest.partition('_')
            data = self._api('/video-center/video/related-list', {'video_id': seed})
            res = data if isinstance(data, list) else ((data.get('results') or []) if isinstance(data, dict) else [])
            mine = [v for v in res if str((v.get('author') or {}).get('id')) == str(uid)]
            mine.sort(key=lambda v: str(v.get('created_at') or ''), reverse=True)
            return {'list': [self._vc_item(v) for v in mine], 'page': 1,
                    'pagecount': 1, 'limit': 30, 'total': len(mine)}
        return {'list': [], 'page': pg, 'pagecount': 1, 'limit': 30, 'total': 0}

    # ---------- 详情 ----------
    def _tag(self, tid, name):
        name = str(name or '').strip()
        if not name or '}' in name or '"' in name:
            return name
        return '[a=cr:{"id":"%s","name":"%s"}/]%s[/a]' % (tid, name, name)

    def detailContent(self, ids):
        vod_id = str(ids[0]) if ids else ''
        if vod_id == 'haijiao_log':
            log = ''
            try:
                log = self.getCache('haijiao_log_' + VERSION) or ''
            except Exception:
                pass
            return {'list': [{'vod_id': 'haijiao_log', 'vod_name': '海角社区日志',
                              'vod_pic': '', 'vod_content': log or '暂无日志',
                              'vod_play_from': '日志', 'vod_play_url': '日志$log'}]}
        if vod_id.startswith('v_'):
            return self._vc_detail(vod_id[2:])
        tid = vod_id[2:] if vod_id.startswith('t_') else vod_id
        det = self._api('/topic/' + str(tid), auth=bool(self._token))
        if not isinstance(det, dict):
            return {'list': [{'vod_id': vod_id, 'vod_name': '加载失败，搜「海角社区日志」看原因',
                              'vod_pic': '', 'vod_play_from': '海角', 'vod_play_url': '失败$fail'}]}
        from urllib.parse import quote
        user = det.get('user') or {}
        # 作者可点：author_<uid> 走 node/topics?userId 出他全部视频帖（实测通）
        author = self._tag('author_%s' % user.get('id'), user.get('nickname')) if user.get('id') else str(user.get('nickname') or '')
        tags = []
        for tg in det.get('tags') or []:
            if tg.get('tagName'):
                tags.append(self._tag('tag_' + quote(str(tg['tagName']), safe=''), tg['tagName']))
        sale = det.get('sale') if isinstance(det.get('sale'), dict) else None
        remarks = []
        if sale and sale.get('amount'):
            remarks.append(_price(sale))
        elif det.get('type') == 1 or det.get('money_type'):
            remarks.append('💰出售')
        else:
            remarks.append('免费')
        d = _date(det.get('createTime'), full=True)
        if d:
            remarks.append(d)
        for a in det.get('attachments') or []:
            if a.get('category') == 'video' and a.get('video_time_length'):
                dur0 = _dur(a['video_time_length'])
                if dur0:
                    remarks.append(dur0)
                break
        episodes = []
        for a in det.get('attachments') or []:
            if a.get('category') != 'video':
                continue
            dur = _dur(a.get('video_time_length'))
            label = '完整版' + (' ' + dur if dur else '')
            if not self._token:
                label += ''
            episodes.append('%s$att_%s_%s' % (label, a.get('id'), tid))
            if a.get('remoteUrl') and '_preview' in str(a['remoteUrl']):
                episodes.append('试看30秒$pre_%s' % quote(str(a['remoteUrl']), safe=''))
        if not episodes:
            episodes = ['站方未给视频地址$fail']
        content = re.sub(r'<[^>]+>', '', str(det.get('content') or det.get('liteContent') or ''))
        content = re.sub(r'\[(door|emoji)\][^\[]*\[/\1\]', '', content).strip()[:2000]
        vod = {'vod_id': vod_id, 'vod_name': det.get('title') or '',
               'vod_pic': self._poster(self._topic_cover(det)),
               'vod_remarks': ' · '.join(remarks),
               'vod_year': d[:4] if d else '',
               'vod_area': (det.get('node') or {}).get('name') or '',
               'vod_actor': author,
               'vod_director': ' / '.join(tags),
               'vod_content': content,
               'vod_play_from': '海角完整版',
               'vod_play_url': '#'.join(episodes)}
        return {'list': [vod]}

    def _vc_detail(self, vid):
        det = self._api('/video-center/video/detail', {'id': vid}, auth=bool(self._token))
        if not isinstance(det, dict):
            return {'list': [{'vod_id': 'v_' + str(vid), 'vod_name': '加载失败，搜「海角社区日志」看原因',
                              'vod_pic': '', 'vod_play_from': '海角', 'vod_play_url': '失败$fail'}]}
        from urllib.parse import quote
        au = det.get('author') or {}
        # 作者可点：vauthor_<本视频id>_<uid> 走 related-list 出同作者作品（站方给12部）
        author = self._tag('vauthor_%s_%s' % (vid, au.get('id')), au.get('nickname')) if au.get('id') else str(au.get('nickname') or '')
        tags = []
        for tg in det.get('tags') or []:
            if tg.get('name'):
                tags.append(self._tag('vtag_' + quote(str(tg['name']), safe=''), tg['name']))
        remarks = ['🎟观影券' if det.get('access_type') == 2 else '免费']
        d = _date(det.get('created_at'), full=True)
        if d:
            remarks.append(d)
        dur = _dur(det.get('duration_seconds'))
        if dur:
            remarks.append(dur)
        label = '完整版' + (' ' + dur if dur else '')
        if not self._token:
            label += ''
        vod = {'vod_id': 'v_' + str(vid), 'vod_name': det.get('title') or '',
               'vod_pic': self._poster(det.get('cover_url') or ''),
               'vod_remarks': ' · '.join(remarks),
               'vod_year': d[:4] if d else '',
               'vod_area': (det.get('category') or {}).get('name') or '',
               'vod_actor': author,
               'vod_director': ' / '.join(tags),
               'vod_content': str(det.get('description') or ''),
               'vod_play_from': '海角完整版',
               'vod_play_url': '%s$att_%s_%s' % (label, det.get('attachment_id'), vid)}
        return {'list': [vod]}

    # ---------- 搜索 ----------
    def searchContent(self, key, quick, pg=1):
        pg = int(pg or 1)
        key = str(key or '').strip()
        if key in ('海角社区日志', '海角日志'):
            return {'list': [{'vod_id': 'haijiao_log', 'vod_name': '海角社区日志',
                              'vod_pic': '', 'vod_remarks': VERSION}],
                    'page': 1, 'pagecount': 1, 'limit': 30, 'total': 1}
        if not key:
            return {'list': [], 'page': pg, 'pagecount': 1, 'limit': 30, 'total': 0}
        items = []
        seen = set()
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as ex:
            f1 = ex.submit(self._api, '/topic/searchV2',
                           {'key': key, 'node_id': 0, 'page': pg, 'limit': 80}, None, False, 10)
            f2 = ex.submit(self._api, '/video-center/video/list',
                           {'keyword': key, 'page': pg, 'limit': 20, 'sort': 'desc'}, None, False, 10)
            data = f1.result()
            vc = f2.result()
        res = (data.get('results') or []) if isinstance(data, dict) else []
        self._fill_covers([t for t in res if t.get('hasVideo')][:30])
        for t in res:
            if t.get('hasVideo') and t.get('topicId') not in seen:
                seen.add(t.get('topicId'))
                items.append((str(t.get('createTime') or ''), self._topic_item(t)))
        for v in (vc.get('results') or []) if isinstance(vc, dict) else []:
            items.append((str(v.get('created_at') or '').replace('T', ' '), self._vc_item(v)))
        items.sort(key=lambda x: x[0], reverse=True)
        out = [x[1] for x in items][:30]
        return {'list': out, 'page': pg, 'pagecount': pg + (1 if out else 0),
                'limit': 30, 'total': len(out)}

    # ---------- 播放 ----------
    def _login(self):
        import hashlib
        sign = hashlib.md5((BUILTIN_USER + BUILTIN_PASS + UA).encode()).hexdigest()
        body = {'Username': BUILTIN_USER, 'Password': BUILTIN_PASS, 'CaptchaCode': '',
                'CaptchaId': '', 'Ref': '', 'Sign': sign, 'CaptchaImg': 'e'}
        data = self._api('/login/signin', body=body, timeout=15)
        if isinstance(data, dict) and data.get('token'):
            self._token = data['token']
            self._uid = str((data.get('user') or {}).get('id') or '')
            try:
                self.setCache('haijiao_auth_' + VERSION,
                              json.dumps({'token': self._token, 'uid': self._uid}))
            except Exception:
                pass
            self._log_add('内嵌账号登录成功')
            return True
        self._log_add('内嵌账号登录失败')
        return False

    def _ensure_token(self):
        if self._token:
            return True
        try:
            cached_auth = self.getCache('haijiao_auth_' + VERSION)
            if cached_auth:
                auth = json.loads(cached_auth)
                self._token = auth.get('token') or ''
                self._uid = str(auth.get('uid') or '')
                if self._token:
                    return True
        except Exception:
            pass
        return self._login()

    def _attachment_url(self, att_id):
        """猴油脚本核心：拿免费帖 resource_id 换完整版地址。"""
        body = {'id': int(att_id), 'resource_id': FREE_TOPIC_ID,
                'resource_type': 'topic', 'line': 'normal1'}
        data = self._api('/attachment', body=body, auth=True, timeout=15)
        if isinstance(data, dict) and str(data.get('remoteUrl') or '').startswith('http'):
            return data['remoteUrl']
        # 令牌被拒：清缓存换新登录重试一次
        self._token = ''
        try:
            self.setCache('haijiao_auth_' + VERSION, '')
        except Exception:
            pass
        if self._login():
            data = self._api('/attachment', body=body, auth=True, timeout=15)
            if isinstance(data, dict) and str(data.get('remoteUrl') or '').startswith('http'):
                return data['remoteUrl']
        return ''

    def playerContent(self, flag, id, vipFlags):
        pid = str(id or '')
        header = {'User-Agent': UA, 'Referer': 'https://haijiao.com/home'}
        if pid.startswith('pre_'):
            from urllib.parse import unquote
            url = unquote(pid[4:])
            return {'parse': 0, 'url': self._proxy_url('m3u8', url), 'header': header}
        if pid.startswith('att_'):
            att_id = pid[4:].split('_')[0]
            if not self._ensure_token():
                self._log_add('播放登录失败：内嵌账号登不上，ext 可填自己 token$$$uid')
                return {'parse': 0, 'url': '', 'header': header}
            url = self._attachment_url(att_id)
            if not url:
                self._log_add('attachment 没拿到地址 att=%s（token过期或未登录）' % att_id)
                return {'parse': 0, 'url': '', 'header': header}
            if '.m3u8' in url:
                return {'parse': 0, 'url': self._proxy_url('m3u8', url), 'header': header}
            return {'parse': 0, 'url': url, 'header': header}
        return {'parse': 0, 'url': '', 'header': header}

    def _proxy_url(self, typ, url, extra=''):
        try:
            base = self.getProxyUrl()
        except Exception:
            base = 'http://127.0.0.1:9978/proxy?do=py'
        from urllib.parse import quote
        sep = '&' if '?' in base else '?'
        u = base + sep + 'type=' + typ + '&url=' + quote(str(url), safe='') + extra
        site_key = getattr(self, 'siteKey', '') or ''
        if site_key:
            u += '&siteKey=' + quote(str(site_key), safe='')
        return u

    # ---------- 本地代理：海报解密 / 清单改写 / 密钥 XOR ----------
    def localProxy(self, params):
        if not hasattr(self, '_session') or self._session is None:
            self._session = requests.Session() if requests else None
        if not hasattr(self, '_log'):
            self._log = []
        if not hasattr(self, '_token'):
            self._token = ''
            self._uid = ''
            self._domains = list(SEED_DOMAINS)
        params = params or {}
        typ = params.get('type') or ''
        url = params.get('url') or ''
        try:
            if typ == 'image':
                return self._proxy_image(url)
            if typ == 'm3u8':
                return self._proxy_m3u8(url)
            if typ == 'key':
                return self._proxy_key(url, params.get('sec') or '')
            if typ == 'seg':
                return self._proxy_seg(url, params.get('i') or '')
        except Exception as e:
            self._log_add('localProxy %s 失败 %s' % (typ, str(e)[:120]))
        return [404, 'text/plain', b'not found']

    def _fetch_bytes(self, url, timeout=15):
        if requests and self._session is not None:
            r = self._session.get(url, headers=self._headers(), timeout=timeout)
            return r.status_code, r.content
        import urllib.request
        req = urllib.request.Request(url)
        for k, v in self._headers().items():
            req.add_header(k, v)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()

    def _proxy_image(self, url):
        code, content = self._fetch_bytes(url)
        if code != 200 or not content:
            return [404, 'text/plain', b'not found']
        img = content
        if content[:1] == b'#' or url.split('?')[0].endswith('.txt'):
            txt = content.decode('utf-8', 'ignore').strip()
            decoded = base64.b64decode(txt.translate(_B64_TRANS) + '=' * (-len(txt) % 4))
            if decoded.startswith(b'data:') and b',' in decoded:
                img = base64.b64decode(decoded.split(b',', 1)[1])
            else:
                img = decoded
        mime = 'image/jpeg'
        if img[:8] == b'\x89PNG\r\n\x1a\n':
            mime = 'image/png'
        elif img[:6] in (b'GIF87a', b'GIF89a'):
            mime = 'image/gif'
        elif img[:4] == b'RIFF' and img[8:12] == b'WEBP':
            mime = 'image/webp'
        return [200, mime, img]

    def _proxy_m3u8(self, url):
        code, content = self._fetch_bytes(url)
        text = content.decode('utf-8', 'ignore')
        if '#EXTM3U' not in text:
            return [404, 'text/plain', b'not found']
        from urllib.parse import urljoin, quote
        # 主清单选最高码率变体（猴油脚本同款）
        if '#EXT-X-STREAM-INF' in text:
            lines = text.splitlines()
            best, best_bw = '', -1
            for i, ln in enumerate(lines):
                if ln.startswith('#EXT-X-STREAM-INF'):
                    m = re.search(r'BANDWIDTH=(\d+)', ln)
                    bw = int(m.group(1)) if m else 0
                    u = lines[i + 1].strip() if i + 1 < len(lines) else ''
                    if u and not u.startswith('#') and bw >= best_bw:
                        best, best_bw = u, bw
            if best:
                return self._proxy_m3u8(urljoin(url, best))
        secret_url = url.split('?')[0]
        secret_url = re.sub(r'\.m3u8$', '.jpg', secret_url, flags=re.I)
        seg_urls = [urljoin(url, ln.strip()) for ln in text.splitlines()
                    if ln.strip() and not ln.strip().startswith('#')]
        with _SEG_LOCK:
            _SEG_LIST[:] = seg_urls
        seg_index = {u: i for i, u in enumerate(seg_urls)}
        out = []
        for ln in text.splitlines():
            s = ln.strip()
            if s.startswith('#EXT-X-KEY'):
                m = re.search(r'URI="([^"]*)"', s)
                if m:
                    key_url = urljoin(url, m.group(1))
                    proxy_key = self._proxy_url('key', key_url,
                                                '&sec=' + quote(secret_url, safe=''))
                    s = s.replace(m.group(1), proxy_key)
                out.append(s)
            elif s and not s.startswith('#'):
                su = urljoin(url, s)
                out.append(self._proxy_url('seg', su, '&i=%d' % seg_index.get(su, -1)))
            else:
                out.append(ln)
        return [200, 'application/vnd.apple.mpegurl', '\n'.join(out).encode()]

    def _seg_fetch(self, url):
        global _SEG_SESSION
        if requests:
            if _SEG_SESSION is None:
                _SEG_SESSION = requests.Session()
                try:
                    from requests.adapters import HTTPAdapter
                    _SEG_SESSION.mount('https://', HTTPAdapter(pool_connections=4, pool_maxsize=16))
                    _SEG_SESSION.mount('http://', HTTPAdapter(pool_connections=4, pool_maxsize=16))
                except Exception:
                    pass
            r = _SEG_SESSION.get(url, headers=self._headers(), timeout=20)
            return r.content if r.status_code == 200 else b''
        code, content = self._fetch_bytes(url, timeout=20)
        return content if code == 200 else b''

    def _seg_prefetch(self, idx):
        # 并发预取后面4片，播放器顺序取片时直接命中缓存
        with _SEG_LOCK:
            todo = []
            for j in range(max(idx + 1, 1), idx + 5):
                if 0 <= j < len(_SEG_LIST):
                    u = _SEG_LIST[j]
                    if u not in _SEG_CACHE and u not in _SEG_INFLIGHT:
                        _SEG_INFLIGHT.add(u)
                        todo.append(u)
        def work(u):
            try:
                data = self._seg_fetch(u)
                if data:
                    with _SEG_LOCK:
                        _SEG_CACHE[u] = data
                        while len(_SEG_CACHE) > 64:
                            _SEG_CACHE.pop(next(iter(_SEG_CACHE)), None)
            except Exception:
                pass
            finally:
                with _SEG_LOCK:
                    _SEG_INFLIGHT.discard(u)
        for u in todo:
            _threading.Thread(target=work, args=(u,), daemon=True).start()

    def _proxy_seg(self, url, idx):
        try:
            idx = int(idx)
        except Exception:
            idx = -1
        with _SEG_LOCK:
            data = _SEG_CACHE.pop(url, None)
        if not data:
            data = self._seg_fetch(url)
        if not data:
            return [404, 'text/plain', b'not found']
        if idx >= 0:
            self._seg_prefetch(idx)
        return [200, 'video/mp2t', data]

    def _proxy_key(self, key_url, secret_url):
        code, key_bytes = self._fetch_bytes(key_url)
        if code != 200 or len(key_bytes) < 16:
            # 前端新版把 .key 换成 .keyv<kversion> 再试一次
            alt = key_url.replace('.key', '.keyv')
            code, key_bytes = self._fetch_bytes(alt)
        if len(key_bytes) < 16:
            return [404, 'text/plain', b'not found']
        if secret_url:
            _c, sec_content = self._fetch_bytes(secret_url)
            sec = base64.b64decode(sec_content.decode('utf-8', 'ignore').strip())
            if len(sec) >= 16:
                real = bytes(a ^ b for a, b in zip(key_bytes[:16], sec[:16]))
                return [200, 'application/octet-stream', real]
        return [200, 'application/octet-stream', key_bytes[:16]]
