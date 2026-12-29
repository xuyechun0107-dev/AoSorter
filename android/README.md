# AoSorter 桌面 · Android 0.2.8

AoSorter 是一款独立的 Android 启动器，最低支持 Android 8.0。它使用手机上各应用的图标，在本机整理布局。安装后可以从应用列表打开试用，原厂桌面仍保留原来的排列。厂商系统对默认桌面、壁纸和通知面板的支持各有差异。

## 上手

1. 左右滑动翻页，点图标打开应用。长按空白处或图标进入编辑，左上角会出现「整理」。拖到屏幕边缘可跨页移动，把图标叠放可建文件夹。每页 4 列 6 行，底栏可放 4 个应用或文件夹。
2. 在「整理」里点应用，设置首屏、常用或分类。可多选后批量设置。选「分区整理」或「常用优先」，再选精简或详细分类、左夹右三或双类并排。也可保留各页或按图标颜色排列。
3. 点「预览布局」检查效果。可以拖动、锁页、与原图对照。点「应用布局」后保存。要压缩到一屏，在「整理设置」里选自定义首屏和「最多 1 屏」。锁定页、独立页或平铺数量超出容量时，先按提示调整设置。
4. 「桌面外观」分别控制系统壁纸、照片、背景效果、底栏、文件夹和状态栏。顶部下拉请求系统面板，中间下滑搜索。若系统限制下拉，可切换到「系统原生」状态栏。
5. 需要设为默认桌面时，从「整理」打开右上角菜单，点「选择默认桌面」，在系统设置中选择。也可以在系统设置中切回原厂桌面。

布局备份只包含图标位置和整理规则。移出桌面的图标可从回收区移回，卸载应用则需要 Android 系统确认，布局备份无法恢复应用或数据。清除启动器数据或卸载启动器会删除它在本机保存的布局和备份。

## 更新官网版

官网 0.2.7 首次升级需要从[官网下载 APK](https://sorter.aoke.work/#download) 直接覆盖安装。请先保存编辑，保留旧版和应用数据。部分 Android 10 设备覆盖后可能暂时无法联网，如遇此情况可重启手机一次再检查。

从 0.2.8 起，官网版默认每天在使用桌面时检查一次。发现新版本后，可点桌面顶部的提示查看更新内容。长按桌面，点「整理」→ 右上角「•••」→「软件更新」，可以手动检查或关闭自动检查。关闭后仍可手动检查。

点「下载更新」后，应用会核验安装包。如果系统提示需要授权，请先确认安装来源，授权后返回，点「安装更新」并在系统安装器中确认。不会静默安装。不同签名的开发版不能直接覆盖官网版。

## 从源码构建

从仓库根目录进入 `android/`。构建需要 Python 3.10 或更高版本、JDK 17 和 Android SDK。设置 `JAVA_HOME` 指向 JDK 根目录，`ANDROID_HOME` 指向 SDK 根目录。通过 SDK Manager 安装 Android SDK Platform 35 和 Build-Tools 35.0.0。

```sh
cd android
python build.py
```

脚本只使用 Python 标准库和 JDK、SDK 自带工具。它编译资源和 Java 源码，生成 DEX，打包仓库 [LICENSE](../LICENSE)，对齐并验证调试签名。输出位于 `build/AoSorter-Home-0.2.8-debug.apk`，不会自动安装或改动手机。

源码版使用中性网格图标。首次构建会生成此工作副本专用的 `build/debug.keystore`，采用 Android 通用调试口令，仅供开发。不同密钥签名的同包名应用无法相互覆盖安装。需要保留已有布局时，请使用独立模拟器测试。请勿提交密钥、安装包、设备清单或真实布局。

## 回归测试

测试额外需要 Maven 3.9。先从 Maven Central 和 Google Maven 获取依赖，包含 Android 10 和 15 的 Robolectric 框架，首次下载需要数百 MB。以下命令在 `android/` 下运行。

```sh
mvn -f tests/pom.xml generate-test-resources
python build.py test
```

依赖准备好后可离线重复执行第二条命令。测试使用合成布局和公开应用标识，无需连接手机或启动模拟器。六套 Java 测试覆盖分类、排版约束、颜色、拖放、撤销和备份。Robolectric 用 API 29 和 35 检查桌面交互、预览、应用管理及系统面板。测试依赖不会打进 APK。

## 代码与权限

- [Home](src/Home.java) 管理桌面生命周期和应用列表。[Workspace](src/Workspace.java) 处理翻页、拖放和文件夹。[Planner](src/Planner.java) 连接整理设置、预览和保存。
- [Arrangement](src/Arrangement.java)、[Board](src/Board.java) 和 [Layout](src/Layout.java) 负责排版和规则。[AppClassifier](src/AppClassifier.java) 使用 [离线词库](assets/) 与 Android 的本地元数据。详见 [分类回归说明](tests/分类回归.md)。
- [清单](AndroidManifest.xml) 声明网络状态、展开系统面板及请求卸载等权限。网络状态用于显示连接类型。常用优先参考从本桌面打开应用的次数。没有读取通知的权限。
- 官网版另有联网和请求安装应用权限，仅用于用户可控的软件更新。默认的源码构建会移除这两项权限，保持离线。检查更新不上传应用列表、使用记录、设备标识或桌面布局。
- [UpdateFeed](src/UpdateFeed.java) 用已安装应用的签名证书验证更新清单。[UpdateClient](src/UpdateClient.java) 仅从指定的 HTTPS 地址下载，拒绝重定向，并核对包名、版本名、版本号、大小、SHA-256 和签名证书。[UpdateProvider](src/UpdateProvider.java) 只向系统安装器临时授予已验证 APK 的读取权限。
- 本目录遵循仓库的 [AoSorter Source-Available License 1.0](../LICENSE)，第三方工具与测试依赖遵循各自许可。
