#!/usr/bin/env python3
"""
Video Generate Script - ByteDance Seedance 1.5 Pro
API Endpoint: /api/v3/contents/generations/tasks
"""

import os
import sys
import json
import time
import argparse
import requests

API_BASE = "https://ark.cn-beijing.volces.com/api/v3"
API_KEY = os.getenv("ARK_API_KEY") or os.getenv("MODEL_VIDEO_API_KEY")

def create_task(prompt, model="doubao-seedance-1-5-pro-251215", duration=5, ratio="16:9", resolution="720p"):
    """创建视频生成任务"""
    url = f"{API_BASE}/contents/generations/tasks"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    data = {
        "model": model,
        "content": [{"type": "text", "text": prompt}],
        "duration": duration,
        "ratio": ratio,
        "resolution": resolution,
        "generate_audio": True
    }
    response = requests.post(url, headers=headers, json=data)
    return response.json()

def query_task(task_id):
    """查询任务状态"""
    url = f"{API_BASE}/contents/generations/tasks/{task_id}"
    headers = {"Authorization": f"Bearer {API_KEY}"}
    response = requests.get(url, headers=headers)
    return response.json()

def wait_for_completion(task_id, timeout=300):
    """等待任务完成"""
    start = time.time()
    while time.time() - start < timeout:
        result = query_task(task_id)
        status = result.get("status")
        print(f"状态：{status}...", file=sys.stderr)
        if status == "succeeded":
            return result
        elif status == "failed":
            print(f"失败：{json.dumps(result, indent=2)}", file=sys.stderr)
            return None
        time.sleep(5)
    print("超时", file=sys.stderr)
    return None

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("-p", "--prompt", required=True, help="提示词")
    parser.add_argument("-m", "--model", default="doubao-seedance-1-5-pro-251215")
    parser.add_argument("-d", "--duration", type=int, default=5)
    parser.add_argument("-r", "--ratio", default="16:9")
    parser.add_argument("--resolution", default="720p")
    args = parser.parse_args()
    
    if not API_KEY:
        print("错误：需要设置 ARK_API_KEY 环境变量", file=sys.stderr)
        sys.exit(1)
    
    print(f"创建任务：{args.prompt}")
    result = create_task(args.prompt, args.model, args.duration, args.ratio, args.resolution)
    if "id" not in result:
        print(f"创建失败：{json.dumps(result)}", file=sys.stderr)
        sys.exit(1)
    
    task_id = result["id"]
    print(f"任务 ID: {task_id}")
    
    final = wait_for_completion(task_id)
    if final:
        video_url = final.get("content", {}).get("video_url")
        print(json.dumps({
            "task_id": task_id,
            "status": "succeeded",
            "video_url": video_url
        }, indent=2))
    else:
        sys.exit(1)

if __name__ == "__main__":
    main()
