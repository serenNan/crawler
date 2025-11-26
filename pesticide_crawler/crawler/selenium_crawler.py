"""
基于Selenium的爬虫实现
用于处理复杂的反爬机制和动态渲染页面
"""
import time
import json
from typing import Dict, List, Optional

from loguru import logger

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import (
        TimeoutException,
        NoSuchElementException,
        WebDriverException,
    )
    from webdriver_manager.chrome import ChromeDriverManager
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False
    logger.warning("Selenium未安装，备用爬虫不可用")

from .base import BaseCrawler
from utils.proxy import ProxyPool
from utils.captcha import CaptchaSolver


class SeleniumCrawler(BaseCrawler):
    """基于Selenium的爬虫"""

    def __init__(
        self,
        headers: Dict[str, str],
        delay: float = 2.0,
        random_delay: float = 1.0,
        max_retries: int = 3,
        proxy_pool: ProxyPool = None,
        headless: bool = True,
        implicit_wait: int = 10,
        page_load_timeout: int = 30,
        captcha_solver: CaptchaSolver = None,
    ):
        """
        初始化Selenium爬虫

        Args:
            headers: 请求头（用于设置User-Agent等）
            delay: 请求间隔
            random_delay: 随机延时范围
            max_retries: 最大重试次数
            proxy_pool: 代理池
            headless: 是否无头模式
            implicit_wait: 隐式等待时间
            page_load_timeout: 页面加载超时
            captcha_solver: 验证码识别器
        """
        super().__init__(headers, delay, random_delay, max_retries, proxy_pool)

        if not SELENIUM_AVAILABLE:
            raise ImportError("Selenium未安装，请执行: pip install selenium webdriver-manager")

        self.headless = headless
        self.implicit_wait = implicit_wait
        self.page_load_timeout = page_load_timeout
        self.captcha_solver = captcha_solver

        self.driver = None
        self._init_driver()

    def _init_driver(self) -> None:
        """初始化WebDriver"""
        chrome_options = Options()

        if self.headless:
            chrome_options.add_argument("--headless")

        # 基础配置
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--window-size=1920,1080")

        # 设置User-Agent
        user_agent = self.headers.get("User-Agent")
        if user_agent:
            chrome_options.add_argument(f"--user-agent={user_agent}")

        # 禁用自动化检测特征
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option("useAutomationExtension", False)

        # 设置代理
        if self.proxy_pool and self.proxy_pool.available_count > 0:
            proxy = self.proxy_pool.get_proxy()
            if proxy:
                # 移除协议前缀
                proxy_addr = proxy.replace("http://", "").replace("https://", "")
                chrome_options.add_argument(f"--proxy-server={proxy_addr}")
                logger.info(f"使用代理: {proxy}")

        try:
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
            self.driver.implicitly_wait(self.implicit_wait)
            self.driver.set_page_load_timeout(self.page_load_timeout)

            # 执行JS去除webdriver标识
            self.driver.execute_cdp_cmd(
                "Page.addScriptToEvaluateOnNewDocument",
                {
                    "source": """
                        Object.defineProperty(navigator, 'webdriver', {
                            get: () => undefined
                        })
                    """
                },
            )

            logger.info("WebDriver初始化成功")
        except Exception as e:
            logger.error(f"WebDriver初始化失败: {e}")
            raise

    def fetch_page(
        self,
        url: str,
        page: int,
        page_size: int,
        extra_params: Dict = None,
    ) -> Optional[Dict]:
        """
        获取单页数据

        Selenium方式通常需要：
        1. 访问页面
        2. 等待数据加载
        3. 解析页面内容或拦截XHR

        Args:
            url: 页面URL（非API）
            page: 页码
            page_size: 每页条数
            extra_params: 额外参数

        Returns:
            解析后的数据
        """
        self._request_count += 1

        try:
            # 访问页面
            self.driver.get(url)

            # 等待页面加载
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )

            # 检查是否有验证码
            if self._check_captcha():
                if not self._handle_captcha():
                    logger.error("验证码处理失败")
                    return None

            # 处理分页
            if page > 1:
                self._go_to_page(page)

            # 等待数据加载
            time.sleep(2)

            # 提取数据
            data = self._extract_page_data()

            self._success_count += 1
            return {"data": data, "page": page}

        except TimeoutException:
            logger.error(f"页面加载超时: {url}")
            self._fail_count += 1
            return None
        except Exception as e:
            logger.error(f"页面爬取失败: {e}")
            self._fail_count += 1
            return None

    def _check_captcha(self) -> bool:
        """检查是否存在验证码"""
        # TODO: 根据实际网站调整验证码检测逻辑
        captcha_selectors = [
            "img.captcha",
            "img[alt*='验证码']",
            "#captchaImage",
            ".verify-code",
        ]

        for selector in captcha_selectors:
            try:
                element = self.driver.find_element(By.CSS_SELECTOR, selector)
                if element.is_displayed():
                    logger.warning("检测到验证码")
                    return True
            except NoSuchElementException:
                continue

        return False

    def _handle_captcha(self) -> bool:
        """处理验证码"""
        if not self.captcha_solver or not self.captcha_solver.is_available:
            logger.error("验证码识别器不可用")
            return False

        try:
            # 查找验证码图片
            captcha_img = self.driver.find_element(By.CSS_SELECTOR, "img.captcha, img[alt*='验证码']")
            captcha_input = self.driver.find_element(By.CSS_SELECTOR, "input[name*='captcha'], input[placeholder*='验证码']")

            # 获取验证码图片
            img_src = captcha_img.get_attribute("src")

            if img_src.startswith("data:image"):
                # Base64编码的图片
                base64_data = img_src.split(",")[1]
                captcha_text = self.captcha_solver.solve_from_base64(base64_data)
            else:
                # 下载图片
                captcha_img.screenshot("temp_captcha.png")
                captcha_text = self.captcha_solver.solve_from_file("temp_captcha.png")

            if captcha_text:
                captcha_input.clear()
                captcha_input.send_keys(captcha_text)
                logger.info(f"验证码已填入: {captcha_text}")
                return True

        except Exception as e:
            logger.error(f"验证码处理失败: {e}")

        return False

    def _go_to_page(self, page: int) -> None:
        """
        跳转到指定页码

        Args:
            page: 目标页码
        """
        # TODO: 根据实际网站调整分页逻辑
        try:
            # 方式1: 点击分页按钮
            page_input = self.driver.find_element(By.CSS_SELECTOR, "input.page-input, input[type='number']")
            page_input.clear()
            page_input.send_keys(str(page))

            go_button = self.driver.find_element(By.CSS_SELECTOR, "button.page-go, button:contains('跳转')")
            go_button.click()

            time.sleep(2)
            logger.debug(f"已跳转到第 {page} 页")

        except NoSuchElementException:
            # 方式2: 通过URL参数
            current_url = self.driver.current_url
            if "page=" in current_url:
                new_url = current_url.replace(f"page={page-1}", f"page={page}")
            else:
                separator = "&" if "?" in current_url else "?"
                new_url = f"{current_url}{separator}page={page}"

            self.driver.get(new_url)
            time.sleep(2)

    def _extract_page_data(self) -> List[Dict]:
        """
        从页面提取数据

        Returns:
            数据列表
        """
        data = []

        # TODO: 根据实际网站调整数据提取逻辑
        try:
            # 方式1: 从表格提取
            table = self.driver.find_element(By.CSS_SELECTOR, "table.data-table, table.el-table__body")
            rows = table.find_elements(By.TAG_NAME, "tr")

            # 获取表头
            headers = []
            header_row = self.driver.find_element(By.CSS_SELECTOR, "thead tr, tr.header")
            header_cells = header_row.find_elements(By.TAG_NAME, "th")
            headers = [cell.text.strip() for cell in header_cells]

            # 提取数据行
            for row in rows[1:]:  # 跳过表头
                cells = row.find_elements(By.TAG_NAME, "td")
                if len(cells) == len(headers):
                    row_data = {headers[i]: cells[i].text.strip() for i in range(len(headers))}
                    data.append(row_data)

        except NoSuchElementException:
            logger.warning("未找到数据表格，尝试其他方式")

            # 方式2: 从JavaScript变量提取
            try:
                script_data = self.driver.execute_script("return window.__INITIAL_DATA__ || window.pageData || null")
                if script_data:
                    data = script_data if isinstance(script_data, list) else [script_data]
            except Exception:
                pass

        logger.debug(f"提取到 {len(data)} 条数据")
        return data

    def execute_script(self, script: str) -> any:
        """执行JavaScript脚本"""
        return self.driver.execute_script(script)

    def get_cookies(self) -> Dict[str, str]:
        """获取当前cookies"""
        cookies = {}
        for cookie in self.driver.get_cookies():
            cookies[cookie["name"]] = cookie["value"]
        return cookies

    def set_cookies(self, cookies: Dict[str, str]) -> None:
        """设置cookies"""
        for name, value in cookies.items():
            self.driver.add_cookie({"name": name, "value": value})

    def screenshot(self, filename: str) -> None:
        """保存截图"""
        self.driver.save_screenshot(filename)
        logger.debug(f"截图已保存: {filename}")

    def close(self) -> None:
        """关闭浏览器"""
        if self.driver:
            self.driver.quit()
            self.driver = None
            logger.debug("WebDriver已关闭")
