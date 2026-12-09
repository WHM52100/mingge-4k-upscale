# 明哥的高清放大

图片一键 4K 高清放大 Skill。上传一张图片，说「用慧明的4K高清放大」即可自动处理。

基于原图做 AI 高清重绘，再用本地 ART 引擎的固定预设增强画质，输出 PNG 成品和可交互的前后对比页。原图内容、构图、比例、风格保持不变，只提升清晰度与细节质感。

## 效果流程

```
原图 → AI 高清重绘（宿主生图能力）→ LANCZOS 2 倍缩放 → ART 固定预设增强 → PNG + 对比页
```

## 快速开始

### 1. 克隆

```bash
git clone https://github.com/<你的用户名>/明哥的高清放大.git
```

> 仓库使用 Git LFS 存储引擎文件，克隆前请确保已安装 [Git LFS](https://git-lfs.github.com/)，否则引擎文件会是空的指针。

### 2. 放到技能目录

把 `mingge-4k-upscale/` 整个目录复制到你的 Agent 技能目录：

- **豆包**：`C:\Users\<用户名>\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.user_skills\`
- **WorkBuddy**：`C:\Users\<用户名>\.workbuddy\skills\`

### 3. 自检

```powershell
& '<技能目录>\mingge-4k-upscale\launch.cmd' doctor
```

四项必须全部 `passed`：`offline_processing_test` / `alpha_test` / `no_overwrite_test` / `preview_build_test`。

### 4. 核实生图能力

`doctor` 此时返回 `"ready": false` 是**正常的**——表示后处理自检通过，但还没确认生图能力。

Agent 需要实际核实自己具备**参考图编辑 / 图生图**能力（只有文生图不算），然后写一个记录文件：

```json
{
  "host": "实际宿主名称",
  "image_edit": true,
  "result_access": true,
  "provider": "实际工具名或接口提供商",
  "evidence": "实际核实依据"
}
```

再跑：

```powershell
& '<技能目录>\mingge-4k-upscale\launch.cmd' doctor --capabilities '<记录文件路径>'
```

### 5. 使用

上传一张图片，说：

> **用慧明的4K高清放大**

## 环境要求

| 项目 | 要求 |
|---|---|
| 操作系统 | **Windows x64**（本包仅内置该平台资源） |
| 生图能力 | 宿主需具备参考图编辑 / 图生图能力，或接入自备生图 API |
| 程序执行 | 宿主需允许运行本地程序 |
| Python | **不需要**——包内自带 Python 3.12 + Pillow 运行时 |

macOS / Linux 需按 `assets/resources.json` 中的官方地址与 SHA-256 自行补下载资源。

## 目录结构

```
mingge-4k-upscale/
├── SKILL.md                    技能主定义（触发规则、处理流程、交付口径）
├── launch.cmd / launch.sh      启动器（Windows / Unix）
├── scripts/
│   ├── pipeline.py             处理内核：缩放 → ART 增强 → 透明通道 → 对比页
│   └── bootstrap.py            平台探测、离线资源解包、完整性校验
├── assets/
│   ├── preview/template.html   午夜蓝滑动对比页（滚轮缩放、拖动平移、全屏）
│   ├── resources.json          跨平台资源官方地址与 SHA-256
│   └── legacy-doubao/          豆包专用分支（seedream 模型链 + 4096 规则）
│       └── assets/art-fixed-enhance-win64/
│           ├── engine/         ART 1.26.10 引擎（386MB，LFS）
│           ├── runtime/        自带 Python 3.12 + Pillow（36MB，LFS）
│           ├── preset/         锁定增强预设（哈希校验，改动即报错）
│           └── sources/        ART 源码包（GPL-3.0 要求）
├── references/
│   ├── install.md              安装适配说明
│   ├── providers.md            生图能力适配规则
│   └── upscale-prompt.txt      固定重绘提示词（禁止修改）
├── agents/openai.yaml          Agent 接口声明
├── MANIFEST.sha256.json        全文件完整性清单（2470 条）
├── 安装说明.txt
├── 验证说明.md
└── 第三方资源说明.md
```

## 处理规格

- **放大倍数**：生成图宽高各 ×2（LANCZOS 重采样，非二次 AI 超分）
- **增强引擎**：ART 1.26.10，固定锁定预设（纹理增强 + 局部对比 + 去雾 + 锐化）
- **硬限制**：5000 万像素 / 80 MiB 输入
- **透明通道**：完整保留，原图含 alpha 时成品也含
- **原图保护**：禁止覆盖任何已有文件，源文件处理后哈希复核

## 验证范围

Windows x64 实机验证通过：

- 通用流程按生成图实际宽高各乘 2，含奇数宽高
- 输出 PNG、保留透明通道、原文件不变
- 拒绝覆盖已有文件、拒绝被修改的增强预设
- 校正 EXIF 方向；超五千万像素提前拒绝
- 对比页内嵌成品原字节，比例不一致时拒绝拉伸伪造对齐

未验证：任何平台的付费生图任务。首次实际生图成功后才能标记端到端通过。

## 第三方许可

本包内置 **ART 1.26.10**（[artraweditor/ART](https://github.com/artraweditor/ART)），许可为 **GPL-3.0-or-later**。

二次分发时**必须保留**：

- `assets/legacy-doubao/assets/art-fixed-enhance-win64/engine/LICENSE.txt`
- `assets/legacy-doubao/assets/art-fixed-enhance-win64/WRAPPER-LICENSE.txt`
- `assets/legacy-doubao/assets/art-fixed-enhance-win64/sources/ART-1.26.10.tar.xz`
- `runtime/` 目录内的 Python 与 Pillow 许可证

不得单独抽走 ART 的 EXE/CLI 或删除运行依赖。

包内不含任何 API 密钥、账号、生成额度或私人图片。

## 免责声明

本技能不能赋予宿主缺失的生图或程序执行权限。缺少图生图工具、无法执行程序、系统动态库不兼容、只读沙箱等情况都可能导致无法安装——Agent 应如实告知原因，不应假装成功。

生图费用遵循你所使用的生图平台。
