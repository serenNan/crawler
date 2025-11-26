"""
代理IP池管理模块
"""
import random
import requests
from typing import Optional, List
from loguru import logger


class ProxyPool:
    """代理IP池管理器"""

    def __init__(self, proxies: List[str] = None):
        """
        初始化代理池

        Args:
            proxies: 代理列表，格式: ["http://ip:port", ...]
        """
        self._proxies = proxies or []
        self._failed_proxies = set()
        self._current_proxy = None

    def add_proxy(self, proxy: str) -> None:
        """添加代理"""
        if proxy not in self._proxies:
            self._proxies.append(proxy)
            logger.debug(f"添加代理: {proxy}")

    def add_proxies(self, proxies: List[str]) -> None:
        """批量添加代理"""
        for proxy in proxies:
            self.add_proxy(proxy)

    def remove_proxy(self, proxy: str) -> None:
        """移除代理"""
        if proxy in self._proxies:
            self._proxies.remove(proxy)
            logger.debug(f"移除代理: {proxy}")

    def mark_failed(self, proxy: str) -> None:
        """标记代理失败"""
        self._failed_proxies.add(proxy)
        logger.warning(f"代理标记为失败: {proxy}")

    def get_proxy(self) -> Optional[str]:
        """获取一个可用代理"""
        available = [p for p in self._proxies if p not in self._failed_proxies]
        if not available:
            # 如果所有代理都失败了，重置失败列表
            if self._failed_proxies:
                logger.info("所有代理已失败，重置失败列表")
                self._failed_proxies.clear()
                available = self._proxies

        if available:
            self._current_proxy = random.choice(available)
            return self._current_proxy
        return None

    def get_proxy_dict(self) -> Optional[dict]:
        """获取requests可用的代理字典"""
        proxy = self.get_proxy()
        if proxy:
            return {"http": proxy, "https": proxy}
        return None

    def validate_proxy(self, proxy: str, test_url: str = "http://httpbin.org/ip",
                       timeout: int = 10) -> bool:
        """
        验证代理是否可用

        Args:
            proxy: 代理地址
            test_url: 测试URL
            timeout: 超时时间

        Returns:
            代理是否可用
        """
        try:
            response = requests.get(
                test_url,
                proxies={"http": proxy, "https": proxy},
                timeout=timeout
            )
            if response.status_code == 200:
                logger.debug(f"代理验证成功: {proxy}")
                return True
        except Exception as e:
            logger.debug(f"代理验证失败: {proxy}, 错误: {e}")
        return False

    def validate_all(self, test_url: str = "http://httpbin.org/ip") -> List[str]:
        """
        验证所有代理，返回可用代理列表

        Args:
            test_url: 测试URL

        Returns:
            可用代理列表
        """
        valid_proxies = []
        for proxy in self._proxies:
            if self.validate_proxy(proxy, test_url):
                valid_proxies.append(proxy)
            else:
                self.mark_failed(proxy)

        logger.info(f"代理验证完成: {len(valid_proxies)}/{len(self._proxies)} 可用")
        return valid_proxies

    @property
    def count(self) -> int:
        """返回代理总数"""
        return len(self._proxies)

    @property
    def available_count(self) -> int:
        """返回可用代理数"""
        return len([p for p in self._proxies if p not in self._failed_proxies])

    def __len__(self) -> int:
        return self.count

    def __bool__(self) -> bool:
        return self.count > 0


class FreeProxyFetcher:
    """
    免费代理获取器
    ! 注意：免费代理质量通常较差，建议使用付费代理服务
    """

    @staticmethod
    def fetch_from_api(api_url: str) -> List[str]:
        """
        从API获取代理列表

        Args:
            api_url: 代理API地址

        Returns:
            代理列表
        """
        try:
            response = requests.get(api_url, timeout=10)
            if response.status_code == 200:
                # 假设返回格式为每行一个IP:PORT
                proxies = []
                for line in response.text.strip().split("\n"):
                    line = line.strip()
                    if line:
                        if not line.startswith("http"):
                            line = f"http://{line}"
                        proxies.append(line)
                return proxies
        except Exception as e:
            logger.error(f"获取代理失败: {e}")
        return []
