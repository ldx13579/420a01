#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试验证功能
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from todo import Validator, ValidationError, TodoManager, Priority, SaveError


def test_task_id_validation():
    print("\n" + "=" * 50)
    print("测试任务ID验证")
    print("=" * 50)
    
    test_cases = [
        (1, True, "合法ID: 1"),
        (100, True, "合法ID: 100"),
        (0, False, "非法ID: 0"),
        (-1, False, "非法ID: -1"),
        (-100, False, "非法ID: -100"),
    ]
    
    for task_id, should_pass, description in test_cases:
        try:
            Validator.validate_task_id(task_id)
            if should_pass:
                print(f"✓ {description} - 通过验证")
            else:
                print(f"✗ {description} - 错误: 应该失败但通过了")
        except ValidationError as e:
            if not should_pass:
                print(f"✓ {description} - 正确拒绝: {e.message}")
            else:
                print(f"✗ {description} - 错误: 应该通过但失败了: {e.message}")


def test_description_validation():
    print("\n" + "=" * 50)
    print("测试任务描述验证")
    print("=" * 50)
    
    test_cases = [
        ("正常的任务描述", True, "合法描述"),
        ("   前后有空格   ", True, "前后有空格（会被strip）"),
        ("", False, "空字符串"),
        ("   ", False, "只有空格"),
        (None, False, "None值（不允许空）"),
    ]
    
    for desc, should_pass, description in test_cases:
        try:
            result = Validator.validate_description(desc, allow_empty=False)
            if should_pass:
                print(f"✓ {description} - 通过验证，结果: '{result}'")
            else:
                print(f"✗ {description} - 错误: 应该失败但通过了")
        except ValidationError as e:
            if not should_pass:
                print(f"✓ {description} - 正确拒绝: {e.message}")
            else:
                print(f"✗ {description} - 错误: 应该通过但失败了: {e.message}")
    
    print("\n测试超长描述截断:")
    long_desc = "这是一个非常长的描述" * 20
    print(f"原始描述长度: {len(long_desc)}")
    result = Validator.validate_description(long_desc)
    print(f"截断后长度: {len(result)}")
    print(f"结果: '{result[:50]}...'")


def test_tag_validation():
    print("\n" + "=" * 50)
    print("测试标签验证")
    print("=" * 50)
    
    test_cases = [
        ("工作,学习,生活", True, "正常标签字符串"),
        (["工作", "学习"], True, "正常标签列表"),
        ("", True, "空标签（允许）"),
        ([], True, "空标签列表（允许）"),
        (None, True, "None标签（允许，返回空列表）"),
    ]
    
    for tags, should_pass, description in test_cases:
        try:
            result = Validator.validate_tags(tags, allow_empty=True)
            if should_pass:
                print(f"✓ {description} - 通过验证，结果: {result}")
            else:
                print(f"✗ {description} - 错误: 应该失败但通过了")
        except ValidationError as e:
            if not should_pass:
                print(f"✓ {description} - 正确拒绝: {e.message}")
            else:
                print(f"✗ {description} - 错误: 应该通过但失败了: {e.message}")
    
    print("\n测试过多标签截断:")
    many_tags = ["标签1", "标签2", "标签3", "标签4", "标签5", 
                 "标签6", "标签7", "标签8", "标签9", "标签10", 
                 "标签11", "标签12", "标签13"]
    print(f"原始标签数量: {len(many_tags)}")
    result = Validator.validate_tags(many_tags)
    print(f"截断后数量: {len(result)}")
    print(f"结果: {result}")
    
    print("\n测试超长单个标签截断:")
    long_tag = "这是一个非常长的标签名字" * 10
    print(f"原始标签长度: {len(long_tag)}")
    result = Validator.validate_tags([long_tag])
    print(f"截断后长度: {len(result[0]) if result else 0}")
    print(f"结果: {result}")


def test_todo_manager_with_validation():
    print("\n" + "=" * 50)
    print("测试 TodoManager 集成验证")
    print("=" * 50)
    
    import tempfile
    import os
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        temp_file = f.name
    
    try:
        manager = TodoManager(data_file=temp_file)
        
        print("\n测试添加空描述:")
        try:
            manager.add_task("", Priority.HIGH, ["测试"])
            print("✗ 错误: 应该失败但通过了")
        except ValidationError as e:
            print(f"✓ 正确拒绝: {e.message}")
        
        print("\n测试添加正常任务:")
        task = manager.add_task("测试任务", Priority.HIGH, ["测试", "验证"])
        print(f"✓ 任务添加成功: ID={task['id']}, 描述={task['description']}")
        
        print("\n测试更新空描述:")
        try:
            manager.update_task(task['id'], description="")
            print("✗ 错误: 应该失败但通过了")
        except ValidationError as e:
            print(f"✓ 正确拒绝: {e.message}")
        
        print("\n测试更新正常描述:")
        updated = manager.update_task(task['id'], description="更新后的任务")
        print(f"✓ 任务更新成功: ID={updated['id']}, 描述={updated['description']}")
        
    finally:
        if os.path.exists(temp_file):
            os.unlink(temp_file)


def main():
    print("=" * 60)
    print("待办事项工具 - 验证功能测试")
    print("=" * 60)
    
    test_task_id_validation()
    test_description_validation()
    test_tag_validation()
    test_todo_manager_with_validation()
    
    print("\n" + "=" * 60)
    print("所有验证测试完成！")
    print("=" * 60)


if __name__ == "__main__":
    main()
