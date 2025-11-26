"""
验证码处理模块
"""
import base64
from pathlib import Path
from typing import Optional
from datetime import datetime

from loguru import logger

try:
    import ddddocr
    DDDDOCR_AVAILABLE = True
except ImportError:
    DDDDOCR_AVAILABLE = False
    logger.warning("ddddocr未安装，验证码OCR功能不可用")


class CaptchaSolver:
    """验证码识别器"""

    def __init__(self, save_dir: Path = None):
        """
        初始化验证码识别器

        Args:
            save_dir: 验证码图片保存目录
        """
        self.save_dir = save_dir
        self._ocr = None

        if DDDDOCR_AVAILABLE:
            try:
                self._ocr = ddddocr.DdddOcr(show_ad=False)
                logger.info("ddddocr初始化成功")
            except Exception as e:
                logger.error(f"ddddocr初始化失败: {e}")

    def solve_from_bytes(self, image_bytes: bytes) -> Optional[str]:
        """
        从图片字节识别验证码

        Args:
            image_bytes: 图片字节数据

        Returns:
            识别结果，失败返回None
        """
        if not self._ocr:
            logger.error("OCR引擎未初始化")
            return None

        try:
            result = self._ocr.classification(image_bytes)
            logger.debug(f"验证码识别结果: {result}")
            return result
        except Exception as e:
            logger.error(f"验证码识别失败: {e}")
            return None

    def solve_from_base64(self, base64_str: str) -> Optional[str]:
        """
        从Base64字符串识别验证码

        Args:
            base64_str: Base64编码的图片数据

        Returns:
            识别结果
        """
        try:
            # 移除可能的data URI前缀
            if "," in base64_str:
                base64_str = base64_str.split(",")[1]

            image_bytes = base64.b64decode(base64_str)
            return self.solve_from_bytes(image_bytes)
        except Exception as e:
            logger.error(f"Base64解码失败: {e}")
            return None

    def solve_from_file(self, file_path: str | Path) -> Optional[str]:
        """
        从文件识别验证码

        Args:
            file_path: 图片文件路径

        Returns:
            识别结果
        """
        try:
            with open(file_path, "rb") as f:
                return self.solve_from_bytes(f.read())
        except Exception as e:
            logger.error(f"读取验证码文件失败: {e}")
            return None

    def save_captcha(self, image_bytes: bytes, prefix: str = "captcha") -> Optional[Path]:
        """
        保存验证码图片

        Args:
            image_bytes: 图片字节数据
            prefix: 文件名前缀

        Returns:
            保存的文件路径
        """
        if not self.save_dir:
            return None

        try:
            self.save_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            filename = f"{prefix}_{timestamp}.png"
            file_path = self.save_dir / filename

            with open(file_path, "wb") as f:
                f.write(image_bytes)

            logger.debug(f"验证码已保存: {file_path}")
            return file_path
        except Exception as e:
            logger.error(f"保存验证码失败: {e}")
            return None

    def solve_and_save(self, image_bytes: bytes, prefix: str = "captcha") -> tuple[Optional[str], Optional[Path]]:
        """
        识别并保存验证码

        Args:
            image_bytes: 图片字节数据
            prefix: 文件名前缀

        Returns:
            (识别结果, 保存路径)
        """
        result = self.solve_from_bytes(image_bytes)
        saved_path = self.save_captcha(image_bytes, prefix)
        return result, saved_path

    @property
    def is_available(self) -> bool:
        """OCR是否可用"""
        return self._ocr is not None


class ManualCaptchaSolver:
    """
    手动验证码输入
    用于复杂验证码无法自动识别的情况
    """

    @staticmethod
    def solve(prompt: str = "请输入验证码: ") -> str:
        """
        手动输入验证码

        Args:
            prompt: 提示信息

        Returns:
            用户输入的验证码
        """
        return input(prompt).strip()

    @staticmethod
    def solve_with_image(image_path: Path, prompt: str = "请查看图片并输入验证码: ") -> str:
        """
        显示图片路径并手动输入验证码

        Args:
            image_path: 验证码图片路径
            prompt: 提示信息

        Returns:
            用户输入的验证码
        """
        print(f"验证码图片位置: {image_path}")
        return input(prompt).strip()
