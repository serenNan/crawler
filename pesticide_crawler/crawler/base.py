"""
基础爬虫类
"""
import time
import random
from abc import ABC, abstractmethod
from typing import List, Dict, Optional, Any

from loguru import logger

from utils.proxy import ProxyPool
from utils.storage import ExcelStorage, IncrementalSaver


class BaseCrawler(ABC):
    """爬虫基类"""

    def __init__(
        self,
        headers: Dict[str, str],
        delay: float = 2.0,
        random_delay: float = 1.0,
        max_retries: int = 3,
        proxy_pool: ProxyPool = None,
    ):
        """
        初始化爬虫

        Args:
            headers: 请求头
            delay: 请求间隔基础值(秒)
            random_delay: 随机延时范围(秒)
            max_retries: 最大重试次数
            proxy_pool: 代理池
        """
        self.headers = headers
        self.delay = delay
        self.random_delay = random_delay
        self.max_retries = max_retries
        self.proxy_pool = proxy_pool

        # 统计信息
        self._request_count = 0
        self._success_count = 0
        self._fail_count = 0

    @abstractmethod
    def fetch_page(self, url: str, page: int, page_size: int,
                   extra_params: Dict = None) -> Optional[Dict]:
        """
        获取单页数据（子类实现）

        Args:
            url: API地址
            page: 页码
            page_size: 每页条数
            extra_params: 额外参数

        Returns:
            响应数据
        """
        pass

    @abstractmethod
    def close(self) -> None:
        """关闭爬虫，释放资源"""
        pass

    def wait(self) -> None:
        """等待随机时间"""
        wait_time = self.delay + random.uniform(0, self.random_delay)
        logger.debug(f"等待 {wait_time:.2f} 秒")
        time.sleep(wait_time)

    def fetch_all(
        self,
        url: str,
        page_size: int = 20,
        max_pages: int = None,
        start_page: int = 1,
    ) -> List[Dict]:
        """
        爬取所有分页数据

        Args:
            url: API地址
            page_size: 每页条数
            max_pages: 最大页数限制
            start_page: 起始页码

        Returns:
            所有数据列表
        """
        all_data = []
        page = start_page

        while True:
            logger.info(f"正在爬取第 {page} 页...")

            result = self.fetch_page(url, page, page_size)

            if not result:
                logger.warning(f"第 {page} 页获取失败，停止爬取")
                break

            # * 解析数据（根据实际响应结构调整）
            data = self._extract_data(result)
            if not data:
                logger.info(f"第 {page} 页无数据，爬取完成")
                break

            all_data.extend(data)
            logger.info(f"第 {page} 页获取 {len(data)} 条，累计 {len(all_data)} 条")

            # 检查是否还有更多页
            total = self._extract_total(result)
            if total and page * page_size >= total:
                logger.info(f"已到达最后一页，总计 {total} 条")
                break

            if max_pages and page >= max_pages:
                logger.info(f"已达到最大页数限制: {max_pages}")
                break

            page += 1
            self.wait()

        logger.info(f"爬取完成，共 {len(all_data)} 条数据")
        return all_data

    def fetch_with_incremental_save(
        self,
        url: str,
        saver: IncrementalSaver,
        page_size: int = 20,
        max_pages: int = None,
        start_page: int = 1,
    ) -> int:
        """
        爬取数据并增量保存

        Args:
            url: API地址
            saver: 增量保存器
            page_size: 每页条数
            max_pages: 最大页数限制
            start_page: 起始页码

        Returns:
            爬取的数据总数
        """
        page = start_page
        total_fetched = 0

        while True:
            logger.info(f"正在爬取第 {page} 页...")

            result = self.fetch_page(url, page, page_size)

            if not result:
                logger.warning(f"第 {page} 页获取失败，停止爬取")
                break

            data = self._extract_data(result)
            if not data:
                logger.info(f"第 {page} 页无数据，爬取完成")
                break

            # 增量保存
            saver.add_batch(data)
            total_fetched += len(data)
            logger.info(f"第 {page} 页获取 {len(data)} 条，累计 {total_fetched} 条")

            # 检查是否还有更多页
            total = self._extract_total(result)
            if total and page * page_size >= total:
                break

            if max_pages and page >= max_pages:
                break

            page += 1
            self.wait()

        # 保存剩余数据
        saver.finalize()

        logger.info(f"爬取完成，共 {total_fetched} 条数据")
        return total_fetched

    def _extract_data(self, response: Dict) -> List[Dict]:
        """
        从响应中提取数据列表
        子类可重写以适应不同的响应结构

        Args:
            response: API响应

        Returns:
            数据列表
        """
        # 常见的数据字段名
        for key in ["data", "list", "records", "rows", "items", "result"]:
            if key in response and isinstance(response[key], list):
                return response[key]

        # 如果响应本身就是列表
        if isinstance(response, list):
            return response

        return []

    def _extract_total(self, response: Dict) -> Optional[int]:
        """
        从响应中提取总数
        子类可重写以适应不同的响应结构

        Args:
            response: API响应

        Returns:
            总数
        """
        # 常见的总数字段名
        for key in ["total", "count", "totalCount", "totalRecords", "totalNum"]:
            if key in response:
                try:
                    return int(response[key])
                except (ValueError, TypeError):
                    pass
        return None

    @property
    def stats(self) -> Dict[str, int]:
        """返回统计信息"""
        return {
            "requests": self._request_count,
            "success": self._success_count,
            "failed": self._fail_count,
        }

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
