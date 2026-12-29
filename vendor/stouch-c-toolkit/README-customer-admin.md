# 压力手套 SDK（管理员版）

读取 Stouch 压力手套的**全部**内容：原始压力 ADC、由标定参数换算出的五指拟合力、
单 IMU 的原始四元数与解算姿态、固件版本号与序列号；并可以读写手套里的参数块、
执行出厂设置（写默认标定与序列号到 flash）、采集空载基线、把原始帧录成 CSV。

这一份只含 SDK，不含界面程序，也不需要 Qt。

```python
import sdk

session = sdk.open_bimanual()
session.open_port("COM25")                       # 串口名换成你自己的

hand = session.hand(session.hand_for_port("COM25"))
print(hand.version, hand.serial)                 # 固件版本号、序列号
print(hand.raw_adc())                            # (5, 8, 4) 原始 ADC，不减基线
print(hand.force())                              # (5, 8, 4) 牛顿
print(hand.imu().euler_deg)                      # (roll, pitch, yaw) 度
```

它是**用户版**的严格超集：用户版有的东西这里全都有，同一段客户代码在两个版本上
跑的结果一样，换成管理员版只会多出能力。

---

## 1. 环境

* Python 3.9 或更高
* 依赖只有两个：`numpy`、`pyserial`

```bash
pip install -r requirements.txt
```

或者把这份 SDK 装进环境里，这样在任何目录都能 `import sdk`：

```bash
pip install .
```

---

## 2. 上手

```bash
python examples/check_env.py             # 先跑这个：查环境、列串口，不打开串口
python examples/quickstart.py            # 自动挑第一个手套串口
python examples/quickstart.py COM25      # 指定串口
python examples/monitor.py COM25 --hz 2  # 命令行监视器
```

---

## 3. API 速查

### 会话

| 调用 | 说明 |
| --- | --- |
| `sdk.open_bimanual()` | 开一次双手会话，返回 `AdminSession` |
| `session.scan_ports()` | 列出可能挂着手套的串口 |
| `session.open_port(port)` | 打开串口开始收数据 |
| `session.close_port(port)` | 关掉串口 |
| `session.hand_for_port(port)` | 这个串口现在是哪只手（`"left"` / `"right"`） |
| `session.hand(side)` | 取某只手的对象 |
| `session.subscribe(fn)` | 订阅事件，见下 |
| `session.poll_parameters()` | 按 `PARAMETER_RETRY_MS` 的节奏调用它，维持参数读取 |
| `session.collect_baseline()` / `apply_baseline()` / `clear_baseline()` | 空载基线 |
| `session.start_recording(path)` / `stop_recording()` | 原始帧录成 CSV |
| `session.close()` | 收尾 |

**哪只手由手套自己报的固件版本号决定**，不用你指定。你从哪个名字的串口打开都没有
关系——插上右手套，数据就进 `hand("right")`。

### 一只手：身份与链路

| 调用 | 返回 |
| --- | --- |
| `hand.version` | 固件版本号，如 `"1.2.61"` |
| `hand.hand_side` | `"left"` / `"right"` |
| `hand.serial` | 手套序列号 |
| `hand.online` | IMU 在线位 |
| `hand.connected` / `hand.port` | 这一手是否连着 / 它的串口名 |
| `hand.pressure_fps` / `hand.imu_fps` | 最近一秒的帧率，还没有数据时是 `None` |
| `hand.pressure_frames` / `hand.imu_frames` | 累计帧数 |
| `hand.device_us` | 手套自己的 32 位微秒计数器，来自帧头 |
| `hand.latency_us` | 设备→主机单帧延迟估计（微秒），见 §6 |

### 一只手：姿态

| 调用 | 返回 |
| --- | --- |
| `hand.attitude()` | `Attitude`：`valid` / `online` / `rotation`（3×3，或 `None`） |
| `hand.euler()` | `(roll, pitch, yaw)` 度，或 `None`；与 `attitude()` 同一帧 |
| `hand.imu()` | `ImuReading`：姿态 **+** `quaternion` **+** `euler_deg` **+** `raw_q14` |

### 一只手：压力

| 调用 | 返回 |
| --- | --- |
| `hand.raw_adc()` | `(5, 8, 4)` 显示顺序的原始 ADC，**不减基线** |
| `hand.raw_adc_wire()` | 导线顺序的原始 ADC（存盘、与固件对账用这个） |
| `hand.corrected_adc()` | 减过采集基线的显示顺序 ADC，下限截到 0（上色用它） |
| `hand.force()` | 显示顺序的力，牛顿 |
| `hand.force_wire()` | 导线顺序的力，牛顿 |

### 一只手：标定参数

| 调用 | 返回 |
| --- | --- |
| `hand.fits()` | `{finger_key: (k, b)}`，没读到就是 `None` |
| `hand.k_by_finger()` | 只取 `k`；`None` 表示要回落到出厂默认 k |
| `hand.param_status` | 读参数走到了哪一步，取值见 `sdk.PARAM_*` |
| `hand.param_block_length` | 实际收到的参数块字节数 |
| `hand.param_reject_status` | 手套给出的状态码，没被拒就是 `None` |
| `hand.read_parameters()` | 立刻向这只手套要一次参数块 |
| `hand.install_parameter_block(block)` | 装上一块从帧流之外拿到的参数块 |

### 事件

```python
def on_event(record):          # 注意：在读线程上被调用，不要在里面阻塞
    if record.kind == "pressure":
        ...
    elif record.kind == "imu":
        ...
    elif record.kind == "provision":
        print(record.side, record.fields["stage"], record.fields.get("result"))

session.subscribe(on_event)
```

`record.kind` 的取值：`pressure`、`imu`、`side`（识别出手型）、`parameter`、
`baseline`、`routing`、`serial_error`、`provision`、`log`。

---

## 4. 数据约定

### 力与 ADC

`force()` / `raw_adc()` 返回 `(5, 8, 4)` 的 numpy 数组：**5 根手指 × 8 行 ×
4 列 = 160 个传感点**。

* **第 0 维就是物理手指**：`force[0]` 是拇指，`force[4]` 是小指。行是「从指尖往
  指根」，列是「从左往右」。
* 力换算成 `力 = (原始ADC − 615) / k`，其中 `k` 是这只手套出厂标定的灵敏度。
  615 就是空载 ADC。**参数块里的 `b` 读得到但不参与运算。**
* 空载时读到 0。某根手指没有可信标定时那一块是 `NaN`——**不要把它当成 0**。
* 还没收到过任何数据的手，`force()` 返回整片 `NaN`。

右手手套的传感器条带是**反序**的，这件事 SDK 内部处理掉了：你拿到的
`force[0]` 永远是拇指。`raw_adc_wire()` / `force_wire()` 是**导线顺序**，直接对应
固件报上来的那 160 个数，用于存盘或与固件对账；两者不要混用。

### 姿态

```python
a = hand.attitude()
a.valid      # 这一帧 IMU 数据有效吗
a.online     # IMU 在线吗
a.rotation   # 3×3 旋转矩阵，或 None
```

* **只有姿态，没有位置。** 这一路协议里只有一个四元数，没有加速度计也没有陀螺仪，
  **解不出坐标**。要掌骨坐标那种东西需要整手 16 路 IMU 那条产品线。
* `rotation` / `euler()` / `euler_deg` 是 `None` 表示**这一帧的姿态解不出来**（坏
  数据，或一帧都还没收到），**不是单位阵**。别拿单位阵顶替——那会被当成一个
  「水平」的好姿态。三个接口的 `None` 是同步的。
* 角度约定是**内旋 ZYX**（先 Z 转 yaw、再 Y 转 pitch、最后 X 转 roll），单位度。
* `hand.imu().raw_q14` 是**线上那四个整数**（Q14 定点，除以 16384 就是四元数）。

---

## 5. 出厂设置（默认参数 + 序列号）

顶部三步：**读 → （确认）→ 写 → 回读核对**。呼叫道：

```python
session.begin_provision(side)          # 第一步：独占端口，读这只手套现在存了什么
                                       # 结果走 provision 事件，stage="read"
session.commit_provision(side, result, approved)   # 第二、三步：approved 由你回答
                                       # 结果走 provision 事件，stage="write"
session.end_provision(side)            # 把端口还给这只手，恢复实时读取
```

要点：

* **序列号该沿用还是该取新号由 `sdk.provision_plan(port, result)` 决定**，调用方
  只负责回答「写不写」。沿用、取新号、还是**中止什么也不写**，见它的文档。
* 未知数据（无应答、状态码非 0、认不出的参数块格式）一律**中止**：那里面可能有
  别的软件写进去的序列号或标定值。
* 写 Flash 会让 MCU 卡住自己的数据流，所以这几步**独占串口**（先停掉该口的实时
  读取，做完自动恢复）。被独占期间该端口出现在 `session.busy_ports` 里。
* 序列号形如 `YYYYMMDD` + 8 位十进制序号，计数器文件 `factory_serial.json` 放在
  程序所在目录。**号的唯一性是「一台电脑 + 一天」**，不是全局的；多台机器同时
  出厂设置请各自用不同号段，或统一由一台机器写。

---

## 6. 线程与延迟

SDK 自己在后台线程上收串口数据，`subscribe()` 的回调**在读线程上执行**：

* 回调里**不要阻塞**，也不要直接碰界面控件。
* 要更新界面，就在回调里把事件转投到你自己的界面线程。
* 只想轮询的话，定期读 `hand.force()` 就够了——它总是返回最近一帧的完整结果。

**串口是独占的**：同一个口不能被两个程序同时打开。

`hand.latency_us` 是**链路诊断量**，不是绝对传输耗时：它是「这一帧比窗口内最快
的那一帧慢了多少」（用滑动窗口的最小值当零点差估计），所以读数**偏低**，回答的
是「链路是不是开始堵了」。数值突然变大就是开始积压。语义与边界见
`common/latency.py`。

---

## 7. 常见问题

**`scan_ports()` 返回空** —— 确认手套插好了；Windows 设备管理器里应当能看到一个
`0483:5740`（USB）或 `0483:2013`（蓝牙 dongle）的串口设备。

**打开串口报 `could not open port`** —— 口被别的程序占着，或者这个名字已经不存在。

**`force()` 全是 `NaN`** —— 还没收到过压力帧。看 `hand.pressure_fps`：是 `None`
说明数据从来没进来；是 `0.0` 说明来过又断了。也可以看 `hand.pressure_frames`。

**某一根手指一直是 `NaN`** —— 那只手套里没有可信的标定数据。这不影响其它手指。

**姿态一直是 `None`** —— 看 `hand.imu_fps` / `hand.imu_frames`。零说明没收到 IMU
帧；有帧但仍是 `None`，说明固件那边把这一帧标记为无效。

**参数块读不到** —— `hand.param_status` 说走到了哪一步，`hand.param_block_length`
说实际收到了多少字节。`0x07` 应答但状态码非 0 时，`hand.param_reject_status` 是
那个状态码（0 成功、1 长度越界、2 写 Flash 失败、4 校验不符）。「应答成功但没发来
参数块」（`ack_no_block`）与「无应答」（`timeout`）是两回事：前者是固件批次问题，
后者先查链路。

---

## 8. 关于这一版的范围

这一份是**管理员版**：用户版的全部能力，加上原始压力 ADC、IMU 的原始四元数与
Q14 整数、手套里的标定参数、参数块写入与出厂设置、原始帧录制、空载基线。

**SDK 源码不加密。** 版本划分是**接口表面**上的划分，不是保密的屏障——客户拿到的
接口里没有这些东西，但这不代表它们从二进制里消失。要真正的隔离只能靠加密或分包
发布，那不在本 SDK 的范围内。
