# Ladybird · Windows x64 便携版（非官方源码工程）

**这是源码改动与构建工程，没有附已运行验证的 EXE。** 和上次的 LB-Win 启动器不同，构建过程从官方源码编译 Ladybird、LibWeb 和子进程，不下载社区浏览器二进制。本分支保留 Ladybird Qt 桌面界面及网页引擎。

- 代码基线：[LadybirdBrowser/ladybird](https://github.com/LadybirdBrowser/ladybird/tree/a9d8e1e8bd44e1d4d4d605759ef8e99ad3446a36)。本工程固定此提交，不随 master 漂移。
- portable.patch 是全部改动，可直接查看这七个文件的差异。
- GUI：浏览器改用上游 Windows GUI 链接方法，保留现有标签、地址栏、前进后退。若初始化返回错误，弹出错误提示；它无法报告无限等待或所有异常崩溃。
- 路径：将系统返回的可执行文件路径分隔符转换为 LexicalPath 能识别的形式。便携布局为 bin/、share/、Data/。个人配置、书签/历史使用的存储区、缓存和配置对应的运行目录默认写入 Data/。菜单可打开 Data/。不保证操作系统和第三方库不写系统临时文件，也不支持从只读介质启动。
- CPU：选择上游分发基线 x86-64-v2，不要求按社区构建的 v3 指令集编译主程序。此为 x64 构建，不针对 Windows ARM。保留上游沙箱行为。
- 运行条件：支持目标指令集的 64 位 Windows，普通账号有权写入的本地目录。首轮以简短的本地路径验证，不把网络共享、超长路径或只读 U 盘列为已支持。

## 方式一：Windows 云构建，无需在使用者电脑安装开发环境

推送到 build/windows-portable 分支会触发 Windows 构建。打开本仓库 Actions 查看进度。需要仓库允许 Actions、Windows runner 有剩余配额和足够磁盘；初次编译依赖较大，可能受 runner 磁盘和时限限制。
成功后，在该次运行 Artifacts 下载 Ladybird-Portable-x64。GitHub 的 artifact 外层 ZIP 内才是真正的 Ladybird-Portable-x64.zip。不创建 Release，不对外发布。若编译或窗口验收失败，不上传成品。

## 方式二：自己的 Windows 构建机

使用 x64 Visual Studio 开发者命令行（MSVC C++、Windows SDK、可再发行组件），准备 Python 3、Git、LLVM / clang-cl、CMake（支持 preset v9）、Ninja、NASM、pkg-config、rustup（基线需要 Rust 1.98.0），以及 wasm-tools 1.243.0。工作流以 LLVM 23.1.6 为参照。需要联网准备源码和依赖。建议预留专门构建盘，在可见桌面会话运行验收，不要在无桌面服务里运行。
在工程目录执行 Build-Windows.cmd，默认 4 路并行，可通过 LB_JOBS 调整。脚本将创建专用 upstream/ 检出。已有同版本源码时，可运行 python build.py D:\path\to\clean-ladybird，此操作会给这个专用检出打补丁。
成功后生成 dist/Ladybird-Portable-x64.zip。完整解压后运行 bin/ladybird.exe；保留 bin 与 share 同级。迁移时完全退出所有本包进程，再复制整个目录（含 Data）。

## 验收条件

在打包目录的副本运行，而不在源码树或成品里留下测试数据。检查：从无关工作目录启动、进程拥有真正可见的浏览器窗口、回环 HTTP 页面经脚本执行和动画帧回调后设置随机标题、正常退出、Data/Storage 有记录；再给整个程序目录改名，重开同一网页并读回 localStorage。超时、异常退出、缺少关键 DLL/资源和窗口验收失败均阻断发布。测试不访问内网网站，不发送个人数据，不改默认浏览器。
这不等于日用网站兼容性测试。Windows 移植在上游仍为实验性质。
