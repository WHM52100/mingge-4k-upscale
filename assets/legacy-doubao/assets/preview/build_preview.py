"""Build an offline, self-contained before/after image comparison HTML."""
import argparse
import base64
import ctypes
import hashlib
import io
import json
import sys
import winreg
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILL_ROOT = ROOT.parents[1]
PROTOCOL = 'mg-folder'
PREVIEW_FILENAME = '成品对比预览.html'
HIDDEN_DIR_NAME = '.preview'
PREVIEW_MARKER = 'id="image-data"'
FILE_ATTRIBUTE_HIDDEN = 0x02


def default_output():
    """固定输出位置：skill 目录下的隐藏目录，全局唯一。"""
    return SKILL_ROOT / HIDDEN_DIR_NAME / PREVIEW_FILENAME


def hide_path(path):
    """给目录/文件追加 Windows 隐藏属性（保留已有属性）。"""
    get_attrs = ctypes.windll.kernel32.GetFileAttributesW
    set_attrs = ctypes.windll.kernel32.SetFileAttributesW
    existing = get_attrs(str(path))
    if existing == -1:
        existing = 0
    set_attrs(str(path), existing | FILE_ATTRIBUTE_HIDDEN)


def image_data(path):
    content = path.read_bytes()
    if content.startswith(b'\xff\xd8\xff'):
        mime = 'image/jpeg'
    elif content.startswith(b'\x89PNG\r\n\x1a\n'):
        mime = 'image/png'
    elif content[:4] == b'RIFF' and content[8:12] == b'WEBP':
        mime = 'image/webp'
    else:
        raise ValueError(f'Unsupported image: {path.name}. Use JPG, PNG or WebP.')
    return {'src': f'data:{mime};base64,' + base64.b64encode(content).decode('ascii'),
            'sha256': hashlib.sha256(content).hexdigest()}


def resized_before_data(before_path, target_w, target_h):
    """把原图等比缩放到成品精确宽高后编码为 PNG（仅用于预览，不改原文件）。"""
    from PIL import Image
    with Image.open(before_path) as im:
        has_alpha = im.mode in ('RGBA', 'LA') or (
            im.mode == 'P' and 'transparency' in im.info)
        im = im.convert('RGBA' if has_alpha else 'RGB')
        im = im.resize((target_w, target_h), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format='PNG')
    content = buf.getvalue()
    return {'src': 'data:image/png;base64,' + base64.b64encode(content).decode('ascii'),
            'sha256': hashlib.sha256(content).hexdigest()}


def protocol_uri(folder):
    token = base64.urlsafe_b64encode(str(folder).encode('utf-8')).decode('ascii').rstrip('=')
    return f'{PROTOCOL}://{token}'


def ensure_protocol(python_exe, launcher):
    """注册当前用户级自定义协议（无需管理员），幂等。"""
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf'Software\Classes\{PROTOCOL}') as key:
        winreg.SetValueEx(key, '', 0, winreg.REG_SZ, 'URL: Mingge Folder Protocol')
        winreg.SetValueEx(key, 'URL Protocol', 0, winreg.REG_SZ, '')
        with winreg.CreateKey(key, r'shell\open\command') as cmd_key:
            winreg.SetValue(cmd_key, '', winreg.REG_SZ,
                            f'"{python_exe}" "{launcher}" "%1"')


def cleanup_old_previews(folder, keep):
    """删除同目录下本技能生成的旧预览 HTML，保留本次输出；不碰其他文件。"""
    removed = []
    for html in folder.glob('*.html'):
        if html.resolve() == keep.resolve():
            continue
        try:
            text = html.read_text(encoding='utf-8', errors='ignore')
        except OSError:
            continue
        if PREVIEW_MARKER in text:
            html.unlink()
            removed.append(html.name)
    return removed


def build(before, after, output=None, folder=None):
    before, after = before.resolve(), after.resolve()
    folder = Path(folder).resolve() if folder else after.parent
    if not folder.is_dir():
        raise ValueError('Folder does not exist.')
    if output is None:
        output = default_output()
    output = output.resolve()
    if output.suffix.lower() != '.html':
        raise ValueError('Output must use the .html extension.')
    overwritten = output.exists()

    launcher = ROOT / 'folder_launcher.py'
    runtime_python = ROOT.parent / 'art-fixed-enhance-win64' / 'runtime' / 'python.exe'
    python_exe = runtime_python if runtime_python.is_file() else Path(sys.executable)
    ensure_protocol(python_exe, launcher)

    from PIL import Image
    with Image.open(after) as finished:
        target_w, target_h = finished.size
    with Image.open(before) as original:
        orig_w, orig_h = original.size
    payload = json.dumps({
        'before': resized_before_data(before, target_w, target_h),
        'after': image_data(after),
        'beforeOriginalSize': [orig_w, orig_h],
    }, separators=(',', ':')).replace('<', '\\u003c')
    folder_payload = json.dumps({
        'folderPath': str(folder),
        'folderProtocolUri': protocol_uri(folder),
        'folderFileUri': folder.as_uri() + '/',
        'afterFileUri': after.as_uri(),
        'afterName': after.name,
    }, separators=(',', ':')).replace('<', '\\u003c')

    template = (ROOT / 'template.html').read_text(encoding='utf-8')
    page = (template.replace('__IMAGE_DATA__', payload)
            .replace('__FOLDER_DATA__', folder_payload))
    output.parent.mkdir(parents=True, exist_ok=True)
    hide_path(output.parent)
    with output.open('w', encoding='utf-8') as stream:
        stream.write(page)

    removed = cleanup_old_previews(folder, output)
    return {'ok': True, 'html': str(output), 'self_contained': True,
            'afterBytesPreserved': True,
            'beforeResizedTo': [target_w, target_h],
            'protocol': PROTOCOL,
            'folder': str(folder), 'overwritten': overwritten,
            'hidden': True, 'removedOldPreviews': removed}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', required=True, type=Path, help='Original image')
    parser.add_argument('--after', required=True, type=Path, help='Finished image')
    parser.add_argument('--output', type=Path, default=None,
                        help='HTML path (default: fixed file in the finished-image folder)')
    parser.add_argument('--folder', type=Path, default=None,
                        help='Finished image folder (defaults to the after image folder)')
    args = parser.parse_args()
    try:
        print(json.dumps(build(args.before, args.after, args.output, args.folder),
                         ensure_ascii=True))
    except (OSError, ValueError) as exc:
        parser.exit(1, f'Error: {exc}\n')
