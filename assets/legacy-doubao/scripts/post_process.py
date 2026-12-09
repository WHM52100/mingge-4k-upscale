#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""明哥4K高清放大（豆包分支）- 后处理编排脚本。

子命令：
  size  按原图宽高比、所选模型的总像素约束与分辨率档位，计算生成宽高。
  run   将生成图长边等比缩放至 4096，再调用 assets 内固定 ART 画质增强包，输出成品 PNG。

本脚本须用画质增强包自带的运行时执行（自带 Pillow，无需系统 Python）：
  <skill>/assets/art-fixed-enhance-win64/runtime/python.exe post_process.py ...
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
ENHANCE_DIR = ROOT / 'assets' / 'art-fixed-enhance-win64'
ENHANCE_PY = ENHANCE_DIR / 'enhance.py'
RUNTIME_PYTHON = ENHANCE_DIR / 'runtime' / 'python.exe'

TARGET_LONG_EDGE = 4096

# 约束来源：火山方舟官方《图片生成 API》文档（2026-10 核实）。
# min_px/max_px 为单张总像素（宽×高）上下限；tiers 为该模型支持的长边档位。
MODELS = {
    'seedream_5.0_pro': {
        'min_px': 921600, 'max_px': 4624220,
        'tiers': {'1K': 1024, '1.5K': 1536, '2K': 2048}, 'auto': '2K',
    },
    'seedream_4.5': {
        'min_px': 3686400, 'max_px': 16777216,
        'tiers': {'2K': 2048, '4K': 4096}, 'auto': '4K',
    },
}
GENERIC = {
    'min_px': None, 'max_px': None,
    'tiers': {'1K': 1024, '2K': 2048, '4K': 4096}, 'auto': '4K',
}


def even(value):
    """取最接近的偶数像素，至少为 2。"""
    n = int(round(value))
    n = max(2, n - (n % 2))
    return n


def calc_size(image_path, model, tier):
    with Image.open(image_path) as im:
        im = ImageOps.exif_transpose(im)
        src_w, src_h = im.size
    spec = MODELS.get(model, GENERIC)
    if tier == 'auto':
        tier = spec['auto']
    if tier not in spec['tiers']:
        # 指定档位模型不支持时，回退到该模型最大档。
        tier = spec['auto']
    long_edge = spec['tiers'][tier]

    ratio = src_w / src_h
    if src_w >= src_h:
        w, h = long_edge, long_edge / ratio
    else:
        w, h = long_edge * ratio, long_edge
    w, h = even(w), even(h)

    area = w * h
    if spec['max_px'] and area > spec['max_px']:
        k = math.sqrt(spec['max_px'] / area)
        w, h = even(w * k), even(h * k)
    if spec['min_px'] and w * h < spec['min_px']:
        k = math.sqrt(spec['min_px'] / (w * h))
        w, h = even(w * k), even(h * k)
    # 偶数取整可能造成少量偏差，逐 2 像素兜底至严格满足约束。
    if spec['max_px']:
        while w * h > spec['max_px']:
            if w >= h:
                w -= 2
            else:
                h -= 2
    if spec['min_px']:
        while w * h < spec['min_px']:
            if w <= h:
                w += 2
            else:
                h += 2

    return {
        'ok': True, 'source_width': src_w, 'source_height': src_h,
        'model': model, 'tier': tier, 'width': w, 'height': h,
        'pixels': w * h, 'long_edge': max(w, h),
    }


def run_pipeline(input_path, output_path, workdir):
    input_path = input_path.resolve()
    output_path = output_path.resolve()
    if output_path.suffix.lower() != '.png':
        raise ValueError('成品输出必须使用 .png 扩展名。')
    if output_path.exists():
        raise ValueError('输出文件已存在，增强模块禁止覆盖，请换一个新文件名。')
    if not ENHANCE_PY.is_file() or not RUNTIME_PYTHON.is_file():
        raise FileNotFoundError('未找到 assets 内固定画质增强包，资源可能被移动或删除。')

    own_workdir = workdir is None
    tmp = Path(workdir) if workdir else Path(tempfile.mkdtemp(prefix='mg-4k-'))
    tmp.mkdir(parents=True, exist_ok=True)
    scaled = tmp / 'scaled_4096.png'
    try:
        with Image.open(input_path) as src:
            src = ImageOps.exif_transpose(src)
            src.load()
            has_alpha = 'A' in src.getbands() or 'transparency' in src.info
            im = src.convert('RGBA') if has_alpha else src.convert('RGB')
            w, h = im.size
            cur_long = max(w, h)
            if cur_long != TARGET_LONG_EDGE:
                if w >= h:
                    nw, nh = TARGET_LONG_EDGE, even(TARGET_LONG_EDGE * h / w)
                else:
                    nh, nw = TARGET_LONG_EDGE, even(TARGET_LONG_EDGE * w / h)
                resample = getattr(Image, 'LANCZOS', Image.Resampling.LANCZOS)
                im = im.resize((nw, nh), resample)
            im.save(scaled, format='PNG')
            scaled_size = im.size

        command = [str(RUNTIME_PYTHON), str(ENHANCE_PY),
                   '--input', str(scaled), '--output', str(output_path)]
        creationflags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        proc = subprocess.run(command, capture_output=True,
                              creationflags=creationflags, timeout=300)
        if proc.returncode != 0 or not output_path.is_file():
            detail = (proc.stdout + proc.stderr).decode('utf-8', errors='replace')[-3000:]
            raise RuntimeError('固定画质增强失败：' + detail)

        with Image.open(output_path) as final:
            fw, fh = final.size
        return {
            'ok': True, 'output': str(output_path),
            'scaled_width': scaled_size[0], 'scaled_height': scaled_size[1],
            'final_width': fw, 'final_height': fh,
            'alpha_preserved': has_alpha, 'enhance': 'ART-fixed-approved-20261030',
        }
    finally:
        if own_workdir:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)

    p_size = sub.add_parser('size', help='计算生成宽高')
    p_size.add_argument('--image', type=Path, required=True)
    p_size.add_argument('--model', default='seedream_5.0_pro')
    p_size.add_argument('--tier', default='auto')

    p_run = sub.add_parser('run', help='缩放4096并调用固定画质增强')
    p_run.add_argument('--input', type=Path, required=True)
    p_run.add_argument('--output', type=Path, required=True)
    p_run.add_argument('--workdir', type=Path, default=None)

    args = parser.parse_args()
    try:
        if args.command == 'size':
            result = calc_size(args.image, args.model, args.tier)
        else:
            result = run_pipeline(args.input, args.output, args.workdir)
        print(json.dumps(result, ensure_ascii=False))
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}, ensure_ascii=False),
              file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
