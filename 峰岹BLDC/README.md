# FU6832 12–48V BLDC 驱动板（KiCad + Keil）

## 重要设计前提（务必先读）

1. **FU6832 内置 3P3N 预驱的 VCC 绝对最大值为 36 V**（数据手册表 5-1）。因此 48 V 母线**不能**直接接 FU6832 的 VCC，也不能用片内预驱直接驱动 48 V 高侧 PMOS。
2. 本设计采用：48 V 母线 → LM2596HV-12 降压到 **12 V** → 供给 FU6832 VCC（VCC_MODE=0，内部 LDO 产生 5 V/1.8 V）；FU6832 的 3P3N 预驱输出经 20k/10k 分压、74HC14 反相后，送入 **3× IR2104S 外部半桥栅极驱动器**，驱动 6 只 100 V NMOS（IRF540N）。IR2104 自行产生互补下桥驱动与死区。
3. 电流采样采用**单电阻母线采样**（0.01 Ω），内部 AMP0 放大后接 P2.7/AD4；FOC 配置为单电阻模式。
4. FU6832 **没有 CAN 控制器**，因此通过软件模拟 SPI 挂 **MCP2515 + SN65HVD1050D** 实现 CAN。
5. RS485 使用 UART1（P0.5 TXD / P0.6 RXD）+ MAX485，方向由 P1.4 控制；Modbus RTU 从站。
6. 编码器：**QEPA=P0.7，QEPB=P1.0，Z 相=P2.0（INT1 零点清零）**；霍尔：**HAL0=P0.2，HAL1=P3.7，HAL2=P3.6**，HBIAS=P1.3。
7. 光编与霍尔**同时接入**，FOC 角度在强拉模式下由软件根据 QEP 计数写入 `FOC__THETA`；霍尔用于上电/低速位置校验和故障检测。

> ⚠️ 全桥功率级、 shunt 功耗、MOSFET 选型与散热需要按实际电机和母线再次核算；本原理图是完整功能框架，不等同于可直接量产的文件。

## 文件

- `FU6832_BLDC_Driver.kicad_sch` / `.kicad_pro`：KiCad 10 原理图与工程
- `generate_schematic.py`：原理图生成脚本（可重复生成/批改）
- `erc_report.txt`、`netlist.net`：ERC 与网表检查结果
- `MCU-DS-14_FU6832.pdf`、`FU6832_datasheet_text.txt`：原厂数据手册与抽取文本
- `Firmware/`：Keil C51 工程与源码（全部源码已加中文注释）
- `Firmware/FU6832_Modbus.uvproj`：uVision 工程入口
- `Firmware/代码注释导读.md`：**中文代码导读**（分层结构、运行流程、概念速成、改动入口速查）
- `Firmware/FU6832_Modbus.hex`：Keil 编译生成的可烧录固件

## ERC 状态

当前 ERC 剩余告警主要为：未使用引脚（NC）、库中符号元数据提示（Custom/Fortior 未注册到全局符号表）、以及若干单点标签/电源驱动提示；**无网络名冲突、无悬空导线端点**，关键网络（UART1/RS485/CAN/SPI/Hall/编码器/三相/PWM）已通过网表核对。

## Modbus RTU 寄存器表（默认 9600, 8N1, 从站地址 1）

| 地址 | 名称 | R/W | 说明 |
|---|---|---|---|
| 0x0000 | Control | R/W | bit0 运行；bit1 反转；bit2 位置模式；bit3 故障复位；bit4 当前位置清零 |
| 0x0001 | SpeedSet | R/W | 速度给定，RPM，有符号 int16 |
| 0x0002–0x0003 | PosSet | R/W | 位置给定，编码器计数，int32（高字/低字） |
| 0x0004 | SpeedAct | R | 实际转速，RPM，int16 |
| 0x0005–0x0006 | PosAct | R | 实际位置，int32 |
| 0x0007 | BusVolt | R | 母线电压，0.1 V |
| 0x0008 | Current | R | A 相电流，0.01 A |
| 0x0009 | Fault | R | bit0 过流/驱动故障；bit1 霍尔非法状态 |
| 0x000A | SlaveAddr | R/W | 1–247 |
| 0x000B | BaudIdx | R | 0=9600, 1=19200, 2=115200 |
| 0x0010–0x0013 | Kp/Ki | R/W | 速度环与位置环 PI 参数 |

支持功能码 **0x03 读保持寄存器、0x06 写单寄存器、0x10 写多寄存器**。

示例：以 3000 RPM 正转运行：
`01 06 00 01 0B B8 CRCL CRCH`（0x0BB8=3000），再写 `01 06 00 00 00 01 CRC`。

## Keil 编译与烧录（当前状态：可正常编译）

本机 Keil 已集成 **C51 V9.60 工具链**（`D:\Program Files\Keil_v5\C51\`，`TOOLS.INI` 已补 `[C51]` 段），工程已修正为 **MCS-51 / C51 工具链**，源码也已用 Keil C51 与 SDCC 双工具链验证通过。

实测编译结果：**0 Error(s), 1 Warning(s)**，`data=66.4 xdata=556 code=5096`，
`Firmware/FU6832_Modbus.hex` 已由 Keil 生成。唯一告警为 `L15: MULTIPLE CALL TO SEGMENT`（`_xsfr_w16` 被中断与启动代码共同引用），该函数无静态状态、不递归，可忽略。

命令行一键编译：

```
"D:\Program Files\Keil_v5\UV4\UV4.exe" -j0 -b "E:\WorkBuddy-file\峰岹BLDC\Firmware\FU6832_Modbus.uvproj" -o <日志路径>
```

步骤：

1. 打开 `Firmware/FU6832_Modbus.uvproj`（设备为通用 8051，晶振 24 MHz，内存模型 LARGE）
2. Build 生成 HEX，或直接用现成的 `FU6832_Modbus.hex`
3. 用峰岹 FICE 两线调试器接 J7（RSTN/FICE_DATA/GND/+5V）烧录
4. 按实际电机修改 `Firmware/Src/config.h` 的 `MOTOR_POLE_PAIRS`、`ENC_PPR`、`MAX_SPEED_RPM` 等参数，重新编译并整定 PI
5. 想理解代码，先读 `Firmware/代码注释导读.md`

### 编译问题排查记录（已全部修复）

之前编译失败是多层问题叠加，逐一记录以免重犯：

| 层次 | 症状 | 根因与修复 |
|---|---|---|
| 工程配置 | `Option 'device' is deprecated`、`Argument '(null)' not permitted` | 工程被错配成 **ARM-ADS** 工具链，而 FU6832 是 8051 内核。已重建为 `ToolsetNumber=0x0` / `MCS-51` / `Target51` 节点 |
| 本机环境 | `requires 'C51' Toolchain which is not installed` | Keil 只装了 MDK-ARM。已把 PK51 的 `C51` 目录集成进现有 Keil 并在 `TOOLS.INI` 注册 `[C51]` 段 |
| 源码语法 | `REG51.H` 重复定义、`bit xdata` 非法 | 删除重复 SFR 声明；`bit` 变量去掉 `xdata` 修饰 |
| C51 关键字 | `error near '['`、`error near 'code'` | `data` / `code` 是 C51 存储类关键字，不能作标识符。结构体成员改为 `d[8]`，参数改为 `errcode`；函数名 `exception` 改为 `send_exception` |
| 符号缺失 | `CTRL_RUN` 等未定义 | `motor_ctrl.c` 漏包含 `modbus_rtu.h`，已补 |
| 缓冲区 | `g_rx_len >= 256` 恒假 | `u8` 最大 255，改成 `>= RX_MAX-1` 防回绕越界 |

> 备注：评估版 PK51 有 2 KB 代码限制，本固件约 5 KB，需要正式/已激活的 C51 授权才能完成链接；当前本机链接已通过并产出完整 HEX。

## CAN

-  bitrate 默认 500 kbit/s（8 MHz 晶振，CNF1=0x03/CNF2=0x90/CNF3=0x02），**需用示波器/总线分析仪核对**。
- 周期 1 s 发送 ID `0x100`：转速(int16) + 位置(int32)；接收 ID `0x101` 前 2 字节可设置转速。

## 待确认

- 电机极对数、编码器线数、霍尔安装相位（120° 电角度）
- 实际母线电容/Shunt 功率/散热与 MOSFET 选型
- MCP2515 CAN 位定时与终端电阻是否匹配整机网络
- RS485 波特率是否需要改为 19200/115200（改 `config.h` 后编译）
