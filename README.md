<p align="center">
  <img src="frontend/dist/logo.png" width="86" alt="Stouch">
</p>

<h1 align="center">Stouch Web Flow</h1>

<p align="center"><strong>视塔数据后处理</strong> · Linux x86_64 · v2.7.124</p>

<p align="center">
  <a href="https://github.com/Stouching-Robotics/Stouch-E-web-flow/releases/download/v2.7.124/stouch-web-flow-linux-x86_64-2.7.124.tar.gz"><strong>下载 Linux 独立包（560 MiB）</strong></a> ·
  <a href="https://github.com/Stouching-Robotics/Stouch-E-web-flow/releases/download/v2.7.124/SHA256SUMS">下载校验文件</a> ·
  <a href="https://github.com/Stouching-Robotics/Stouch-E-web-flow/releases/tag/v2.7.124">版本说明</a>
</p>

Stouch Web Flow 在本机处理视塔采集的多设备数据。通过浏览器导入录制片段、检查数据质量、计算运动轨迹与触觉力，再沿同一条时间轴回放视频、位姿和力曲线。

## 发行包目录

仓库根目录与 Linux 独立包的解压目录对应。点击下表中的路径，可直接查看各组件的文件。

| 组件 | 目录与入口 | 用途 |
| --- | --- | --- |
| 桌面启动 | [stouch-web-flow](stouch-web-flow) · [start.sh](start.sh) · [安装到应用菜单.sh](安装到应用菜单.sh) | 启动本地服务，或将应用加入 Linux 桌面菜单 |
| 浏览器界面 | [frontend/dist/](frontend/dist/) | 数据导入、任务列表和结果回放页面的发行文件 |
| ST-SLAM | [计算进程](vendor/stslam/bin/) · [算法运行库](vendor/stslam/bin/_internal/stslam/) | 双目惯性定位、独立建图与跨设备地图融合 |
| 视触觉 SDK | [接口](_internal/_camera_sdk/api/interfaces/) · [算法](_internal/_camera_sdk/api/algorithm/) · [硬件访问](_internal/_camera_sdk/api/hardware/) | 从夹爪触觉视频计算三轴力和力矩阵 |
| 手套与回放 | [手套 SDK](vendor/stouch_glove_sdk/) · [离线回放](vendor/glove_offline/) · [压力手套工具](vendor/stouch-c-toolkit/) · [运行依赖](vendor/glove_deps/) | 处理双手套数据并回放姿态和触觉信息 |
| 运行环境 | [_internal/](_internal/) · [external/bin/](external/bin/) · [external/lib/](external/lib/) | Python 运行时、FFmpeg、ffprobe 及动态库 |
| 本地项目 | [data/](data/) | 保存本机项目，默认忽略用户数据 |

ST-SLAM 和视触觉 SDK 随应用提供，包含受保护的算法组件。迁移时请保留加载器、运行库、许可证和数据文件的相对位置。详见[组件保护清单](PROTECTION_MANIFEST.json)和[使用说明](README-使用说明.md)。

## 快速开始

使用 Linux x86_64 系统（glibc 2.35 或更高版本，如 Ubuntu 22.04）和支持 H.264、WebGL 的浏览器。独立包已包含 Python 3.10、算法运行时和视频处理工具。

### 通过发行包安装

将上方的**独立包**和 **SHA256SUMS** 下载到同一个可写的空目录。请选择带版本号的 `.tar.gz` 发行包，跳过 GitHub 自动生成的 `Source code` 压缩包。在下载目录打开终端，先核对[校验值](SHA256SUMS)。

```bash
sha256sum -c SHA256SUMS
```

确认校验通过后，解压并启动程序。升级前请先备份旧版程序目录下的 `data/`，避免覆盖已有项目。

```bash
tar -xzf stouch-web-flow-linux-x86_64-2.7.124.tar.gz
cd stouch-web-flow-linux-x86_64
./stouch-web-flow
```

### 通过 Git 安装

也可在 Linux 上直接克隆仓库。主分支包含完整运行环境，无需单独拉取子模块。仓库中的 [SHA256SUMS.files](SHA256SUMS.files) 可逐个校验发行文件。

```bash
git clone --depth 1 https://github.com/Stouching-Robotics/Stouch-E-web-flow.git
cd Stouch-E-web-flow
sha256sum -c --quiet SHA256SUMS.files && ./stouch-web-flow
```

### 打开与退出

程序会自动打开系统浏览器。默认地址为 `http://127.0.0.1:8731`，端口被占用时请使用终端显示的地址。关闭网页后，服务仍会运行。待任务完成后，在启动终端按 `Ctrl+C` 退出。

## 处理第一段录制

1. **导入数据集**。选择本机采集目录，确认导入时使用复制还是移动。夹爪与手套数据请分别创建项目。
2. **检查片段**。查看设备状态和片段覆盖情况，确认视频、采样数据及标定信息齐全。首次使用建议先选一个片段。
3. **启动处理**。选择要处理的设备，提交任务。在任务队列里查看各阶段的进度和日志。
4. **回放与导出**。在时间轴上定位接触时刻，按空格键播放或暂停，按 `←` / `→` 逐帧检查。确认轨迹与力曲线后再导出结果。

| 采集组合 | 输入 | 处理与回放 |
| --- | --- | --- |
| 头环与双夹爪 | `ego`、`gripper1`、`gripper2` 的视频、Parquet 数据及元数据 | ST-SLAM 为各设备独立建图，视野有足够重叠时可融合到同一坐标系。视触觉解算输出左右触觉力矩阵及 Fx、Fy、Fz 曲线。 |
| 头环与双手套 | 头环双目数据及左右手套的 `hand_*/data.parquet` | 联合回放双目画面、头环轨迹、双手姿态与触觉信息。 |

> [!IMPORTANT]
> **处理前请备份原始数据和已有结果。** 夹爪数据集若以 `_noproc` 结尾，例如 `episode_01_noproc`，程序会将所选片段写入同级目录 `episode_01`。重复处理时会刷新目标中的 Parquet 数据和元数据。没有该后缀时，程序会直接写回当前数据集。

## 运行与维护

| 需要 | 操作 |
| --- | --- |
| 仅启动服务 | `./stouch-web-flow --no-browser` |
| 指定首选端口 | `./stouch-web-flow --port 8732` |
| 启动时载入数据集 | `./stouch-web-flow --root /path/to/dataset` |
| 选择视频解码方式 | 在「设置」→「视频性能」中使用「自适应配置」测速。硬件解码依赖本机显卡与驱动，NVIDIA 使用 CUDA，AMD 和 Intel 使用 VAAPI。 |

项目保存在程序目录下的 `data/`，用户设置与缓存位于 `~/.cache/gripper-postproc/`。迁移时请保留完整的解压目录、文件权限和许可证。更多启动及视频解码说明见包内的 `README-使用说明.md`。
