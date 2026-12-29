# 视塔数据后处理 · Stouch Web Flow

本地网页应用独立包。

本包自带 Python 3.10、算法依赖与处理 worker，无需安装 Python。
适用 Linux x86_64、glibc ≥ 2.35（Ubuntu 22.04 及以上）。
请使用支持 H.264 和 WebGL 的系统浏览器。

## 启动与停止

解压后直接双击 `stouch-web-flow`。程序自动打开系统终端，启动本地服务并打开默认浏览器，
无需运行 `.sh`。从已有终端执行 `./stouch-web-flow` 时会复用当前终端。
默认地址 `http://127.0.0.1:8731`，端口占用时以终端打印的地址为准。

```bash
./stouch-web-flow --no-browser           # 不自动打开浏览器
./stouch-web-flow --port 8731            # 指定首选端口
./stouch-web-flow --root /path/to/data   # 预载数据集
```

关闭网页后服务继续运行。关闭终端或按 Ctrl+C，服务与处理子进程一起结束。
`--no-browser` 仅启动服务，不自动打开浏览器。
`--headless` 与 `--no-browser` 等价。无需显示服务的机器可仅运行后端；本发行版仅允许本机访问。

## 视频解码

设置页的「视频性能」用于处理前后的质检、后处理中的 SLAM 双目视频和夹爪触觉视频。NVIDIA 使用 CUDA，AMD 和 Intel 使用 Linux VAAPI。
VAAPI 需要对应的系统驱动、可读写的 `/dev/dri/renderD*` 设备和支持 VAAPI 的 FFmpeg。
有可用的系统 FFmpeg 时，独立包会优先用它运行 VAAPI，以配合系统驱动。
VAAPI 路径覆盖常见 8 位和 10 位 4:2:0 视频，其他像素格式使用 CPU。

在「自适应配置」中选择一条录制进行质检测速。自动模式为同规格视频选用质检结果与 CPU 一致、
且至少快 10% 的最快硬解后端。硬解失败时，质检会用 CPU 重试并在报告中记录原因。

后处理会单独核对每路视频开头的 CPU 和 GPU 帧。触觉要求 BGR 像素一致，SLAM 要求时间戳和 IMU 数据一致，
允许 FFmpeg 版本带来的少量色彩转换舍入差异。自动模式还要求 GPU 交付帧的速度至少快 10%。
硬解中途失败时，CPU 从同一帧序继续，任务日志记录原因。

## 文件与数据

点击选择目录/文件，在网页对话框中浏览本机目录或直接输入目录路径。
原始数据留在本机，由本地服务读取；导入时可选择复制或移动，操作前会确认。
项目放在程序目录的 `data/`，缓存与设置放在用户缓存目录。

## 分发结构

```text
stouch-web-flow-linux-x86_64/
├── stouch-web-flow               # 本地服务可执行文件
├── start.sh                     # 可选的兼容启动器
├── _internal/                   # Python、处理依赖与受保护相机 SDK
├── frontend/dist/               # 网页资源
├── vendor/stslam/bin/           # 独立 SLAM worker
├── vendor/stouch_glove_sdk/     # 手套离线运行时
├── vendor/glove_offline/        # 离线回放组件
├── vendor/stouch-c-toolkit/     # 压力手套 SDK
├── vendor/glove_deps/           # 补充依赖
└── external/bin|lib/            # ffmpeg/ffprobe
```

整个目录一起移动或分发，不能只复制可执行文件。Qt、内置 Chromium 和 Mesa 已移除，
界面渲染和视频播放使用系统浏览器；算法和视频处理依赖仍须保留。
四部分厂商依赖的加密加载器、密文与许可证须完整保留。

卸载时删除程序目录即可；有需要可另外移除用户缓存 `~/.cache/gripper-postproc/`。
