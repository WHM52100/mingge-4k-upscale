# -*- coding: utf-8 -*-
"""mg-folder:// 自定义协议处理器。

浏览器把形如 mg-folder://<urlsafe-base64(目录路径)> 的完整 URL 作为唯一参数传入，
本脚本解码后用 Windows 资源管理器打开该目录。
"""
import base64
import os
import sys
from pathlib import Path


def decode_target(raw):
    marker = '://'
    payload = raw.split(marker, 1)[1] if marker in raw else raw
    payload = payload.strip('/').replace('%3D', '=')
    padding = '=' * (-len(payload) % 4)
    data = base64.urlsafe_b64decode(payload + padding)
    return data.decode('utf-8')


def main():
    if len(sys.argv) < 2:
        return 1
    try:
        target = Path(decode_target(sys.argv[1]))
        if target.is_dir():
            os.startfile(str(target))  # 对目录即打开资源管理器
            return 0
        return 2
    except Exception:
        return 3


if __name__ == '__main__':
    raise SystemExit(main())
