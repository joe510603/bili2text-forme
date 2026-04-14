"""
多平台视频下载抽象层
支持 Bilibili、抖音、小红书
"""
import os
import re
import subprocess
import glob
import time
from abc import ABC, abstractmethod


class VideoDownloader(ABC):
    """视频下载器抽象基类"""
    
    @abstractmethod
    def download(self, url: str) -> str:
        """
        下载视频并返回文件夹名称
        参数:
            url: 视频URL或ID
        返回:
            文件夹名称 (用于后续音频处理)
        """
        pass
    
    @abstractmethod
    def get_platform_name(self) -> str:
        """返回平台名称"""
        pass
    
    def _ensure_folders(self, *folders):
        """确保必要的文件夹存在"""
        for folder in folders:
            if not os.path.exists(folder):
                os.makedirs(folder)


class PlatformDetector:
    """平台检测器"""
    
    PLATFORMS = {
        'bilibili': ['bilibili.com', 'b23.tv'],
        'douyin': ['douyin.com', 'v.douyin.com'],
        'xiaohongshu': ['xiaohongshu.com', 'xhslink.com', 'redbook.com']
    }
    
    @staticmethod
    def detect(url: str) -> str:
        """
        检测URL所属平台
        参数:
            url: 视频URL
        返回:
            平台名称: 'bilibili', 'douyin', 'xiaohongshu'
        """
        url_lower = url.lower()
        for platform, patterns in PlatformDetector.PLATFORMS.items():
            for pattern in patterns:
                if pattern in url_lower:
                    return platform
        raise ValueError(f"无法识别的平台: {url}")


class BilibiliDownloader(VideoDownloader):
    """Bilibili视频下载器"""
    
    def get_platform_name(self) -> str:
        return "bilibili"
    
    def download(self, url: str) -> str:
        # 提取BV号
        bv_number = url
        if not bv_number.startswith("BV"):
            # 尝试从URL中提取BV号
            match = re.search(r'[Bb][Vv][0-9a-zA-Z]{10}', url)
            if match:
                bv_number = match.group(0)
            elif url.isalnum() and len(url) == 10:
                bv_number = "BV" + url.upper()
        
        if not bv_number.startswith("BV"):
            bv_number = "BV" + bv_number
            
        video_url = f"https://www.bilibili.com/video/{bv_number}"
        output_dir = f"bilibili_video/{bv_number}"
        self._ensure_folders(output_dir, "outputs")
        
        print(f"[Bilibili] 使用you-get下载视频: {video_url}")
        
        try:
            result = subprocess.run(
                ["you-get", "-l", "-o", output_dir, video_url],
                capture_output=True,
                text=True
            )
            if result.returncode != 0:
                print(f"[Bilibili] 下载失败: {result.stderr}")
                raise Exception(f"下载失败: {result.stderr}")
            else:
                print(f"[Bilibili] 视频已成功下载到目录: {output_dir}")
                # 清理xml文件
                xml_files = glob.glob(os.path.join(output_dir, "*.xml"))
                for xml_file in xml_files:
                    os.remove(xml_file)
        except Exception as e:
            print(f"[Bilibili] 发生错误: {str(e)}")
            raise
        
        return bv_number


class DouyinDownloader(VideoDownloader):
    """抖音视频下载器"""
    
    def get_platform_name(self) -> str:
        return "douyin"
    
    def download(self, url: str) -> str:
        # 处理短链
        video_url = url
        if 'v.douyin.com' in url:
            video_url = url  # you-get 会自动处理短链跳转
        
        output_dir = f"douyin_video/{int(time.time())}"
        self._ensure_folders(output_dir, "outputs")
        
        print(f"[Douyin] 使用you-get下载视频: {video_url}")
        
        try:
            result = subprocess.run(
                ["you-get", "-l", "-o", output_dir, video_url],
                capture_output=True,
                text=True
            )
            if result.returncode != 0:
                print(f"[Douyin] 下载失败: {result.stderr}")
                raise Exception(f"下载失败: {result.stderr}")
            else:
                print(f"[Douyin] 视频已成功下载到目录: {output_dir}")
        except Exception as e:
            print(f"[Douyin] 发生错误: {str(e)}")
            raise
        
        # 返回时间戳作为文件夹名
        return output_dir.split('/')[-1]


class XiaohongshuDownloader(VideoDownloader):
    """小红书视频下载器 (需要 XHS-Downloader)"""
    
    def get_platform_name(self) -> str:
        return "xiaohongshu"
    
    def download(self, url: str) -> str:
        try:
            from XHS_Downloader import XHS
        except ImportError:
            raise ImportError("请安装 XHS-Downloader: pip install XHS-Downloader")
        
        output_dir = f"xiaohongshu_video/{int(time.time())}"
        self._ensure_folders(output_dir, "outputs")
        
        print(f"[Xiaohongshu] 使用XHS-Downloader下载视频: {url}")
        
        try:
            xhs = XHS(path=output_dir, folder="downloads")
            result = xhs.extract(url, download=True)
            
            if not result:
                raise Exception("下载失败: 未能获取视频信息")
                
            print(f"[Xiaohongshu] 视频已成功下载到目录: {output_dir}")
        except Exception as e:
            print(f"[Xiaohongshu] 发生错误: {str(e)}")
            raise
        
        return str(int(time.time()))


class VideoDownloaderFactory:
    """视频下载器工厂"""
    
    _downloaders = {
        'bilibili': BilibiliDownloader,
        'douyin': DouyinDownloader,
        'xiaohongshu': XiaohongshuDownloader
    }
    
    @classmethod
    def create(cls, platform: str) -> VideoDownloader:
        """创建指定平台的下载器"""
        if platform not in cls._downloaders:
            raise ValueError(f"不支持的平台: {platform}")
        return cls._downloaders[platform]()
    
    @classmethod
    def download(cls, url: str) -> str:
        """自动检测平台并下载"""
        platform = PlatformDetector.detect(url)
        downloader = cls.create(platform)
        print(f"[Factory] 检测到平台: {platform}")
        return downloader.download(url)


# 便捷函数
def download_video(url: str) -> str:
    """
    统一的视频下载入口
    参数:
        url: 视频URL或BV号
    返回:
        文件夹名称
    """
    return VideoDownloaderFactory.download(url)
