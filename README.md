> **简体中文** | [English](./README.en.md)

# LUMIX S5 All-in-One `v1.2.1`

面向松下 Lumix DC-S5 / DC-S5D（原厂固件 `V2.90`）的开源模块化增强固件与 Luminol `S5P3` 兼容生态。

采用「统一底座 `S5___V30.bin` + 核心 `S5_MOD.BIN` + 8 个核心 `.S5P` 插件 + 可选 `MODS/` 扩展插件」架构。
全部功能开机默认关闭、纯内存运行，支持随时一键恢复原厂，拔卡即回纯净官方状态。

> ℹ️ **正式发布版 `v1.2.1` 安全刷机提示**  
> 本版本已通过全量离线门禁（54 保护区 Boot 完整性、7/7 篡改注入自检、182/182 静态红线守卫、48/48 ARMv7-A QEMU 回归、宿主机 Dual-33³ 单测与 9/9 LumiPrism 桌面端单测）。并非所有功能都经过完整实机验证，部分模块仍可能存在 Bug，请谨慎启用并先做小范围实拍测试。刷机前请确保电量 ≥ 50%、提前备好官方 `S5___V29.bin` 还原卡，更新期间切勿断电或拔卡；机内所有功能均在内存中运行，可随时「一键恢复全部原厂」或拔卡回退纯净官方状态。  
> 本项目基于宽松开源协议发布，欢迎社区开发者继续参与测试、反馈与贡献 PR。

> 🚫 **严禁混刷**：若机身此前刷过 Luminol 或其他第三方固件，切勿直接覆盖刷入。
> 请先刷回官方 `S5___V29.bin`（SHA-256：`b2ec4aeec209693b874df8dfdf11fc85b38fa4675b44ec554b7a167f430827e1`），并清理旧 SD 卡上的 `S5_MOD.BIN`、`S5_CC.CFG` 与 `MODS/`。

<p align="center">
  <img src="docs/screenshots/cc_overview_grid.png" alt="LumiPrism 光棱 v1.2.1 机内控制中心界面" width="920" />
</p>

---

## `v1.2.1` 正式版更新亮点

- **修复 AI 对焦与原厂模型同时失灵（P0）**：补全 CEVA-XM4 DSP 热切换后的完整重载时序（`CEVA_STOP 0x067977BC` → 写入 4 MiB 模型并刷低别名缓存 → `CEVA_START 0x067976FA` → 轮询启动完成并清 Pipe 3 忙标志 `0x08AA7B74` → **`CEVA_LOAD 0x0679782C`** 重载网络），同时将全部插件对焦模式判断地址修正为实锤真地址 **`0x090C946F`**（`3=MF`, `5/6=AF-C`），确保自定义 AI 模型与切回原厂默认模式均正常工作。
- **AI 主体过滤、多目标切换与 1.5s 记忆重捕 + 主体 AF/AE 优先**：在原厂主体对焦框 `0x090C663C` 与多区测光 AE 主体通道（`0x090C64C4` / `0x090C7970..0x090C7998` / `0x090C714C` + `0x090C723C`）基础上，新增严格双阈值过滤（默认入画 `0.62` / 保持 `0.48`，AFTUNE 三档可调）、几何畸形框剔除、同类 NMS（`IoU ≥ 0.45`）去重、中等置信度（`0.62–0.75`）2 帧防抖确认与最多 4 框干净显示；多主体默认锁最高置信度，强挑战者持续领先 `+0.10` 达 15 帧自动切换；主体短暂离画/遮挡保留 `1.5 秒 / 45 帧` 宽门控记忆，返回画面瞬间重捕。
- **连拍 5 档体系升级（含 12-bit 高速电子档与机械/EFC 极速档）**：
  - `0 关`：原厂 14-bit RAW+JPEG（AF-S 约 7 fps / AF-C 约 5 fps）
  - `1 均衡14b`：电子快门 `wait_vds -> 1`，全程保留 14-bit RAW+JPEG 零画质损失
  - `2 极速14b`：电子快门 `wait_vds -> 0`，全程保留 14-bit RAW+JPEG（实机 AF-S 均值 `7.93 fps`，较原厂 7.10 fps 提升约 11.7%）
  - `3 电快12b`：仅在电子快门高速连拍期间通过安全 2 参数 `GET_BITDEPTH (0x06520828)` 联动下游 `0x065207D8` DMA 打包自动切 **12-bit 读出**（实机 AF-S 均值 `9.37 fps`、峰值 **`10 fps`**；单拍、机械快门、高像素与视频保持 14-bit；**⚠️ 请务必搭配仅 JPEG，因 12-bit RAW 文件头仍写 14-bit 白电平会导致解 RAW 偏暗绿**）
  - `4 机EFC+电12b`：包含档位 3 全部电子优化，补齐电子前帘 EFC（`shutter=2`）识别与双机械延时位点（`0x06708B20` + `0x06708B3C`），移除机械/EFC `H` 档 1-VD 等待并将复位延时由 `50 ms` 安全缩至 `26 ms`（默认与 1–3 档保留原厂 50 ms）
  - **彻底解除 AF-C 连拍取景重启限速**：新增挂钩 `0x06736152 (bl 0x064A8150)` 解除 AF-C 第 2 张起强制回退单拍取景重启的路径，并修复 `0x067360E8` 保持锁泄漏问题，支持机械、EFC、电子快门与拨盘 II `H+` 全线提速
  - **真实 30 fps 抓拍**：受 IMX410 传感器 24MP 读出时钟硬件制约，全幅电子快门无法突破物理读出上限；需要真实 30 fps（18MP 仅 JPEG）时请开启 **6K 照片 260M 短 GOP 提速**
  - 内置实测算速脚本 `python3 tools/calc_burst_fps.py <照片目录>`，按 EXIF 毫秒时间戳自动分段统计真实 fps
- **重写机内安全格式化（彻底修复格式化卡死）**：打开「SD 卡安全格式化」后，相机执行格式化时仅白名单清空目标卡槽下的 `DCIM\`、`PRIVATE\`、`MISC\` 照片与视频目录，完整保留 `S5_MOD.BIN`、`S5_MODS\`、`MODS\`、`S5_CC.CFG`、`LUT\`、`S5_AF\` 等核心文件，并严格执行原厂完成协议（写进度 100%、调用 `0x063EA1EA` 刷新 FAT 缓存、触发完成回调、调用 `0x063EA800` 释放任务槽位），正常弹出格式化完成，不再卡死或需拔电池。
- **Luminol `S5P3` 第三方插件实测兼容 & `LUMIXLAB.S5P` 完整 USB-C 协议**：动态 UI 槽位扩容至 128 项 / 24 页（按需堆分配，0 Core BSS 增长），在 Docker ARMv7-A QEMU 中实测同时加载上游官方编译的 `mfasst.s5p`、`wm.s5p` 与新版 `LUMIXLAB.S5P` 全部 `status=0`；`LUMIXLAB.S5P` 升级为完整 USB-C PTP 协议（PID `0x2387` + `"DC-S9"` 影子伪装 + LUT 直传 `A:\LUT\` + 相册缩略图传输），标准安全底座开箱即用，无线 BLE/Wi-Fi 会优雅提示需独立实验性 NET 底座。

---

## `v1.2.0` 基础架构特性

- **启动与菜单流畅度重构**：引入查表 CRC32、增量单插件应用、`MENU_BG.BIN`/WAV 扫描缓存、OpenVG 上下文校验与单条带 `vgFinish()` 兜底，搭配 32 px 脏条带差量渲染（静止帧零上传），显著降低 GPU 上传量并根治偶发菜单卡住与半屏渲染。
- **竖排快捷选择与清爽交互**：所有 4 项以上选项支持按 `SET` 弹出原生风格纵向滚动列表直选；精简界面文案与冗余参数说明，操作更直观。
- **AI 对焦实机接管与防抖追踪重构**：开启自定义 AI 模式（1–10）时彻底关闭原厂硬件人脸检测与 Pipe 2，真正重启 CEVA-XM4 DSP 加载新权重，并通过 Focus-Window 后置钩子让识别框实际驱动相机对焦；内置双阈值置信度过滤、多主体高置信度优先、防跳变粘性锁定与 1 秒遮挡记忆。
- **完整中英文双语体验**：机内界面自动跟随相机语言切换简中/英文（可手动覆盖），涵盖全部 8 页菜单与 108 项 `DISP` 帮助说明。
- **流式 SD `.cube` 与高精度双 33³ LUT**：支持 `9³ / 17³ / 33³ / 65³` 自定义 `.cube` 流式加载，双 LUT 串联改用 12-bit Q4 双 33³ 算法，Log→Rec.709 均值误差较双 17³ 降低 67.7%。
- **AI 对焦模型与主体路由升级**：5 个 `v1.2` 专精模型（全主体、人眼人脸、动物飞鸟、交通车辆、远距小目标）独立发布于 [`lumix-s5-ai-af-models`](https://github.com/Lucas-Qh-Lai/lumix-s5-ai-af-models)，并已内置在 LumiPrism 桌面端默认自动同步。
- **Luminol `S5P3` 双向兼容**：内置 13 个可选单文件插件（默认关闭，含拍摄前自检 `PREFLIGHT.S5P`、AI 对焦微调 `AFTUNE.S5P` 及若干明确标注 `[实验]` 的探索性插件）。
- **胶片模拟 3 步上手**：进「色彩胶片」第 1 行切「胶片模拟」→ 选胶卷配方 → 调混合强度即可直出 JPEG，RAW 原片不受影响。
- **多项实机问题修复**：根治手持 9600 万参数丢失、Bank 0/1 缓存同步遗漏、旧版红线写与 OSD 字库误写，并修正桌面端官方 V2.90 哈希校验与 Windows 盘符根目录报错。

---

## 快速开始

| 场景 | 操作步骤 |
|---|---|
| **首次安装** | 1. 用 LumiPrism 桌面端将固件、插件与 AI 模型写入 SD 卡，插回相机**卡槽 1**<br>2. 关闭 Wi-Fi/蓝牙 → 切单拍 `S` + `P` 档 → 按住 `回放 ▶ + AF-ON` 开机进服务模式 → 连 USB-C 完成一次解锁<br>3. 保持开机拔掉 USB 线，在相机「设置 → 版本显示 → 版本更新」刷入（约 3 分钟） |
| **日常升级** | 直接用桌面端覆盖更新 `S5_MOD.BIN` 与 `S5_MODS/`，默认保留既有 `S5_CC.CFG` 与 `LUT/`，无需再连电脑 |
| **极简 LUT 直出** | 在机内第 8 页或桌面端一键套用「极简直出 LUT」预设，仅启用色彩插件 |

---

## 可选 `S5P3` 扩展插件（`A:\MODS\LIST.TXT`，默认关闭）

| 插件 | 类型 | 说明 |
|---|---|---|
| `PREFLIGHT.S5P` | 常规 | 100% 只读拍摄前自检诊断面板 |
| `AFTUNE.S5P` | 常规 | 实时微调 AI 置信度、平滑度与防抽搐释放票数，卸载自动还原 |
| `LIDAREYE.S5P` / `MFASST.S5P` | 常规 | DJI LiDAR 跟焦解锁 / 手动镜头半按放大辅助 |
| `CLEANSD.S5P` / `MENUKEY.S5P` / `PBBATCH.S5P` / `HELLO.S5P` | 常规 | 白名单清卡 / 自定义菜单热键 / 回放区间删图 / 示例插件 |
| `ARIA.S5P` / `HDRGM.S5P` / `ABFOCUS.S5P` / `RECMAG.S5P` / `LUMIXLAB.S5P` | **扩展/实验** | 近似 LogC3（非官方 ARRI 认证）、ISO HDR 增益图、AB 拉焦、录像放大探针、LUMIX Lab 完整 USB-C 协议（PID `0x2387` + DC-S9 影子伪装 + LUT/相册直传；无线 BLE/Wi-Fi 需独立 NET 底座） |

编译自定义 `S5P3` 插件：

```bash
.venv/bin/python tools/build_s5p3.py examples/hello_s5p3.c -o dist/MODS/MYMOD.S5P
```

---

## 配套仓库与开源协议

三个仓库均采用宽松商业友好且完全免责的开源协议：

| 项目 | 仓库 | 协议 |
|---|---|---|
| 固件与整合包 | [`Lucas-Qh-Lai/lumix-s5-all-in-one`](https://github.com/Lucas-Qh-Lai/lumix-s5-all-in-one) | MIT License |
| LumiPrism 桌面端 | [`Lucas-Qh-Lai/lumiprism`](https://github.com/Lucas-Qh-Lai/lumiprism) | MIT License |
| AI 对焦识别模型 | [`Lucas-Qh-Lai/lumix-s5-ai-af-models`](https://github.com/Lucas-Qh-Lai/lumix-s5-ai-af-models) | Apache License 2.0 |

---

## 文档导航

- [更新日志](CHANGELOG.md) · [安装与升级指南](docs/INSTALL_GUIDE.md) · [功能互斥与兼容说明](docs/CONFLICT_MATRIX.md) · [真机验收清单](docs/REAL_CAMERA_TEST_GUIDE.md) · [开发者架构手册](docs/DEVELOPER_ARCHITECTURE.md)

## 免责声明与致谢

本项目与松下官方无任何关联，刷机前请确保电池电量 ≥ 50% 且全程不断电、不拔卡。
使用本项目即表示您理解并自行承担一切硬件、数据与保修风险。

致谢 `LumiMod/Luminol`、`LumiMod/LumixTool`、`rileydeacon/s5-unlocker`、`GialliDev`、`CeciliaSong/Luminol-S5D`、`shejicat`、`lifewxy`、`huaimin233`、`mide233`、`williamwu1234` 等社区开源贡献者。
