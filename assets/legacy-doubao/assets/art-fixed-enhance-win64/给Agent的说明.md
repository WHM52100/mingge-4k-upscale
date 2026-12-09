# 固定画质增强模块 · Windows x64

这是可离线调用的功能包，不是 Skill。请将整包作为后续 Skill 的运行资源，原样复用增强程序和预设，不需要重写算法，也不需要界面。

## 唯一调用入口

先完整解压 ZIP，在 Windows 的 PowerShell 中执行（将路径替换为实际路径）：

```powershell
& 'D:\工具\art-fixed-enhance-win64\enhance.cmd' --input 'D:\图片\原图.jpg' --output 'D:\图片\增强结果.png'
```

Agent 也可不经过 shell，直接以参数数组调用：

```text
<包目录>/runtime/python.exe
<包目录>/enhance.py
--input
<输入图片的绝对路径>
--output
<新建输出 PNG 的绝对路径>
```

成功：退出码 0，标准输出一行 UTF-8 JSON，`ok=true`，包含输出路径、宽高和耗时。
失败：非零退出码；处理错误输出 JSON 至标准错误。命令用法错误由 argparse 输出帮助。
批量图片可逐张调用同一入口。不要在增强结果上重复处理；每次从原图开始。

## 已锁定的参数

用户已确认原文件 `清晰图片_20261030_163202_6c58.json` 和同名 `.arp`。
它们以原始字节保存为 `preset/fixed.json` 和 `preset/fixed.arp`。

| 参数 | 固定值 |
|---|---:|
| 纹理增强 | 1 |
| 局部清晰度 | 15 |
| 去雾面板强度 | 10 |
| 锐化 | 100 |
| 对比度 | 0（此模块关闭） |
| 锐化半径 | 0.6 |
| 锐化对比阈值 | 20 |
| 纹理细节阈值 | 0.2 |
| 纹理迭代次数 | 1 |

去雾采用亮度模式，ART 强度曲线高度 0.55，Depth=25、Blackpoint=0。锐化采用 USM。
ARP 文件包含其他精确设置，是引擎实际读取的唯一预设。程序验证 ARP 和 JSON 的 SHA-256，若被改动就报错。
没有调参、预设覆盖或控制面板入口。不要将这些数字解释为 Camera Raw 参数。

## 与现有面板保持一致

固定 ART 1.26.10 / ARP 1045。使用原尺寸导出的处理流程：

输入 → 校正 EXIF 方向 → 按内嵌 ICC 转为 8 位 sRGB → ART 读取固定 ARP → 恢复原透明通道 → 输出 PNG。

处理后尺寸等于方向校正后的输入尺寸。此模块只做清晰增强，不负责 4K 放大、不生成或补画细节、不调用 PS、不上传图片。若将来与放大模块组合，处理顺序由上层 Skill 决定；更改顺序会改变观感。

支持 JPG / PNG / WebP / TIFF；单张不超过 80 MB、5000 万像素。保留透明度，不保留所有 EXIF 等附加元数据。高位深输入沿用原面板逻辑转换至 8 位，不用于高位深母版流程。动画/多页文件只取第一帧/页。
输出必须使用 `.png`，不覆盖已有文件，不改原图。临时处理文件自动清理；运行设置与缓存独立于系统 ART。

## 环境与文件

- `engine/`：完整官方 ART 便携发行版及依赖。只调用 `ART-cli.exe`，无需打开 ART 图形界面；不要单独抽走该 EXE。
- `runtime/`：Python 3.12.10 Windows x64 嵌入式运行时、Pillow 12.2.0 和随包许可。无需安装 Python 或 pip。
- `enhance.py` / `enhance.cmd`：固定处理入口。
- `preset/`：原样保留的已确认参数。
- `sources/`：ART 对应版本源码，保留供分享时使用。
- `SHA256SUMS.json`：包内文件校验清单。

解压后处理可离线运行，不需要管理员权限。仅适用于 Windows x64。Agent 必须能调用本机程序、读写本机文件；仅上传 ZIP 给一个没有本地执行权限的聊天/云端 Agent，并不能执行此程序。
若豆包在 Linux/macOS 沙箱里封装，可以读取文件组织 Skill，但不能直接运行这里的 Windows EXE。跨平台版本需换对应平台引擎和运行时，并重新验证，不应宣称本包已跨平台。

## 开源组件

ART 保留原发行包全部许可；对应源码在 `sources/ART-1.26.10.tar.xz`，来源 https://github.com/artraweditor/ART/releases/tag/1.26.10 。ART 为 GPL-3.0-or-later，各依赖按其随附许可分发。
Python 来源 https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip ，许可在 `runtime/LICENSE.txt`。
Pillow 12.2.0 来自官方 PyPI 发布，许可在 `runtime/pillow-12.2.0.dist-info/licenses/`。
分享时保留许可、源码和本说明。新增调用脚本与本说明按 `WRAPPER-LICENSE.txt` 的 MIT 许可提供。
