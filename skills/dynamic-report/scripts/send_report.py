#!/usr/bin/env python3
"""
报表发送脚本 - 生成报表并发送到飞书
支持从配置文件读取接收者列表，批量发送

用法：
  # 手动指定接收者
  python3 send_report.py --report daily_consume --user-id ou_xxx
  python3 send_report.py --report daily_consume --chat-id oc_xxx
  
  # 从配置读取接收者（推荐）
  python3 send_report.py --report daily_consume --use-config
"""

import json
import argparse
import requests
from pathlib import Path
from datetime import datetime, timedelta

# 路径配置
SCRIPT_DIR = Path(__file__).parent
PROJECT_DIR = SCRIPT_DIR.parent
CONFIG_DIR = PROJECT_DIR.parent.parent / "data"
OUTPUT_DIR = PROJECT_DIR / "output"

# 配置文件路径
REPORTS_CONFIG_PATH = PROJECT_DIR / "references" / "reports_config.json"
FEISHU_CHAT_MAP_PATH = CONFIG_DIR / "feishu_chat_map.json"
FEISHU_USER_MAP_PATH = CONFIG_DIR / "feishu_user_map.json"
FEISHU_ROBOTS_PATH = CONFIG_DIR / "feishu_robots.json"


def load_json(path):
    """加载 JSON 文件"""
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def get_access_token(app_id, app_secret):
    """获取飞书 access_token"""
    url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    payload = {
        "app_id": app_id,
        "app_secret": app_secret
    }
    response = requests.post(url, json=payload)
    result = response.json()
    if result.get('code') == 0:
        return result.get('tenant_access_token')
    else:
        raise Exception(f"获取 token 失败：{result}")


def upload_image(token, image_path):
    """上传图片到飞书"""
    url = "https://open.feishu.cn/open-apis/im/v1/images"
    
    headers = {
        "Authorization": f"Bearer {token}"
    }
    
    with open(image_path, 'rb') as f:
        files = {
            "image": f
        }
        data = {
            "image_type": "message"
        }
        response = requests.post(url, headers=headers, files=files, data=data)
    
    result = response.json()
    if result.get('code') == 0:
        return result.get('data', {}).get('image_key')
    else:
        raise Exception(f"上传图片失败：{result}")


def send_image_message(token, receive_id, receive_id_type, image_key, caption):
    """发送图片消息"""
    # receive_id_type 需要作为 URL 参数
    url = f"https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type={receive_id_type}"
    
    headers = {
        "Authorization": f"Bearer {token}"
    }
    
    data = {
        "receive_id": receive_id,
        "msg_type": "image",
        "content": json.dumps({
            "image_key": image_key,
            "caption": caption
        })
    }
    
    response = requests.post(url, headers=headers, data=data)
    result = response.json()
    
    if result.get('code') == 0:
        return result.get('data', {}).get('message_id')
    else:
        raise Exception(f"发送消息失败：{result}")


def resolve_user_id(user_identifier, user_map):
    """
    解析用户 ID
    支持：open_id (ou_xxx)、feishu_user_id、花名、手机号
    返回：(id_value, id_type) 元组
    """
    # 如果已经是 open_id 格式，直接返回
    if user_identifier.startswith('ou_'):
        return user_identifier, 'open_id'
    
    # 如果已经是 feishu_user_id 格式（短格式），直接返回
    if len(user_identifier) == 8 and user_identifier.isalnum():
        return user_identifier, 'user_id'
    
    # 尝试从花名映射查找
    for name, info in user_map.items():
        if name == user_identifier or info.get('name') == user_identifier:
            # 优先返回 feishu_user_id（当前应用内有效）
            if info.get('feishu_user_id'):
                return info.get('feishu_user_id'), 'user_id'
            elif info.get('open_id'):
                return info.get('open_id'), 'open_id'
            else:
                return str(info.get('user_id')), 'user_id'
    
    # 尝试从手机号查找
    for name, info in user_map.items():
        if info.get('mobile') == user_identifier:
            if info.get('feishu_user_id'):
                return info.get('feishu_user_id'), 'user_id'
            elif info.get('open_id'):
                return info.get('open_id'), 'open_id'
            else:
                return str(info.get('user_id')), 'user_id'
    
    raise Exception(f"未找到用户：{user_identifier}")


def resolve_chat_id(chat_identifier, chat_map):
    """
    解析群聊 ID
    支持：chat_id (oc_xxx)、群别名
    """
    # 如果已经是 chat_id 格式，直接返回
    if chat_identifier.startswith('oc_'):
        return chat_identifier
    
    # 尝试从别名映射查找
    if chat_identifier in chat_map:
        return chat_map[chat_identifier].get('chat_id')
    
    raise Exception(f"未找到群聊：{chat_identifier}")


def send_to_user(token, user_identifier, image_key, caption, user_map, send_interval_ms=500):
    """发送给用户"""
    import time
    user_id, id_type = resolve_user_id(user_identifier, user_map)
    message_id = send_image_message(token, user_id, id_type, image_key, caption)
    print(f"✅ 已发送给用户 {user_identifier} ({user_id}, {id_type}): {message_id}")
    time.sleep(send_interval_ms / 1000)
    return message_id


def send_to_chat(token, chat_identifier, image_key, caption, chat_map, send_interval_ms=500):
    """发送到群聊"""
    import time
    chat_id = resolve_chat_id(chat_identifier, chat_map)
    message_id = send_image_message(token, chat_id, "chat_id", image_key, caption)
    print(f"✅ 已发送到群聊 {chat_identifier} ({chat_id}): {message_id}")
    time.sleep(send_interval_ms / 1000)
    return message_id


def send_report(report_id, user_id=None, chat_id=None, caption=None, use_config=False):
    """
    生成并发送报表
    
    Args:
        report_id: 报表 ID
        user_id: 接收人 ID（可选）
        chat_id: 群聊 ID（可选）
        caption: 消息标题（可选）
        use_config: 是否从配置读取接收者列表
    """
    # 加载配置
    reports_config = load_json(REPORTS_CONFIG_PATH)
    chat_map = load_json(FEISHU_CHAT_MAP_PATH) if FEISHU_CHAT_MAP_PATH.exists() else {}
    user_map = load_json(FEISHU_USER_MAP_PATH) if FEISHU_USER_MAP_PATH.exists() else {}
    robots_config = load_json(FEISHU_ROBOTS_PATH) if FEISHU_ROBOTS_PATH.exists() else {}
    
    # 确定日期
    report_date = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    image_path = OUTPUT_DIR / f"{report_id}_{report_date.replace('-', '')}.png"
    
    if not image_path.exists():
        raise Exception(f"报表文件不存在：{image_path}")
    
    # 获取报表配置
    report_config = reports_config.get('reports', {}).get(report_id)
    if not report_config:
        raise Exception(f"未找到报表配置：{report_id}")
    
    # 确定接收者列表
    recipients = {'users': [], 'chats': [], 'robot': 'current'}
    
    if use_config:
        # 从配置读取
        if 'recipients' in report_config:
            recipients = report_config['recipients']
        else:
            print("⚠️ 报表配置中没有 recipients，需要手动指定接收者")
    else:
        # 手动指定
        if user_id:
            recipients['users'] = [user_id]
        if chat_id:
            recipients['chats'] = [chat_id]
    
    if not recipients['users'] and not recipients['chats']:
        raise Exception("未指定接收者，请使用 --user-id、--chat-id 或 --use-config")
    
    # 获取机器人配置
    robot_key = recipients.get('robot', 'current')
    robot_config = robots_config.get('robots', {}).get(robot_key, robots_config.get('robots', {}).get('current'))
    app_id = robot_config.get('app_id')
    app_secret = robot_config.get('app_secret')
    send_interval_ms = robots_config.get('send_interval_ms', 500)
    
    print(f"🤖 使用机器人：{robot_config.get('name', robot_key)}")
    
    # 获取 token
    print("获取飞书 token...")
    token = get_access_token(app_id, app_secret)
    
    # 上传图片
    print(f"上传图片：{image_path}")
    image_key = upload_image(token, image_path)
    
    # 生成默认标题
    if not caption:
        title_template = report_config.get('title', '{report_id} 报表 ({date})')
        caption = title_template.format(report_id=report_id, date=report_date)
    
    # 发送给用户
    for user in recipients.get('users', []):
        send_to_user(token, user, image_key, caption, user_map, send_interval_ms)
    
    # 发送到群聊
    for chat in recipients.get('chats', []):
        send_to_chat(token, chat, image_key, caption, chat_map, send_interval_ms)
    
    print(f"\n🎉 报表发送完成！共发送 {len(recipients['users'])} 个用户 + {len(recipients['chats'])} 个群聊")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='发送报表到飞书')
    parser.add_argument('--report', required=True, help='报表 ID')
    parser.add_argument('--user-id', help='接收人 user_id（支持 ou_xxx、花名、手机号）')
    parser.add_argument('--chat-id', help='群聊 ID（支持 oc_xxx 或群别名）')
    parser.add_argument('--caption', help='消息标题')
    parser.add_argument('--use-config', action='store_true', help='从报表配置读取接收者列表')
    args = parser.parse_args()
    
    send_report(
        args.report,
        user_id=args.user_id,
        chat_id=args.chat_id,
        caption=args.caption,
        use_config=args.use_config
    )
