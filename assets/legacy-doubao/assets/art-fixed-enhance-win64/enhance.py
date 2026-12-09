"""Fixed ART 1.26.10 enhancement, matching the approved panel's full export."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from PIL import Image, ImageCms, ImageOps

ROOT = Path(__file__).resolve().parent
ARP = ROOT / 'preset' / 'fixed.arp'
ENGINE = ROOT / 'engine'
APPROVED_HASHES = {
    'fixed.arp': '511e2747e7ac07f5ea951bd0247a564acb21fec965197ac49fac856318ef084e',
    'fixed.json': '15065c7854efb5729a2f1e93ecb4bf414a67a181846282eeb5b127daba28773b',
}


def enhance(source, output):
    start = time.perf_counter()
    source, output = source.resolve(), output.resolve()
    if output.suffix.lower() != '.png':
        raise ValueError('Output must have a .png extension.')
    if source == output or output.exists():
        raise ValueError('Output already exists. Choose a new filename; originals are never overwritten.')
    if source.stat().st_size > 80 * 1024 * 1024:
        raise ValueError('Input exceeds 80 MB.')
    for name, expected in APPROVED_HASHES.items():
        if hashlib.sha256((ROOT / 'preset' / name).read_bytes()).hexdigest() != expected:
            raise ValueError('The locked preset was modified. Restore it from the original ZIP.')
    if sys.platform != 'win32' or not (ENGINE / 'ART-cli.exe').is_file():
        raise ValueError('This package requires Windows x64 and its bundled ART engine.')

    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
    with tempfile.TemporaryDirectory(prefix='art-fixed-enhance-') as tmp:
        work = Path(tmp)
        # Match the existing panel: EXIF orientation -> embedded ICC to sRGB ->
        # 8-bit RGB PNG -> original-resolution ART -> unchanged alpha channel.
        with Image.open(source) as src:
            if src.format not in ('JPEG', 'PNG', 'WEBP', 'TIFF'):
                raise ValueError('Supported inputs: JPG, PNG, WebP and TIFF.')
            if src.width * src.height > 50_000_000:
                raise ValueError('Input exceeds 50 megapixels.')
            src.load()
            im = ImageOps.exif_transpose(src)
            has_alpha = 'A' in im.getbands() or 'transparency' in im.info
            alpha = im.convert('RGBA').getchannel('A') if has_alpha else None
            icc = im.info.get('icc_profile')
            rgb = im.convert('RGB')
            if icc:
                color_source = im if im.mode in ('RGB', 'CMYK', 'LAB') else rgb
                try:
                    rgb = ImageCms.profileToProfile(
                        color_source, ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                        ImageCms.createProfile('sRGB'), outputMode='RGB')
                except Exception as exc:
                    raise ValueError('Invalid color profile. Please save the input as sRGB first.') from exc
            size = rgb.size
            rgb.save(work / 'input.png', icc_profile=srgb)
        for name in ('settings', 'cache'):
            (work / name).mkdir()
        env = os.environ.copy()
        env.update(ART_SETTINGS=str(work / 'settings'), ART_CACHE=str(work / 'cache'),
                   OMP_NUM_THREADS=str(min(8, os.cpu_count() or 4)))
        target = work / 'result.png'
        command = [str(ENGINE / 'ART-cli.exe'), '-q', '-a', '-o', str(target),
                   '-p', str(ARP), '-n', '-b8', '-c', str(work / 'input.png')]
        process = subprocess.run(command, cwd=ENGINE, env=env, capture_output=True,
                                 timeout=180, creationflags=subprocess.CREATE_NO_WINDOW)
        if process.returncode or not target.is_file():
            detail = (process.stdout + process.stderr).decode('utf-8', errors='replace')[-3000:]
            raise RuntimeError('ART failed: ' + detail)
        with Image.open(target) as rendered:
            rendered.load()
            if rendered.size != size:
                raise RuntimeError('Unexpected output dimensions.')
            if alpha is not None:
                result = rendered.convert('RGBA')
                result.putalpha(alpha)
                result.save(target, icc_profile=rendered.info.get('icc_profile', srgb))
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('xb') as destination:
            destination.write(target.read_bytes())
    return dict(ok=True, output=str(output), width=size[0], height=size[1],
                alpha_preserved=has_alpha, seconds=round(time.perf_counter() - start, 2),
                engine='ART 1.26.10', preset='approved-20261030-163202',
                pipeline='srgb8-exif-alpha-v1', resized=False)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True, help='Input image path')
    parser.add_argument('--output', type=Path, required=True, help='New output PNG path')
    args = parser.parse_args()
    try:
        print(json.dumps(enhance(args.input, args.output), ensure_ascii=False))
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(json.dumps(dict(ok=False, error=str(exc)), ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
