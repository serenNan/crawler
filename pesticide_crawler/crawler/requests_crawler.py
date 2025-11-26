"""
基于requests的爬虫实现
"""
import requests
from typing import Dict, Optional
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from loguru import logger

from .base import BaseCrawler
from utils.proxy import ProxyPool


class RequestsCrawler(BaseCrawler):
    """基于requests库的爬虫"""

    def __init__(
        self,
        headers: Dict[str, str],
        delay: float = 2.0,
        random_delay: float = 1.0,
        max_retries: int = 3,
        timeout: int = 30,
        proxy_pool: ProxyPool = None,
        use_session: bool = True,
    ):
        """
        初始化爬虫

        Args:
            headers: 请求头
            delay: 请求间隔
            random_delay: 随机延时范围
            max_retries: 最大重试次数
            timeout: 请求超时时间
            proxy_pool: 代理池
            use_session: 是否使用session保持连接
        """
        super().__init__(headers, delay, random_delay, max_retries, proxy_pool)

        self.timeout = timeout

        if use_session:
            self.session = requests.Session()
            self.session.headers.update(headers)
        else:
            self.session = None

    def _make_request(
        self,
        url: str,
        method: str = "POST",
        data: Dict = None,
        json_data: Dict = None,
    ) -> Optional[requests.Response]:
        """
        发送HTTP请求

        Args:
            url: 请求URL
            method: 请求方法
            data: form数据
            json_data: JSON数据

        Returns:
            响应对象
        """
        self._request_count += 1

        # 获取代理
        proxies = None
        current_proxy = None
        if self.proxy_pool and self.proxy_pool.available_count > 0:
            proxies = self.proxy_pool.get_proxy_dict()
            current_proxy = self.proxy_pool._current_proxy

        try:
            requester = self.session if self.session else requests

            if method.upper() == "POST":
                response = requester.post(
                    url,
                    data=data,
                    json=json_data,
                    headers=None if self.session else self.headers,
                    proxies=proxies,
                    timeout=self.timeout,
                )
            else:
                response = requester.get(
                    url,
                    params=data,
                    headers=None if self.session else self.headers,
                    proxies=proxies,
                    timeout=self.timeout,
                )

            response.raise_for_status()
            self._success_count += 1
            return response

        except requests.exceptions.RequestException as e:
            self._fail_count += 1
            logger.error(f"请求失败: {e}")

            # 如果使用代理且失败，标记代理
            if current_proxy and self.proxy_pool:
                self.proxy_pool.mark_failed(current_proxy)

            return None

    def fetch_page(
        self,
        url: str,
        page: int,
        page_size: int,
        extra_params: Dict = None,
    ) -> Optional[Dict]:
        """
        获取单页数据

        Args:
            url: API地址
            page: 页码
            page_size: 每页条数
            extra_params: 额外参数

        Returns:
            JSON响应数据
        """
        params = {
            "page": page,
            "pageSize": page_size,
            # 常见的其他分页参数名
            # "current": page,
            # "size": page_size,
            # "pageNum": page,
            # "limit": page_size,
        }

        if extra_params:
            params.update(extra_params)

        # 带重试的请求
        for attempt in range(1, self.max_retries + 1):
            response = self._make_request(url, method="POST", data=params)

            if response:
                try:
                    return response.json()
                except ValueError as e:
                    logger.error(f"JSON解析失败: {e}")
                    logger.debug(f"响应内容: {response.text[:500]}")

            if attempt < self.max_retries:
                logger.warning(f"第 {attempt} 次尝试失败，重试中...")
                self.wait()

        return None

    def fetch_page_get(
        self,
        url: str,
        page: int,
        page_size: int,
        extra_params: Dict = None,
    ) -> Optional[Dict]:
        """
        使用GET方法获取单页数据

        Args:
            url: API地址
            page: 页码
            page_size: 每页条数
            extra_params: 额外参数

        Returns:
            JSON响应数据
        """
        params = {
            "page": page,
            "pageSize": page_size,
        }

        if extra_params:
            params.update(extra_params)

        for attempt in range(1, self.max_retries + 1):
            response = self._make_request(url, method="GET", data=params)

            if response:
                try:
                    return response.json()
                except ValueError as e:
                    logger.error(f"JSON解析失败: {e}")

            if attempt < self.max_retries:
                logger.warning(f"第 {attempt} 次尝试失败，重试中...")
                self.wait()

        return None

    def fetch_html(self, url: str) -> Optional[str]:
        """
        获取HTML页面内容

        Args:
            url: 页面URL

        Returns:
            HTML内容
        """
        response = self._make_request(url, method="GET")
        if response:
            return response.text
        return None

    def update_headers(self, new_headers: Dict[str, str]) -> None:
        """更新请求头"""
        self.headers.update(new_headers)
        if self.session:
            self.session.headers.update(new_headers)

    def update_cookies(self, cookies: Dict[str, str]) -> None:
        """更新Cookies"""
        if self.session:
            self.session.cookies.update(cookies)

    def close(self) -> None:
        """关闭session"""
        if self.session:
            self.session.close()
            logger.debug("Session已关闭")


class PesticideCrawler(RequestsCrawler):
    """
    中国农药信息网专用爬虫
    针对网站特定结构进行优化
    """

    def _extract_data(self, response: Dict) -> list:
        """
        从响应中提取数据
        根据实际响应结构调整
        """
        # TODO: 根据实际抓包结果调整数据提取逻辑
        if "data" in response:
            data = response["data"]
            if isinstance(data, dict) and "records" in data:
                return data["records"]
            if isinstance(data, list):
                return data

        # 尝试其他常见结构
        for key in ["list", "records", "rows", "items"]:
            if key in response and isinstance(response[key], list):
                return response[key]

        return []

    def _extract_total(self, response: Dict) -> Optional[int]:
        """从响应中提取总数"""
        # TODO: 根据实际抓包结果调整
        if "data" in response and isinstance(response["data"], dict):
            data = response["data"]
            for key in ["total", "totalCount", "count"]:
                if key in data:
                    try:
                        return int(data[key])
                    except (ValueError, TypeError):
                        pass

        for key in ["total", "totalCount", "count"]:
            if key in response:
                try:
                    return int(response[key])
                except (ValueError, TypeError):
                    pass

        return None
