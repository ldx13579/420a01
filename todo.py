#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
命令行待办事项工具 - Todo CLI
支持任务增删改查、优先级排序、标签筛选、关键词搜索
数据用JSON本地存储，彩色表格展示任务信息
"""

import argparse
import json
import os
import sys
import io
import shutil
from datetime import datetime
from enum import Enum


if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
    
    try:
        import subprocess
        subprocess.run(['chcp', '65001'], shell=True, capture_output=True)
    except:
        pass


MAX_DESCRIPTION_LENGTH = 200
MAX_TAG_LENGTH = 30
MAX_TAGS_COUNT = 10


class ValidationError(Exception):
    """输入验证错误异常类"""
    def __init__(self, message):
        self.message = message


class SaveError(Exception):
    """文件保存错误异常类"""
    def __init__(self, message):
        self.message = message


class Priority(Enum):
    """任务优先级枚举类"""
    HIGH = "高"
    MEDIUM = "中"
    LOW = "低"

    @classmethod
    def order(cls):
        """
        返回优先级排序顺序
        返回: [Priority.HIGH, Priority.MEDIUM, Priority.LOW]
        """
        return [cls.HIGH, cls.MEDIUM, cls.LOW]

    @classmethod
    def from_str(cls, s):
        """
        从字符串解析优先级
        参数:
            s: 优先级字符串，支持中英文和简写
               例如: "high", "高", "h", "medium", "中", "m", "low", "低", "l"
        返回: Priority枚举值
        """
        s = s.lower()
        if s in ["high", "高", "h"]:
            return cls.HIGH
        elif s in ["medium", "中", "m", "normal"]:
            return cls.MEDIUM
        elif s in ["low", "低", "l"]:
            return cls.LOW
        else:
            return cls.MEDIUM


class Color:
    """终端颜色输出类"""
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    
    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"
    
    BG_BLACK = "\033[40m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"
    BG_MAGENTA = "\033[45m"
    BG_CYAN = "\033[46m"
    BG_WHITE = "\033[47m"

    @classmethod
    def colorize(cls, text, color):
        """
        为文本添加颜色
        参数:
            text: 要着色的文本
            color: 颜色代码
        返回: 带颜色的文本
        """
        return f"{color}{text}{cls.RESET}"

    @classmethod
    def bold(cls, text):
        """
        让文本加粗
        参数:
            text: 要加粗的文本
        返回: 加粗的文本
        """
        return cls.colorize(text, cls.BOLD)

    @classmethod
    def success(cls, text):
        """
        生成成功提示文本（绿色）
        参数:
            text: 提示文本
        返回: 绿色成功提示
        """
        return cls.colorize(f"[OK] {text}", cls.GREEN)

    @classmethod
    def error(cls, text):
        """
        生成错误提示文本（红色）
        参数:
            text: 提示文本
        返回: 红色错误提示
        """
        return cls.colorize(f"[ERROR] {text}", cls.RED)

    @classmethod
    def warning(cls, text):
        """
        生成警告提示文本（黄色）
        参数:
            text: 提示文本
        返回: 黄色警告提示
        """
        return cls.colorize(f"[WARN] {text}", cls.YELLOW)

    @classmethod
    def info(cls, text):
        """
        生成信息提示文本（青色）
        参数:
            text: 提示文本
        返回: 青色信息提示
        """
        return cls.colorize(f"[INFO] {text}", cls.CYAN)


class Validator:
    """输入验证器类"""
    
    @staticmethod
    def validate_task_id(task_id):
        """
        验证任务ID是否合法
        规则:
            - 不能为None
            - 必须是整数类型
            - 必须大于0
        参数:
            task_id: 任务ID
        返回: True（验证通过），否则抛出ValidationError
        异常:
            ValidationError: 验证失败时抛出
        """
        if task_id is None:
            raise ValidationError("任务ID不能为空")
        
        if not isinstance(task_id, int):
            raise ValidationError(f"任务ID必须是整数，当前类型: {type(task_id).__name__}")
        
        if task_id <= 0:
            raise ValidationError(f"任务ID必须大于0，当前值: {task_id}")
        
        return True
    
    @staticmethod
    def validate_task_ids(task_ids):
        """
        验证多个任务ID是否合法
        参数:
            task_ids: 任务ID列表
        返回: 验证后的ID列表
        异常:
            ValidationError: 任何一个ID不合法时抛出
        """
        if not task_ids:
            raise ValidationError("任务ID列表不能为空")
        
        validated = []
        for task_id in task_ids:
            Validator.validate_task_id(task_id)
            if task_id not in validated:
                validated.append(task_id)
        
        return validated
    
    @staticmethod
    def validate_description(description, allow_empty=False):
        """
        验证任务描述是否合法
        规则:
            - 不能为None（除非allow_empty=True）
            - 去除首尾空格后不能为空（除非allow_empty=True）
            - 长度不能超过MAX_DESCRIPTION_LENGTH（超长自动截断并警告）
        参数:
            description: 任务描述
            allow_empty: 是否允许为空，默认False
        返回: 验证并处理后的描述，可能被截断
        异常:
            ValidationError: 验证失败时抛出
        """
        if description is None:
            if allow_empty:
                return None
            raise ValidationError("任务描述不能为空")
        
        description = str(description).strip()
        
        if not description:
            if allow_empty:
                return None
            raise ValidationError("任务描述不能为空，不能只包含空格")
        
        if len(description) > MAX_DESCRIPTION_LENGTH:
            original_length = len(description)
            description = description[:MAX_DESCRIPTION_LENGTH]
            print(Color.warning(f"任务描述过长，已自动截断（原长度: {original_length}，限制: {MAX_DESCRIPTION_LENGTH}）"))
        
        return description
    
    @staticmethod
    def validate_tags(tags, allow_empty=False):
        """
        验证标签是否合法
        规则:
            - 单个标签长度不能超过MAX_TAG_LENGTH（超长自动截断并警告）
            - 标签总数不能超过MAX_TAGS_COUNT（超量自动截断并警告）
            - 空标签会被过滤
        参数:
            tags: 标签，可以是字符串（逗号分隔）或列表
            allow_empty: 是否允许为空，默认False
        返回: 验证并处理后的标签列表
        """
        if tags is None:
            if allow_empty:
                return None
            return []
        
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        else:
            tags = [str(t).strip() for t in tags if str(t).strip()]
        
        if not tags:
            if allow_empty:
                return None
            return []
        
        if len(tags) > MAX_TAGS_COUNT:
            print(Color.warning(f"标签数量过多，已自动截断（原数量: {len(tags)}，限制: {MAX_TAGS_COUNT}）"))
            tags = tags[:MAX_TAGS_COUNT]
        
        validated_tags = []
        for tag in tags:
            if not tag:
                continue
            
            if len(tag) > MAX_TAG_LENGTH:
                print(Color.warning(f"标签 '{tag}' 过长，已自动截断（原长度: {len(tag)}，限制: {MAX_TAG_LENGTH}）"))
                tag = tag[:MAX_TAG_LENGTH]
            
            validated_tags.append(tag)
        
        return validated_tags


class BackupManager:
    """备份管理器类"""
    
    def __init__(self, data_file):
        """
        初始化备份管理器
        参数:
            data_file: 原始数据文件路径
        """
        self.data_file = data_file
        self.backup_dir = self._get_backup_dir()
    
    def _get_backup_dir(self):
        """
        获取备份目录路径
        返回: 备份目录的完整路径
        """
        home = os.path.expanduser("~")
        return os.path.join(home, ".todo_backups")
    
    def create_backup(self, operation_type):
        """
        创建数据文件备份
        在修改操作前调用此方法
        参数:
            operation_type: 操作类型，如 "delete", "update", "complete", "clear"
        返回: 备份文件路径，如果创建失败返回None
        """
        if not os.path.exists(self.data_file):
            return None
        
        if not os.path.exists(self.backup_dir):
            try:
                os.makedirs(self.backup_dir, exist_ok=True)
            except:
                return None
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = os.path.basename(self.data_file)
        backup_name = f"{os.path.splitext(base_name)[0]}_{operation_type}_{timestamp}.json"
        backup_path = os.path.join(self.backup_dir, backup_name)
        
        try:
            shutil.copy2(self.data_file, backup_path)
            return backup_path
        except:
            return None


class TodoManager:
    """任务管理器核心类"""
    
    def __init__(self, data_file=None):
        """
        初始化任务管理器
        参数:
            data_file: 数据文件路径，默认为用户目录下的 .todos.json
        """
        if data_file is None:
            home = os.path.expanduser("~")
            data_file = os.path.join(home, ".todos.json")
        self.data_file = data_file
        self.backup_manager = BackupManager(data_file)
        self.tasks = self._load_tasks()

    def _load_tasks(self):
        """
        从文件加载任务列表
        返回: 任务列表，如果文件不存在或出错返回空列表
        """
        if not os.path.exists(self.data_file):
            return []
        try:
            with open(self.data_file, "r", encoding="utf-8") as f:
                tasks = json.load(f)
                validated_tasks = []
                for task in tasks:
                    if isinstance(task, dict) and "id" in task and isinstance(task["id"], int):
                        validated_tasks.append(task)
                return validated_tasks
        except json.JSONDecodeError as e:
            print(Color.error(f"数据文件格式错误，将忽略该文件: {str(e)}"))
            return []
        except PermissionError:
            print(Color.error(f"没有权限读取数据文件: {self.data_file}"))
            return []
        except IOError as e:
            print(Color.error(f"读取数据文件时出错: {str(e)}"))
            return []

    def _save_tasks(self):
        """
        保存任务列表到文件
        返回: True（保存成功）
        异常:
            SaveError: 保存失败时抛出
        """
        try:
            data_dir = os.path.dirname(self.data_file)
            if data_dir and not os.path.exists(data_dir):
                try:
                    os.makedirs(data_dir, exist_ok=True)
                except PermissionError:
                    raise SaveError(f"没有权限创建目录: {data_dir}")
                except IOError as e:
                    raise SaveError(f"创建目录失败: {str(e)}")
            
            with open(self.data_file, "w", encoding="utf-8") as f:
                json.dump(self.tasks, f, ensure_ascii=False, indent=2)
            
            return True
            
        except PermissionError:
            raise SaveError(f"没有权限写入数据文件，请检查文件权限: {self.data_file}")
        except IOError as e:
            error_msg = str(e)
            if "No space left on device" in error_msg or "磁盘空间不足" in error_msg:
                raise SaveError("磁盘空间不足，无法保存任务数据！请清理磁盘空间后重试。")
            else:
                raise SaveError(f"保存任务数据失败: {error_msg}")
        except Exception as e:
            raise SaveError(f"保存任务数据时发生未知错误: {str(e)}")

    def _get_next_id(self):
        """
        获取下一个可用的任务ID
        返回: 新的任务ID（整数）
        """
        if not self.tasks:
            return 1
        return max(task["id"] for task in self.tasks) + 1

    def add_task(self, description, priority=Priority.MEDIUM, tags=None):
        """
        添加新任务
        参数:
            description: 任务描述
            priority: 优先级，默认中等
            tags: 标签列表，默认空
        返回: 新创建的任务字典
        异常:
            ValidationError: 输入验证失败
            SaveError: 保存失败
        """
        description = Validator.validate_description(description, allow_empty=False)
        tags = Validator.validate_tags(tags, allow_empty=True) or []
        
        task = {
            "id": self._get_next_id(),
            "description": description,
            "priority": priority.value,
            "tags": tags,
            "completed": False,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "completed_at": None
        }
        self.tasks.append(task)
        
        try:
            self._save_tasks()
        except SaveError:
            self.tasks.pop()
            raise
        
        return task

    def complete_task(self, task_id):
        """
        标记单个任务为已完成
        参数:
            task_id: 任务ID
        返回: 
            - "already_completed": 任务已经完成
            - task字典: 标记成功
            - None: 未找到任务
        异常:
            ValidationError: ID验证失败
            SaveError: 保存失败
        """
        Validator.validate_task_id(task_id)
        
        for task in self.tasks:
            if task["id"] == task_id:
                if task["completed"]:
                    return "already_completed"
                
                self.backup_manager.create_backup("complete")
                task["completed"] = True
                task["completed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self._save_tasks()
                return task
        return None

    def complete_tasks(self, task_ids):
        """
        批量标记多个任务为已完成
        参数:
            task_ids: 任务ID列表
        返回: 字典，包含成功、失败、已完成的统计
            {
                "success": [成功的任务列表],
                "already_completed": [已完成的任务ID列表],
                "not_found": [未找到的任务ID列表]
            }
        异常:
            ValidationError: ID验证失败
            SaveError: 保存失败
        """
        task_ids = Validator.validate_task_ids(task_ids)
        
        self.backup_manager.create_backup("complete_multi")
        
        result = {
            "success": [],
            "already_completed": [],
            "not_found": []
        }
        
        for task_id in task_ids:
            for task in self.tasks:
                if task["id"] == task_id:
                    if task["completed"]:
                        result["already_completed"].append(task_id)
                    else:
                        task["completed"] = True
                        task["completed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        result["success"].append(task)
                    break
            else:
                result["not_found"].append(task_id)
        
        if result["success"]:
            self._save_tasks()
        
        return result

    def uncomplete_task(self, task_id):
        """
        标记单个任务为未完成
        参数:
            task_id: 任务ID
        返回:
            - "already_incomplete": 任务已经未完成
            - task字典: 标记成功
            - None: 未找到任务
        异常:
            ValidationError: ID验证失败
            SaveError: 保存失败
        """
        Validator.validate_task_id(task_id)
        
        for task in self.tasks:
            if task["id"] == task_id:
                if not task["completed"]:
                    return "already_incomplete"
                
                self.backup_manager.create_backup("uncomplete")
                task["completed"] = False
                task["completed_at"] = None
                self._save_tasks()
                return task
        return None

    def delete_task(self, task_id):
        """
        删除单个任务
        参数:
            task_id: 任务ID
        返回: 被删除的任务字典，未找到返回None
        异常:
            ValidationError: ID验证失败
            SaveError: 保存失败
        """
        Validator.validate_task_id(task_id)
        
        for i, task in enumerate(self.tasks):
            if task["id"] == task_id:
                self.backup_manager.create_backup("delete")
                deleted = self.tasks.pop(i)
                try:
                    self._save_tasks()
                except SaveError:
                    self.tasks.insert(i, deleted)
                    raise
                return deleted
        return None

    def delete_tasks(self, task_ids):
        """
        批量删除多个任务
        参数:
            task_ids: 任务ID列表
        返回: 字典，包含成功和失败的统计
            {
                "success": [成功删除的任务列表],
                "not_found": [未找到的任务ID列表]
            }
        异常:
            ValidationError: ID验证失败
            SaveError: 保存失败
        """
        task_ids = Validator.validate_task_ids(task_ids)
        
        self.backup_manager.create_backup("delete_multi")
        
        result = {
            "success": [],
            "not_found": []
        }
        
        deleted_indices = []
        for task_id in task_ids:
            found = False
            for i, task in enumerate(self.tasks):
                if task["id"] == task_id and i not in deleted_indices:
                    deleted_indices.append(i)
                    result["success"].append(task)
                    found = True
                    break
            if not found:
                result["not_found"].append(task_id)
        
        if result["success"]:
            deleted_indices.sort(reverse=True)
            for i in deleted_indices:
                self.tasks.pop(i)
            self._save_tasks()
        
        return result

    def clear_completed_tasks(self):
        """
        清空所有已完成的任务
        返回: 被删除的已完成任务列表
        异常:
            SaveError: 保存失败
        """
        completed_tasks = [t for t in self.tasks if t["completed"]]
        
        if not completed_tasks:
            return []
        
        self.backup_manager.create_backup("clear_completed")
        
        pending_tasks = [t for t in self.tasks if not t["completed"]]
        self.tasks = pending_tasks
        self._save_tasks()
        
        return completed_tasks

    def update_task(self, task_id, description=None, priority=None, tags=None):
        """
        更新单个任务
        参数:
            task_id: 任务ID
            description: 新的描述（可选）
            priority: 新的优先级（可选）
            tags: 新的标签（可选）
        返回: 更新后的任务字典，未找到返回None
        异常:
            ValidationError: ID或输入验证失败
            SaveError: 保存失败
        """
        Validator.validate_task_id(task_id)
        
        if description is not None:
            description = Validator.validate_description(description, allow_empty=False)
        
        if tags is not None:
            tags = Validator.validate_tags(tags, allow_empty=True)
        
        for task in self.tasks:
            if task["id"] == task_id:
                if description is not None or priority is not None or tags is not None:
                    self.backup_manager.create_backup("update")
                
                if description is not None:
                    task["description"] = description
                if priority is not None:
                    task["priority"] = priority.value
                if tags is not None:
                    task["tags"] = tags
                self._save_tasks()
                return task
        return None

    def get_task(self, task_id):
        """
        获取单个任务
        参数:
            task_id: 任务ID
        返回: 任务字典，未找到返回None
        异常:
            ValidationError: ID验证失败
        """
        Validator.validate_task_id(task_id)
        
        for task in self.tasks:
            if task["id"] == task_id:
                return task
        return None

    def list_tasks(self, include_completed=False, tag_filter=None, keyword=None):
        """
        列出任务（支持筛选和搜索）
        参数:
            include_completed: 是否包含已完成任务，默认False
            tag_filter: 标签筛选条件（可选）
            keyword: 关键词搜索条件（可选）
        返回: 符合条件的任务列表，按优先级排序
        """
        tasks = self.tasks
        
        if not include_completed:
            tasks = [t for t in tasks if not t["completed"]]
        
        if tag_filter:
            tag_filter = tag_filter.lower()
            tasks = [t for t in tasks if any(tag_filter == tag.lower() for tag in t["tags"])]
        
        if keyword:
            keyword = keyword.lower()
            tasks = [t for t in tasks if keyword in t["description"].lower() or 
                     any(keyword in tag.lower() for tag in t["tags"])]
        
        priority_order = {p.value: i for i, p in enumerate(Priority.order())}
        tasks = sorted(tasks, key=lambda t: (priority_order.get(t["priority"], 999), t["created_at"]))
        
        return tasks

    def get_statistics(self):
        """
        获取任务统计信息
        返回: 包含统计信息的字典
            {
                "total": 总任务数,
                "completed": 已完成任务数,
                "pending": 待完成任务数,
                "high": 高优先级待完成数,
                "medium": 中优先级待完成数,
                "low": 低优先级待完成数,
                "tags": 所有标签列表
            }
        """
        total = len(self.tasks)
        completed = sum(1 for t in self.tasks if t["completed"])
        pending = total - completed
        
        high = sum(1 for t in self.tasks if t["priority"] == Priority.HIGH.value and not t["completed"])
        medium = sum(1 for t in self.tasks if t["priority"] == Priority.MEDIUM.value and not t["completed"])
        low = sum(1 for t in self.tasks if t["priority"] == Priority.LOW.value and not t["completed"])
        
        all_tags = []
        for task in self.tasks:
            all_tags.extend(task["tags"])
        unique_tags = list(set(all_tags))
        
        return {
            "total": total,
            "completed": completed,
            "pending": pending,
            "high": high,
            "medium": medium,
            "low": low,
            "tags": unique_tags
        }


class TablePrinter:
    """表格输出打印类"""
    
    def __init__(self):
        """初始化表格打印机"""
        self.color = Color()

    def _get_priority_color(self, priority):
        """
        获取优先级对应的颜色
        参数:
            priority: 优先级值（"高", "中", "低"）
        返回: 颜色代码
        """
        if priority == Priority.HIGH.value:
            return self.color.RED
        elif priority == Priority.MEDIUM.value:
            return self.color.YELLOW
        else:
            return self.color.CYAN

    def _truncate_text(self, text, max_width):
        """
        截断超长文本（添加省略号）
        参数:
            text: 原文本
            max_width: 最大宽度
        返回: 截断后的文本
        """
        if len(text) <= max_width:
            return text
        return text[:max_width - 3] + "..."

    def print_tasks(self, tasks, show_completed=False):
        """
        打印任务列表
        参数:
            tasks: 任务列表
            show_completed: 是否显示已完成任务的分隔
        """
        if not tasks:
            print(self.color.info("没有找到匹配的任务"))
            return
        
        all_pending = [t for t in tasks if not t["completed"]]
        all_completed = [t for t in tasks if t["completed"]]
        
        if all_pending:
            self._print_task_table(all_pending, "待办任务", False)
            if all_completed and show_completed:
                print()
        
        if all_completed and show_completed:
            self._print_task_table(all_completed, "已完成任务", True)

    def _print_task_table(self, tasks, title, is_completed):
        """
        打印单个任务表格
        参数:
            tasks: 任务列表
            title: 表格标题
            is_completed: 是否为已完成任务（影响颜色）
        """
        term_width = self._get_terminal_width()
        
        id_width = max(len(str(t["id"])) for t in tasks) + 2
        id_width = max(id_width, 6)
        
        priority_width = 6
        
        tag_widths = [len(", ".join(t["tags"])) for t in tasks if t["tags"]]
        max_tag_width = max(tag_widths) if tag_widths else 0
        tag_width = min(max(max_tag_width, 10), 20)
        
        created_width = 20
        
        remaining = term_width - id_width - priority_width - tag_width - created_width - 8
        desc_width = max(remaining, 20)
        
        print(self.color.bold(f"\n{title}"))
        print("-" * term_width)
        
        header = (
            f"{self.color.bold('ID'):<{id_width}}"
            f"{self.color.bold('优先级'):<{priority_width}}"
            f"{self.color.bold('描述'):<{desc_width}}"
            f"{self.color.bold('标签'):<{tag_width}}"
            f"{self.color.bold('创建时间'):<{created_width}}"
        )
        print(header)
        print("-" * term_width)
        
        for task in tasks:
            task_id = str(task["id"])
            priority = task["priority"]
            desc = self._truncate_text(task["description"], desc_width)
            tags = self._truncate_text(", ".join(task["tags"]), tag_width)
            created = task["created_at"]
            
            if is_completed:
                task_id = self.color.colorize(task_id, self.color.DIM)
                desc = self.color.colorize(desc, self.color.DIM)
                tags = self.color.colorize(tags, self.color.DIM)
                created = self.color.colorize(created, self.color.DIM)
                priority = self.color.colorize(priority, self.color.DIM)
            else:
                priority_color = self._get_priority_color(priority)
                priority = self.color.colorize(priority, priority_color)
                if task["tags"]:
                    tags = self.color.colorize(tags, self.color.MAGENTA)
            
            line = (
                f"{task_id:<{id_width}}"
                f"{priority:<{priority_width}}"
                f"{desc:<{desc_width}}"
                f"{tags:<{tag_width}}"
                f"{created:<{created_width}}"
            )
            print(line)
        
        print("-" * term_width)

    def print_statistics(self, stats):
        """
        打印统计信息
        参数:
            stats: 统计信息字典
        """
        term_width = self._get_terminal_width()
        
        print(self.color.bold("\n[统计] 任务统计"))
        print("=" * term_width)
        
        total_bar = ""
        if stats["total"] > 0:
            completed_pct = stats["completed"] / stats["total"]
            pending_pct = stats["pending"] / stats["total"]
            
            bar_width = 40
            completed_chars = int(completed_pct * bar_width)
            pending_chars = bar_width - completed_chars
            
            completed_bar = self.color.colorize("#" * completed_chars, self.color.GREEN)
            pending_bar = self.color.colorize("-" * pending_chars, self.color.YELLOW)
            total_bar = completed_bar + pending_bar
        
        print(f"\n  总计: {self.color.bold(str(stats['total']))} 个任务")
        print(f"  已完成: {self.color.colorize(str(stats['completed']), self.color.GREEN)}  |  "
              f"待完成: {self.color.colorize(str(stats['pending']), self.color.YELLOW)}")
        
        if total_bar:
            print(f"\n  进度: {total_bar}")
        
        print(f"\n  优先级分布 (待完成):")
        print(f"    高优先级: {self.color.colorize(str(stats['high']), self.color.RED)}")
        print(f"    中优先级: {self.color.colorize(str(stats['medium']), self.color.YELLOW)}")
        print(f"    低优先级: {self.color.colorize(str(stats['low']), self.color.CYAN)}")
        
        if stats["tags"]:
            print(f"\n  标签 ({len(stats['tags'])} 个):")
            for tag in sorted(stats["tags"]):
                count = sum(1 for t in TodoManager().tasks if tag in t["tags"])
                print(f"    {self.color.colorize(f'#{tag}', self.color.MAGENTA)}: {count} 个任务")
        
        print("=" * term_width)

    def _get_terminal_width(self):
        """
        获取终端宽度
        返回: 终端宽度（字符数），出错返回默认值100
        """
        try:
            return os.get_terminal_size().columns
        except (OSError, AttributeError):
            return 100


def create_parser():
    """
    创建命令行参数解析器
    返回: argparse.ArgumentParser实例
    """
    parser = argparse.ArgumentParser(
        prog="todo",
        description="""
命令行待办事项工具 - 高效管理您的日常任务
========================================

本工具支持：
  ✅ 任务增删改查
  ✅ 优先级管理（高/中/低）
  ✅ 标签分类与筛选
  ✅ 关键词搜索
  ✅ 批量操作（完成/删除多个任务）
  ✅ 一键清空已完成任务
  ✅ 自动备份（防止误删）
  ✅ 彩色表格展示
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
配置说明:
  • 任务描述最大长度: {MAX_DESCRIPTION_LENGTH} 字符
  • 单个标签最大长度: {MAX_TAG_LENGTH} 字符
  • 每个任务最大标签数: {MAX_TAGS_COUNT} 个

数据存储:
  • 主数据文件: ~/.todos.json
  • 自动备份目录: ~/.todo_backups/
    （每次修改/删除/完成操作前自动备份）

使用示例:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
【添加任务】
  todo add "完成项目报告" -p high -t 工作,紧急
  todo add "学习Python" -p medium -t 学习
  todo add "买牛奶" -p low -t 生活

【查看任务】
  todo list                    # 查看待办任务
  todo list -a                 # 查看所有任务（包括已完成）
  todo list -t 工作            # 按标签筛选
  todo list -k 报告            # 按关键词搜索

【批量操作】
  todo complete 1 2 3          # 批量完成任务
  todo delete 4 5              # 批量删除任务
  todo clear-completed         # 一键清空所有已完成任务

【单个操作】
  todo complete 1              # 标记任务为已完成
  todo uncomplete 1            # 标记任务为未完成
  todo delete 1                # 删除任务
  todo update 1 -d "新描述" -p low -t 新标签

【统计信息】
  todo stats                   # 查看任务统计

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
    )
    
    subparsers = parser.add_subparsers(
        dest="command", 
        help="可用命令（使用 todo <命令> --help 查看详细帮助）",
        metavar="命令"
    )
    
    add_parser = subparsers.add_parser(
        "add", 
        help="添加新任务",
        description="添加一个新的待办任务到任务列表。"
    )
    add_parser.add_argument(
        "description", 
        help="任务描述（不能为空，会自动去除首尾空格）"
    )
    add_parser.add_argument(
        "-p", "--priority", 
        default="medium", 
        help="优先级设置。可选值: high/高/h, medium/中/m, low/低/l。默认值: medium"
    )
    add_parser.add_argument(
        "-t", "--tags", 
        default="", 
        help="标签设置。多个标签用英文逗号分隔，例如: 工作,紧急,重要"
    )
    
    list_parser = subparsers.add_parser(
        "list", 
        help="列出任务",
        description="列出任务列表，支持筛选和搜索功能。默认只显示待办任务。"
    )
    list_parser.add_argument(
        "-a", "--all", 
        action="store_true", 
        help="显示所有任务，包括已完成的任务"
    )
    list_parser.add_argument(
        "-t", "--tag", 
        help="按标签筛选任务。只显示包含指定标签的任务"
    )
    list_parser.add_argument(
        "-k", "--keyword", 
        help="按关键词搜索任务。在任务描述和标签中搜索匹配的内容"
    )
    
    complete_parser = subparsers.add_parser(
        "complete", 
        help="标记任务为已完成（支持批量）",
        description="标记一个或多个任务为已完成状态。支持批量操作。"
    )
    complete_parser.add_argument(
        "ids", 
        type=int, 
        nargs="+",
        help="任务ID列表。可以指定一个或多个ID，用空格分隔，例如: todo complete 1 2 3"
    )
    
    uncomplete_parser = subparsers.add_parser(
        "uncomplete", 
        help="标记任务为未完成",
        description="将已完成的任务标记为未完成状态。"
    )
    uncomplete_parser.add_argument(
        "id", 
        type=int, 
        help="任务ID。指定要标记为未完成的任务ID"
    )
    
    delete_parser = subparsers.add_parser(
        "delete", 
        help="删除任务（支持批量）",
        description="删除一个或多个任务。支持批量操作。删除前会自动备份。"
    )
    delete_parser.add_argument(
        "ids", 
        type=int, 
        nargs="+",
        help="任务ID列表。可以指定一个或多个ID，用空格分隔，例如: todo delete 1 2 3"
    )
    
    clear_completed_parser = subparsers.add_parser(
        "clear-completed", 
        help="一键清空所有已完成任务",
        description="删除所有状态为已完成的任务。操作前会自动备份，可从备份恢复。"
    )
    
    update_parser = subparsers.add_parser(
        "update", 
        help="更新任务信息",
        description="更新任务的描述、优先级或标签。更新前会自动备份。"
    )
    update_parser.add_argument(
        "id", 
        type=int, 
        help="任务ID。指定要更新的任务ID"
    )
    update_parser.add_argument(
        "-d", "--description", 
        help="新的任务描述。如果提供，将替换原描述"
    )
    update_parser.add_argument(
        "-p", "--priority", 
        help="新的优先级。可选值: high/高/h, medium/中/m, low/低/l"
    )
    update_parser.add_argument(
        "-t", "--tags", 
        help="新的标签列表。多个标签用英文逗号分隔，会替换原标签"
    )
    
    stats_parser = subparsers.add_parser(
        "stats", 
        help="显示任务统计",
        description="显示任务统计信息，包括总数、已完成数、待完成数、优先级分布和标签统计。"
    )
    
    return parser


def main():
    """
    主函数 - 程序入口
    解析命令行参数并执行相应操作
    """
    color = Color()
    manager = TodoManager()
    printer = TablePrinter()
    parser = create_parser()
    
    if len(sys.argv) < 2:
        parser.print_help()
        sys.exit(0)
    
    args = parser.parse_args()
    
    try:
        if args.command == "add":
            priority = Priority.from_str(args.priority)
            task = manager.add_task(args.description, priority, args.tags)
            print(color.success(f"任务添加成功! ID: {task['id']}"))
            print(f"  描述: {task['description']}")
            print(f"  优先级: {task['priority']}")
            if task['tags']:
                print(f"  标签: {', '.join(task['tags'])}")
        
        elif args.command == "list":
            tasks = manager.list_tasks(
                include_completed=args.all,
                tag_filter=args.tag,
                keyword=args.keyword
            )
            printer.print_tasks(tasks, show_completed=args.all)
        
        elif args.command == "complete":
            if len(args.ids) == 1:
                result = manager.complete_task(args.ids[0])
                if result == "already_completed":
                    print(color.warning(f"任务 #{args.ids[0]} 已经是完成状态"))
                elif result:
                    print(color.success(f"任务 #{args.ids[0]} 已标记为完成!"))
                    print(f"  描述: {result['description']}")
                    print(color.info("操作前已自动备份数据"))
                else:
                    print(color.error(f"未找到任务 ID: {args.ids[0]}"))
            else:
                result = manager.complete_tasks(args.ids)
                if result["success"]:
                    print(color.success(f"批量完成任务成功! 共完成 {len(result['success'])} 个任务:"))
                    for task in result["success"]:
                        print(f"  • ID {task['id']}: {task['description']}")
                    print(color.info("操作前已自动备份数据"))
                if result["already_completed"]:
                    print(color.warning(f"以下任务已经是完成状态: {', '.join(map(str, result['already_completed']))}"))
                if result["not_found"]:
                    print(color.error(f"未找到以下任务ID: {', '.join(map(str, result['not_found']))}"))
        
        elif args.command == "uncomplete":
            result = manager.uncomplete_task(args.id)
            if result == "already_incomplete":
                print(color.warning(f"任务 #{args.id} 已经是未完成状态"))
            elif result:
                print(color.success(f"任务 #{args.id} 已标记为未完成!"))
                print(f"  描述: {result['description']}")
                print(color.info("操作前已自动备份数据"))
            else:
                print(color.error(f"未找到任务 ID: {args.id}"))
        
        elif args.command == "delete":
            if len(args.ids) == 1:
                result = manager.delete_task(args.ids[0])
                if result:
                    print(color.success(f"任务已删除!"))
                    print(f"  ID: {result['id']}")
                    print(f"  描述: {result['description']}")
                    print(color.info("操作前已自动备份数据，可从备份恢复"))
                else:
                    print(color.error(f"未找到任务 ID: {args.ids[0]}"))
            else:
                result = manager.delete_tasks(args.ids)
                if result["success"]:
                    print(color.success(f"批量删除任务成功! 共删除 {len(result['success'])} 个任务:"))
                    for task in result["success"]:
                        print(f"  • ID {task['id']}: {task['description']}")
                    print(color.info("操作前已自动备份数据，可从备份恢复"))
                if result["not_found"]:
                    print(color.error(f"未找到以下任务ID: {', '.join(map(str, result['not_found']))}"))
        
        elif args.command == "clear-completed":
            result = manager.clear_completed_tasks()
            if result:
                print(color.success(f"已清空所有已完成任务! 共删除 {len(result)} 个任务:"))
                for task in result:
                    print(f"  • ID {task['id']}: {task['description']}")
                print(color.info("操作前已自动备份数据，可从备份恢复"))
            else:
                print(color.info("没有已完成的任务需要清空"))
        
        elif args.command == "update":
            if args.description is None and args.priority is None and args.tags is None:
                print(color.error("请至少提供一个要更新的字段: -d 描述, -p 优先级, -t 标签"))
                sys.exit(1)
            
            priority = Priority.from_str(args.priority) if args.priority else None
            result = manager.update_task(
                args.id,
                description=args.description,
                priority=priority,
                tags=args.tags
            )
            if result:
                print(color.success(f"任务 #{args.id} 已更新!"))
                print(f"  描述: {result['description']}")
                print(f"  优先级: {result['priority']}")
                if result['tags']:
                    print(f"  标签: {', '.join(result['tags'])}")
                print(color.info("操作前已自动备份数据"))
            else:
                print(color.error(f"未找到任务 ID: {args.id}"))
        
        elif args.command == "stats":
            stats = manager.get_statistics()
            printer.print_statistics(stats)
            
    except ValidationError as e:
        print(color.error(f"输入验证失败: {e.message}"))
        sys.exit(1)
    except SaveError as e:
        print(color.error(f"保存失败: {e.message}"))
        print(color.info("您的任务未被保存，请解决上述问题后重试。"))
        sys.exit(1)
    except Exception as e:
        print(color.error(f"发生意外错误: {str(e)}"))
        sys.exit(1)


if __name__ == "__main__":
    main()
