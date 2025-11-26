"""
中国农药信息网爬虫配置文件
"""
from pathlib import Path

# * 基础URL配置
BASE_URL = "http://www.chinapesticide.org.cn"
DATA_CENTER_URL = f"{BASE_URL}/zwb/dataCenter"

# * API接口配置
# TODO: 需要通过浏览器抓包确认实际接口地址
# 以下为常见接口模式，实际使用时需替换
API_ENDPOINTS = {
    "农药登记": f"{BASE_URL}/zwb/dataCenter/xkData/query",
    "生产企业": f"{BASE_URL}/zwb/dataCenter/qyData/query",
    "试验单位": f"{BASE_URL}/zwb/dataCenter/syData/query",
    "标签查询": f"{BASE_URL}/zwb/dataCenter/bqData/query",
}

# * 请求头配置
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate",
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "X-Requested-With": "XMLHttpRequest",
    "Origin": BASE_URL,
    "Referer": DATA_CENTER_URL,
    "Connection": "keep-alive",
}

# * 爬取配置
PAGE_SIZE = 20           # 每页数据条数
REQUEST_DELAY = 2.0      # 请求间隔基础值(秒)
RANDOM_DELAY = 1.0       # 随机延时范围(秒)
MAX_RETRIES = 3          # 最大重试次数
RETRY_DELAY = 5.0        # 重试间隔(秒)
REQUEST_TIMEOUT = 30     # 请求超时(秒)

# * 代理配置
USE_PROXY = False        # 是否启用代理
PROXY_POOL = [
    # 在此添加代理IP，格式: "http://ip:port" 或 "http://user:pass@ip:port"
    # "http://127.0.0.1:7890",
]

# * 路径配置
PROJECT_ROOT = Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data"
LOG_DIR = PROJECT_ROOT / "logs"

# 确保目录存在
DATA_DIR.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)

# * 日志配置
LOG_LEVEL = "INFO"
LOG_FORMAT = "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {message}"
LOG_FILE = LOG_DIR / "crawler_{time:YYYY-MM-DD}.log"

# * Selenium配置
SELENIUM_HEADLESS = True       # 是否无头模式
SELENIUM_IMPLICIT_WAIT = 10    # 隐式等待时间(秒)
SELENIUM_PAGE_LOAD_TIMEOUT = 30  # 页面加载超时(秒)

# * 验证码配置
CAPTCHA_SAVE_DIR = DATA_DIR / "captcha"
CAPTCHA_SAVE_DIR.mkdir(exist_ok=True)
