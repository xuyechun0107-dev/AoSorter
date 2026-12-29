<div align="center">
  <img src="https://sorter.aoke.work/logo.svg" width="88" alt="AoSorter">
  <h1>AoSorter</h1>
  <p>在电脑上整理 iPhone 和 iPad 主屏幕。先看效果，再决定是否写入设备。</p>
  <p><a href="https://sorter.aoke.work/"><strong>官网与下载</strong></a> · <a href="https://sorter.aoke.work/#windows">Windows 安装说明</a> · <a href="android/">Android 桌面</a> · <a href="#从源码运行">从源码运行</a> · <a href="#english">English</a></p>
</div>

把常用应用留在手边，把其他应用按颜色或用途放进文件夹。AoSorter 在电脑上显示多页主屏幕，你可以拖动应用、交换整组图标，或锁定已经排好的页面，再比较不同方案。

[![在 AoSorter 中选择渐变起始色并预览同色文件夹](https://sorter.aoke.work/colors052.webp)](https://sorter.aoke.work/)

> **使用许可** · 本项目公开源码，禁止 Anthropic 及其直接或间接控制的实体使用。详见 [许可证](LICENSE)。

**Android 手机**可使用独立的 [AoSorter 桌面 0.2.7](android/README.md)。它在手机上离线分类、预览和整理应用，保留原厂桌面布局。可先试用，再决定是否设为默认桌面。下文介绍电脑版。

## 第一次使用

1. 在 [AoSorter 官网](https://sorter.aoke.work/) 选择 Windows x64、Apple 芯片 Mac 或 Intel Mac。官网也提供操作演示和连接故障排查。
2. **先用示例布局试排。** 试着把蓝色设为渐变起点，切换平铺和同色入夹，观察标星应用如何排在所属文件夹后面。
3. 连接自己的设备时，先用 USB 解锁并确认信任。Windows 需要 Apple 移动设备服务。已配对且能被发现的设备也可通过 Wi-Fi 读取。
4. 给原布局保存一份有名字的备份。逐页检查 Dock、组件和锁定页，确认后再写入。写入过程中请保持连接。

> **布局备份只保存图标排列，不能恢复应用数据。** 系统版本、缺失的应用和组件都可能影响还原结果。Windows 0.0.52 的写入与恢复验证使用模拟设备，建议先预览，并另行保留完整设备备份。

## 可以怎么整理

| 想达到的效果 | 操作 |
| --- | --- |
| 保留习惯的首页 | 保留首屏或锁定指定页，只调整其余页面。自定义首屏时可把系统文件夹上限设为 0–3 个。 |
| 做一条跨页渐变 | 选择起始色，按色相和明度排序。标星应用参与排序，同色入夹时留在夹外。 |
| 调整整组应用 | 将文件夹和旁边的应用组合起来，拖动交换或插入。iPad 可切换横竖屏预览。 |
| 比较几种方案 | 按设备保存、命名和预览布局。命名过的自动备份会避开自动清理，清空名称后恢复常规清理。 |

<details>
<summary>查看文件夹操作和备份演示</summary>

![文件夹组合、交换与插入](https://sorter.aoke.work/folders052.webp)

![备份命名与预览](https://sorter.aoke.work/backup052.webp)

</details>

## 从源码运行

此仓库以桌面版 **0.0.52** 为起点，包含共享布局逻辑、桌面界面、设备连接、测试和 Windows 打包工具。以下步骤使用 Python 3.12。Windows 还需 .NET Framework 4.8 和 Edge WebView2 Runtime。

**Windows PowerShell**

```powershell
git clone https://github.com/xuyechun0107-dev/AoSorter.git
cd AoSorter
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-windows.txt
.\.venv\Scripts\python.exe run_tests.py
.\.venv\Scripts\python.exe src\main.py
```

**macOS**

```bash
git clone https://github.com/xuyechun0107-dev/AoSorter.git
cd AoSorter
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-desktop.txt
.venv/bin/python src/main.py
```

本次公开的源码快照在 Windows 上验证。macOS 提供源码运行方式，未包含官方签名和公证流程。Windows x64 在干净的工作副本中运行 `build-win.cmd` 可生成本地安装包，输出位于 `dist/`。自行构建的版本不具备官方发布签名。源码版使用中性网格图标，本文引用的官网标志和演示仅用于展示，不随源码分发。

## 开发与隐私

- [布局模型](src/core.py) 和 [排列算法](src/scenes.py) 负责页面、文件夹、颜色与布局校验。[桌面入口](src/main.py) 通过 pywebview 连接 [前端](src/ui) 和 [设备层](src/device.py)。
- [测试](tests) 使用模拟布局。`run_tests.py` 隔离用户目录并替换设备发现接口。提交修改前请运行它。单独的界面测试还需 Playwright 和相应浏览器。
- 设置与布局备份保存在本机。按需查询分类时会向 Apple 查询应用标识，检查更新和提交反馈时会访问官网。请勿在公开 Issue 中粘贴设备标识、配对文件、原始备份或包含隐私的截图。
- 欢迎提交 [Issue](https://github.com/xuyechun0107-dev/AoSorter/issues) 和 Pull Request。请附上系统版本、设备类型、复现步骤和预期效果，优先用示例数据复现。

## English

AoSorter is a desktop organizer for iPhone and iPad Home Screens. Preview layouts, sort apps by color or category, lock pages and keep named layout backups. Start with the demo and back up your layout before writing to a device. Layout backups do not include app data.

The separate [Android launcher](android/README.md) runs on the phone and organizes apps offline. It keeps its own layout and leaves the manufacturer's launcher unchanged.

[Official downloads and visual guides](https://sorter.aoke.work/) · [Report an issue](https://github.com/xuyechun0107-dev/AoSorter/issues)

**License.** The [AoSorter Source-Available License 1.0](LICENSE) prohibits use by or on behalf of Anthropic, PBC and entities it controls. Do not supply the software to them. This is a source-available license, not an OSI-approved open source license.

## 许可

项目采用 [AoSorter Source-Available License 1.0](LICENSE)。Anthropic, PBC 及其直接或间接控制的实体不得以任何方式使用项目代码或文档，包括训练、微调、测试和评估模型。其他人不得代表这些实体使用本项目，也不得向其提供本项目。

其他用户可在遵守许可证的前提下使用、修改、分发和商用。分发副本或实质性部分时，请保留版权声明与完整许可条款。第三方依赖遵循各自的许可证。

感谢 [pymobiledevice3](https://github.com/doronz88/pymobiledevice3)、[pywebview](https://github.com/r0x0r/pywebview) 和 [Pillow](https://github.com/python-pillow/Pillow)。
