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
    def __init__(self, message):
        self.message = message


class SaveError(Exception):
    def __init__(self, message):
        self.message = message


class Priority(Enum):
    HIGH = "高"
    MEDIUM = "中"
    LOW = "低"

    @classmethod
    def order(cls):
        return [cls.HIGH, cls.MEDIUM, cls.LOW]

    @classmethod
    def from_str(cls, s):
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
        return f"{color}{text}{cls.RESET}"

    @classmethod
    def bold(cls, text):
        return cls.colorize(text, cls.BOLD)

    @classmethod
    def success(cls, text):
        return cls.colorize(f"[OK] {text}", cls.GREEN)

    @classmethod
    def error(cls, text):
        return cls.colorize(f"[ERROR] {text}", cls.RED)

    @classmethod
    def warning(cls, text):
        return cls.colorize(f"[WARN] {text}", cls.YELLOW)

    @classmethod
    def info(cls, text):
        return cls.colorize(f"[INFO] {text}", cls.CYAN)


class Validator:
    
    @staticmethod
    def validate_task_id(task_id):
        if task_id is None:
            raise ValidationError("任务ID不能为空")
        
        if not isinstance(task_id, int):
            raise ValidationError(f"任务ID必须是整数，当前类型: {type(task_id).__name__}")
        
        if task_id <= 0:
            raise ValidationError(f"任务ID必须大于0，当前值: {task_id}")
        
        return True
    
    @staticmethod
    def validate_description(description, allow_empty=False):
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


class TodoManager:
    def __init__(self, data_file=None):
        if data_file is None:
            home = os.path.expanduser("~")
            data_file = os.path.join(home, ".todos.json")
        self.data_file = data_file
        self.tasks = self._load_tasks()

    def _load_tasks(self):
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
        if not self.tasks:
            return 1
        return max(task["id"] for task in self.tasks) + 1

    def add_task(self, description, priority=Priority.MEDIUM, tags=None):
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
        Validator.validate_task_id(task_id)
        
        for task in self.tasks:
            if task["id"] == task_id:
                if task["completed"]:
                    return "already_completed"
                task["completed"] = True
                task["completed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self._save_tasks()
                return task
        return None

    def uncomplete_task(self, task_id):
        Validator.validate_task_id(task_id)
        
        for task in self.tasks:
            if task["id"] == task_id:
                if not task["completed"]:
                    return "already_incomplete"
                task["completed"] = False
                task["completed_at"] = None
                self._save_tasks()
                return task
        return None

    def delete_task(self, task_id):
        Validator.validate_task_id(task_id)
        
        for i, task in enumerate(self.tasks):
            if task["id"] == task_id:
                deleted = self.tasks.pop(i)
                try:
                    self._save_tasks()
                except SaveError:
                    self.tasks.insert(i, deleted)
                    raise
                return deleted
        return None

    def update_task(self, task_id, description=None, priority=None, tags=None):
        Validator.validate_task_id(task_id)
        
        if description is not None:
            description = Validator.validate_description(description, allow_empty=False)
        
        if tags is not None:
            tags = Validator.validate_tags(tags, allow_empty=True)
        
        for task in self.tasks:
            if task["id"] == task_id:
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
        Validator.validate_task_id(task_id)
        
        for task in self.tasks:
            if task["id"] == task_id:
                return task
        return None

    def list_tasks(self, include_completed=False, tag_filter=None, keyword=None):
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
    def __init__(self):
        self.color = Color()

    def _get_priority_color(self, priority):
        if priority == Priority.HIGH.value:
            return self.color.RED
        elif priority == Priority.MEDIUM.value:
            return self.color.YELLOW
        else:
            return self.color.CYAN

    def _truncate_text(self, text, max_width):
        if len(text) <= max_width:
            return text
        return text[:max_width - 3] + "..."

    def print_tasks(self, tasks, show_completed=False):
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
        try:
            return os.get_terminal_size().columns
        except (OSError, AttributeError):
            return 100


def create_parser():
    parser = argparse.ArgumentParser(
        prog="todo",
        description="命令行待办事项工具 - 高效管理您的任务",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
配置说明:
  任务描述最大长度: {MAX_DESCRIPTION_LENGTH} 字符
  单个标签最大长度: {MAX_TAG_LENGTH} 字符
  每个任务最大标签数: {MAX_TAGS_COUNT} 个

示例:
  todo add "完成项目报告" -p high -t 工作,紧急
  todo list
  todo list -a -t 工作
  todo list -k 报告
  todo complete 1
  todo delete 2
  todo update 1 -d "新的描述" -p medium
  todo stats
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="可用命令")
    
    add_parser = subparsers.add_parser("add", help="添加新任务")
    add_parser.add_argument("description", help="任务描述（不能为空）")
    add_parser.add_argument("-p", "--priority", default="medium", 
                           help="优先级: high/高, medium/中, low/低 (默认: medium)")
    add_parser.add_argument("-t", "--tags", default="", 
                           help="标签，多个标签用逗号分隔（可选）")
    
    list_parser = subparsers.add_parser("list", help="列出任务")
    list_parser.add_argument("-a", "--all", action="store_true", 
                            help="显示所有任务(包括已完成的)")
    list_parser.add_argument("-t", "--tag", help="按标签筛选")
    list_parser.add_argument("-k", "--keyword", help="按关键词搜索")
    
    complete_parser = subparsers.add_parser("complete", help="标记任务为已完成")
    complete_parser.add_argument("id", type=int, help="任务ID（必须是大于0的整数）")
    
    uncomplete_parser = subparsers.add_parser("uncomplete", help="标记任务为未完成")
    uncomplete_parser.add_argument("id", type=int, help="任务ID（必须是大于0的整数）")
    
    delete_parser = subparsers.add_parser("delete", help="删除任务")
    delete_parser.add_argument("id", type=int, help="任务ID（必须是大于0的整数）")
    
    update_parser = subparsers.add_parser("update", help="更新任务")
    update_parser.add_argument("id", type=int, help="任务ID（必须是大于0的整数）")
    update_parser.add_argument("-d", "--description", help="新的任务描述（不能为空）")
    update_parser.add_argument("-p", "--priority", help="新的优先级")
    update_parser.add_argument("-t", "--tags", help="新的标签（多个用逗号分隔）")
    
    stats_parser = subparsers.add_parser("stats", help="显示任务统计")
    
    return parser


def main():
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
            result = manager.complete_task(args.id)
            if result == "already_completed":
                print(color.warning(f"任务 #{args.id} 已经是完成状态"))
            elif result:
                print(color.success(f"任务 #{args.id} 已标记为完成!"))
                print(f"  描述: {result['description']}")
            else:
                print(color.error(f"未找到任务 ID: {args.id}"))
        
        elif args.command == "uncomplete":
            result = manager.uncomplete_task(args.id)
            if result == "already_incomplete":
                print(color.warning(f"任务 #{args.id} 已经是未完成状态"))
            elif result:
                print(color.success(f"任务 #{args.id} 已标记为未完成!"))
                print(f"  描述: {result['description']}")
            else:
                print(color.error(f"未找到任务 ID: {args.id}"))
        
        elif args.command == "delete":
            result = manager.delete_task(args.id)
            if result:
                print(color.success(f"任务已删除!"))
                print(f"  ID: {result['id']}")
                print(f"  描述: {result['description']}")
            else:
                print(color.error(f"未找到任务 ID: {args.id}"))
        
        elif args.command == "update":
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
