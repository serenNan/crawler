"""
数据存储模块
"""
import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional

from loguru import logger


class ExcelStorage:
    """Excel数据存储器"""

    def __init__(self, output_dir: Path):
        """
        初始化存储器

        Args:
            output_dir: 输出目录
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def save(self, data: List[Dict], filename: str = None,
             sheet_name: str = "Sheet1") -> Optional[Path]:
        """
        保存数据到Excel

        Args:
            data: 数据列表，每个元素是一个字典
            filename: 文件名（不含扩展名），默认使用时间戳
            sheet_name: 工作表名称

        Returns:
            保存的文件路径
        """
        if not data:
            logger.warning("数据为空，跳过保存")
            return None

        if not filename:
            filename = f"data_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        file_path = self.output_dir / f"{filename}.xlsx"

        try:
            df = pd.DataFrame(data)
            df.to_excel(file_path, index=False, sheet_name=sheet_name, engine="openpyxl")
            logger.info(f"数据已保存: {file_path} ({len(data)} 条记录)")
            return file_path
        except Exception as e:
            logger.error(f"保存Excel失败: {e}")
            return None

    def save_multiple_sheets(self, data_dict: Dict[str, List[Dict]],
                             filename: str = None) -> Optional[Path]:
        """
        保存多个数据集到同一个Excel的不同工作表

        Args:
            data_dict: {工作表名: 数据列表}
            filename: 文件名

        Returns:
            保存的文件路径
        """
        if not data_dict:
            logger.warning("数据为空，跳过保存")
            return None

        if not filename:
            filename = f"data_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        file_path = self.output_dir / f"{filename}.xlsx"

        try:
            with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
                for sheet_name, data in data_dict.items():
                    if data:
                        df = pd.DataFrame(data)
                        df.to_excel(writer, index=False, sheet_name=sheet_name)
                        logger.debug(f"工作表 '{sheet_name}' 已写入 {len(data)} 条记录")

            logger.info(f"多工作表Excel已保存: {file_path}")
            return file_path
        except Exception as e:
            logger.error(f"保存多工作表Excel失败: {e}")
            return None

    def append(self, data: List[Dict], filename: str,
               sheet_name: str = "Sheet1") -> Optional[Path]:
        """
        追加数据到现有Excel文件

        Args:
            data: 要追加的数据
            filename: 文件名
            sheet_name: 工作表名称

        Returns:
            文件路径
        """
        if not data:
            return None

        file_path = self.output_dir / f"{filename}.xlsx"

        try:
            if file_path.exists():
                # 读取现有数据
                existing_df = pd.read_excel(file_path, sheet_name=sheet_name)
                new_df = pd.DataFrame(data)
                combined_df = pd.concat([existing_df, new_df], ignore_index=True)
            else:
                combined_df = pd.DataFrame(data)

            combined_df.to_excel(file_path, index=False, sheet_name=sheet_name, engine="openpyxl")
            logger.info(f"数据已追加: {file_path} (新增 {len(data)} 条)")
            return file_path
        except Exception as e:
            logger.error(f"追加数据失败: {e}")
            return None

    def save_batch(self, data: List[Dict], base_filename: str,
                   batch_size: int = 10000) -> List[Path]:
        """
        分批保存大数据集

        Args:
            data: 数据列表
            base_filename: 基础文件名
            batch_size: 每批数据量

        Returns:
            保存的文件路径列表
        """
        if not data:
            return []

        saved_files = []
        total_batches = (len(data) + batch_size - 1) // batch_size

        for i in range(0, len(data), batch_size):
            batch_num = i // batch_size + 1
            batch_data = data[i:i + batch_size]
            filename = f"{base_filename}_part{batch_num:03d}"

            file_path = self.save(batch_data, filename)
            if file_path:
                saved_files.append(file_path)
                logger.info(f"批次 {batch_num}/{total_batches} 已保存")

        return saved_files


class IncrementalSaver:
    """
    增量保存器
    用于边爬取边保存，防止中断丢失数据
    """

    def __init__(self, output_dir: Path, base_filename: str, save_interval: int = 100):
        """
        初始化增量保存器

        Args:
            output_dir: 输出目录
            base_filename: 基础文件名
            save_interval: 每多少条数据保存一次
        """
        self.storage = ExcelStorage(output_dir)
        self.base_filename = base_filename
        self.save_interval = save_interval
        self._buffer: List[Dict] = []
        self._total_saved = 0
        self._batch_num = 0

    def add(self, item: Dict) -> None:
        """添加单条数据"""
        self._buffer.append(item)

        if len(self._buffer) >= self.save_interval:
            self.flush()

    def add_batch(self, items: List[Dict]) -> None:
        """添加批量数据"""
        self._buffer.extend(items)

        if len(self._buffer) >= self.save_interval:
            self.flush()

    def flush(self) -> Optional[Path]:
        """将缓冲区数据保存到文件"""
        if not self._buffer:
            return None

        self._batch_num += 1
        filename = f"{self.base_filename}_batch{self._batch_num:03d}"
        file_path = self.storage.save(self._buffer, filename)

        if file_path:
            self._total_saved += len(self._buffer)
            logger.info(f"增量保存: 批次{self._batch_num}, 累计{self._total_saved}条")

        self._buffer.clear()
        return file_path

    def finalize(self) -> Optional[Path]:
        """完成保存，处理剩余数据"""
        return self.flush()

    @property
    def total_saved(self) -> int:
        """已保存的数据总数"""
        return self._total_saved

    @property
    def buffer_size(self) -> int:
        """当前缓冲区大小"""
        return len(self._buffer)
