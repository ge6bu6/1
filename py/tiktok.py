#!/usr/bin/python
# coding=utf-8
import json
import sys
from requests import Session

sys.path.append('..')
from base.spider import Spider

class Spider(Spider):
    def init(self, extend=""):
        self.host = "https://leakgallery.com"
        self.api_host = "https://api.leakgallery.com/tiktok/"
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Referer': 'https://leakgallery.com/',
            'Origin': 'https://leakgallery.com',
        }
        self.session = Session()
        self.session.headers.update(self.headers)

    def getName(self):
        return "LeakGallery"

    def homeContent(self, filter):
        result = {}
        # 分类列表（根据JSON数据中可能存在的分类信息调整）
        cateManual = {
            "全部": "all",
            "热门": "hot",
            "最新": "new",
        }
        result['class'] = [{'type_name': k, 'type_id': v} for k, v in cateManual.items()]
        
        # 筛选条件
        filters = {}
        filters["all"] = [
            {
                "key": "sort",
                "name": "排序",
                "value": [
                    {"n": "最新", "v": "new"},
                    {"n": "热门", "v": "hot"},
                ]
            }
        ]
        
        result['filters'] = filters
        return result

    def categoryContent(self, tid, pg, filter, extend):
        result = {}
        
        # 构建API参数
        params = {
            "page": pg if pg else 1,
            "sort": "new",  # 默认排序
        }
        
        # 处理筛选条件
        if extend and extend.get('sort'):
            params['sort'] = extend['sort']
        
        try:
            url = self.api_host
            response = self.session.get(url, params=params, timeout=10)
            data = response.json()
            
            vlist = []
            # 每页数量
            limit = 100
            
            for item in data:
                # 基本信息
                video_id = item.get('id')
                if not video_id:
                    continue
                
                # 视频标题（使用username）
                username = item.get('profile', {}).get('username', 'Unknown')
                
                # 播放地址
                file_path = item.get('file_path', '')
                if not file_path:
                    continue
                
                # 视频完整地址
                video_url = f"https://cdn.leakgallery.com/{file_path}"
                
                # 封面图片
                profile_pic = item.get('profile', {}).get('profile_pic', '')
                thumbnail_path = item.get('thumbnail_path', '')
                
                # 优先使用thumbnail_path，其次使用profile_pic
                if thumbnail_path:
                    pic = f"https://cdn.leakgallery.com/{thumbnail_path}"
                elif profile_pic:
                    pic = profile_pic
                else:
                    pic = ""
                
                # 热度信息
                views_count = item.get('views_count', 0)
                likes_count = item.get('likes_count', 0)
                dislikes_count = item.get('dislikes_count', 0)
                
                remarks = f"👁️{views_count} 👍{likes_count} 👎{dislikes_count}"
                
                # 添加时间
                added = item.get('added', '')
                if added:
                    remarks += f" 📅{added}"
                
                # 视频ID格式：视频ID|文件路径|用户名
                vid = f"{video_id}|{file_path}|{username}"
                
                vlist.append({
                    'vod_id': vid,
                    'vod_name': username,
                    'vod_pic': pic,
                    'vod_remarks': remarks,
                })
            
            result['list'] = vlist
            result['page'] = int(pg) if pg else 1
            result['total'] = 1000  # API没有返回总数，给一个默认值
            result['limit'] = limit
            
        except Exception as e:
            print(f"获取分类内容失败: {e}")
            result['list'] = []
            result['page'] = 1
            result['total'] = 0
            result['limit'] = 20
            
        return result

    def detailContent(self, ids):
        vid = ids[0]
        parts = vid.split('|')
        if len(parts) < 3: 
            return {'list': []}
            
        video_id, file_path, username = parts[0], parts[1], parts[2]
        
        vod = {
            'vod_id': vid,
            'vod_name': f"{username} 的视频",
            'vod_pic': '',
            'vod_content': '',
            'vod_play_from': 'LeakGallery',
            'vod_play_url': ''
        }
        
        try:
            # 构建完整的视频地址
            if file_path:
                # 高清地址
                hd_url = f"https://cdn.leakgallery.com/{file_path}"
                
                # 尝试寻找不同质量的版本
                # 假设可能有不同后缀的版本
                if file_path.endswith('.mp4'):
                    base_name = file_path[:-4]
                    
                    # 尝试几种可能的格式
                    play_urls = []
                    play_urls.append(f"高清原画${hd_url}")
                    
                    # 尝试其他可能的格式
                    quality_options = [
                        ("标清", f"{base_name}_480p.mp4"),
                        ("流畅", f"{base_name}_360p.mp4"),
                        ("低清", f"{base_name}_240p.mp4")
                    ]
                    
                    for quality_name, quality_path in quality_options:
                        quality_url = f"https://cdn.leakgallery.com/{quality_path}"
                        play_urls.append(f"{quality_name}${quality_url}")
                    
                    vod['vod_play_url'] = "#".join(play_urls)
                else:
                    vod['vod_play_url'] = f"原始格式${hd_url}"
                
                # 尝试获取封面图片
                # 假设封面图片路径与视频路径有关
                if '_watermark_' in file_path:
                    # 尝试构造封面路径
                    thumb_path = file_path.replace('_watermark_', '_thumbnail_').replace('.mp4', '_580px.webp')
                    vod['vod_pic'] = f"https://cdn.leakgallery.com/{thumb_path}"
                elif 'compressed_watermark_' in file_path:
                    thumb_path = file_path.replace('compressed_watermark_', 'compressed_thumbnail_').replace('.mp4', '_580px.webp')
                    vod['vod_pic'] = f"https://cdn.leakgallery.com/{thumb_path}"
            
            # 如果没有播放地址，返回离线
            if not vod.get('vod_play_url'):
                vod['vod_play_url'] = "离线$http://0.0.0.0/off.mp4"
                
        except Exception as e:
            print(f"获取详情失败: {e}")
            vod['vod_play_url'] = "异常$http://0.0.0.0/error.mp4"
            
        return {'list': [vod]}

    def playerContent(self, flag, id, vipFlags):
        # 直接播放视频地址
        return {
            'parse': 0,  # 0表示直接播放，1表示需要解析
            'url': id,
            'header': self.headers,
            'content-type': 'video/mp4'  # 指定MP4格式
        }