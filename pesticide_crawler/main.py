#!/usr/bin/env python3
"""
中国农药信息网数据中心爬虫
主程序入口
"""
import sys
import argparse
from pathlib import Path

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from loguru import logger

from config import (
    API_ENDPOINTS,
    DEFAULT_HEADERS,
    PAGE_SIZE,
    REQUEST_DELAY,
    RANDOM_DELAY,
    MAX_RETRIES,
    REQUEST_TIMEOUT,
    USE_PROXY,
    PROXY_POOL as PROXY_LIST,
    DATA_DIR,
    LOG_DIR,
    LOG_LEVEL,
    LOG_FORMAT,
    LOG_FILE,
    CAPTCHA_SAVE_DIR,
    SELENIUM_HEADLESS,
)
from crawler.requests_crawler import PesticideCrawler
from crawler.selenium_crawler import SeleniumCrawler
from utils.proxy import ProxyPool
from utils.captcha import CaptchaSolver
from utils.storage import ExcelStorage, IncrementalSaver


def setup_logging():
    """配置日志"""
    # 移除默认handler
    logger.remove()

    # 添加控制台输出
    logger.add(
        sys.stderr,
        format=LOG_FORMAT,
        level=LOG_LEVEL,
        colorize=True,
    )

    # 添加文件输出
    logger.add(
        str(LOG_FILE),
        format=LOG_FORMAT,
        level=LOG_LEVEL,
        rotation="10 MB",
        retention="7 days",
        encoding="utf-8",
    )


def create_crawler(use_selenium: bool = False, proxy_pool: ProxyPool = None):
    """
    创建爬虫实例

    Args:
        use_selenium: 是否使用Selenium
        proxy_pool: 代理池

    Returns:
        爬虫实例
    """
    if use_selenium:
        captcha_solver = CaptchaSolver(save_dir=CAPTCHA_SAVE_DIR)
        return SeleniumCrawler(
            headers=DEFAULT_HEADERS,
            delay=REQUEST_DELAY,
            random_delay=RANDOM_DELAY,
            max_retries=MAX_RETRIES,
            proxy_pool=proxy_pool,
            headless=SELENIUM_HEADLESS,
            captcha_solver=captcha_solver,
        )
    else:
        return PesticideCrawler(
            headers=DEFAULT_HEADERS,
            delay=REQUEST_DELAY,
            random_delay=RANDOM_DELAY,
            max_retries=MAX_RETRIES,
            timeout=REQUEST_TIMEOUT,
            proxy_pool=proxy_pool,
        )


def crawl_module(
    crawler,
    module_name: str,
    api_url: str,
    storage: ExcelStorage,
    max_pages: int = None,
    incremental: bool = True,
):
    """
    爬取单个模块数据

    Args:
        crawler: 爬虫实例
        module_name: 模块名称
        api_url: API地址
        storage: 存储器
        max_pages: 最大页数限制
        incremental: 是否增量保存
    """
    logger.info(f"{'='*60}")
    logger.info(f"开始爬取: {module_name}")
    logger.info(f"API: {api_url}")
    logger.info(f"{'='*60}")

    try:
        if incremental:
            # 增量保存模式
            saver = IncrementalSaver(
                output_dir=DATA_DIR,
                base_filename=module_name,
                save_interval=100,
            )
            total = crawler.fetch_with_incremental_save(
                url=api_url,
                saver=saver,
                page_size=PAGE_SIZE,
                max_pages=max_pages,
            )
            logger.info(f"{module_name} 爬取完成，共 {total} 条数据")
        else:
            # 全部加载后一次性保存
            data = crawler.fetch_all(
                url=api_url,
                page_size=PAGE_SIZE,
                max_pages=max_pages,
            )
            if data:
                storage.save(data, module_name)
                logger.info(f"{module_name} 爬取完成，共 {len(data)} 条数据")
            else:
                logger.warning(f"{module_name} 未获取到数据")

    except Exception as e:
        logger.error(f"{module_name} 爬取失败: {e}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="中国农药信息网数据中心爬虫",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "-m", "--module",
        choices=list(API_ENDPOINTS.keys()) + ["all"],
        default="all",
        help="要爬取的模块 (默认: all)",
    )
    parser.add_argument(
        "-p", "--pages",
        type=int,
        default=None,
        help="最大页数限制 (默认: 无限制)",
    )
    parser.add_argument(
        "--selenium",
        action="store_true",
        help="使用Selenium模式 (默认: requests模式)",
    )
    parser.add_argument(
        "--proxy",
        action="store_true",
        help="启用代理 (需要在config.py中配置代理列表)",
    )
    parser.add_argument(
        "--no-incremental",
        action="store_true",
        help="禁用增量保存 (默认: 启用)",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="显示详细日志",
    )

    args = parser.parse_args()

    # 配置日志
    setup_logging()

    if args.verbose:
        logger.remove()
        logger.add(sys.stderr, level="DEBUG", format=LOG_FORMAT, colorize=True)

    logger.info("中国农药信息网数据中心爬虫启动")
    logger.info(f"数据输出目录: {DATA_DIR}")

    # 初始化代理池
    proxy_pool = None
    if args.proxy or USE_PROXY:
        if PROXY_LIST:
            proxy_pool = ProxyPool(PROXY_LIST)
            logger.info(f"代理池已启用，共 {proxy_pool.count} 个代理")
        else:
            logger.warning("代理列表为空，请在config.py中配置PROXY_POOL")

    # 创建存储器
    storage = ExcelStorage(DATA_DIR)

    # 创建爬虫
    with create_crawler(use_selenium=args.selenium, proxy_pool=proxy_pool) as crawler:
        # 确定要爬取的模块
        if args.module == "all":
            modules = API_ENDPOINTS.items()
        else:
            modules = [(args.module, API_ENDPOINTS[args.module])]

        # 开始爬取
        for module_name, api_url in modules:
            crawl_module(
                crawler=crawler,
                module_name=module_name,
                api_url=api_url,
                storage=storage,
                max_pages=args.pages,
                incremental=not args.no_incremental,
            )

    # 输出统计
    logger.info("="*60)
    logger.info("爬取任务完成")
    logger.info(f"数据文件位置: {DATA_DIR}")
    logger.info("="*60)


if __name__ == "__main__":
    main()
