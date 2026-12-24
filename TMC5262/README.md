# STM32F407 + TMC5262 闭环步进驱动工程（Keil MDK）

一个可直接用 Keil uVision 打开的工程，使用 STM32F407 通过 **SPI** 驱动 **TMC5262**，
实现电流环（FOC 内环）、有传感器（编码器 A/B）、共振抑制、微步、PWM 调制配置以及
外部 **Step/Dir** 脉冲输入。

## 1. 打开与编译

1. 用 **Keil uVision 5** 打开 `MDK-ARM\TMC5262_F407.uvprojx`。
2. 首次打开若提示缺少 **STM32F4xx_DFP** 软件包，点击“安装/更新”（仅影响仿真/下载的
   Flash 算法；**编译不依赖该包**，因为本工程自带 `core.h`、`stm32f4xx.h`、启动文件、
   `SystemInit` 与全部外设驱动）。
3. 目标器件为 `STM32F407VGTx`（若你的芯片型号不同，请在
   *Project → Options → Device* 中改为对应型号，并相应调整 ROM/RAM 大小）。
4. 工具链使用 **ARM Compiler 6（AC6 / armclang）**。若你的 MDK 只安装了 AC5，可在
   *Project → Options → Target* 中关闭 “Use default compiler version” 并选择 AC5。
5. 点击 **Build (F7)** 即可生成 `Objects\TMC5262_F407.axf` 与 `.hex`。
6. 烧录：用 ST-Link/J-Link 通过 MDK 下载，或把 `.hex` 用 STM32CubeProgrammer 烧入。

### 手动新建工程的备用方法（如 `.uvprojx` 无法打开）

- 新建工程，器件选 `STM32F407VGTx`；
- 把 `Core\Src\*.c`、`App\*.c` 加入工程，把 `MDK-ARM\startup_stm32f407xx.s` 作为启动文件；
- 头文件路径添加 `Core\Inc` 与 `App`；预定义宏添加 `STM32F407xx`。

## 2. 引脚分配（可在 `App\bsp.c` 顶部修改）

| 引脚 | 功能                | 外设/模式                          |
|------|---------------------|------------------------------------|
| PA0  | 编码器 A            | TIM2_CH1 正交解码                  |
| PA1  | 编码器 B            | TIM2_CH2 正交解码                  |
| PA4  | TMC5262 /CS         | GPIO 输出（软件片选）              |
| PA5  | SPI1 SCK            | AF5                                |
| PA6  | SPI1 MISO           | AF5                                |
| PA7  | SPI1 MOSI           | AF5                                |
| PC6  | 外部 STEP 脉冲      | TIM3_CH1 外部时钟模式（计数）      |
| PC7  | 外部 DIR 方向       | GPIO 输入（高 = 正转）             |
| PC8  | TMC5262 DRV_EN      | GPIO 输出（高有效，见下方说明）    |
| PA2  | 调试串口 TX         | USART2, 115200-8-N-1               |
| PA3  | 调试串口 RX         | USART2, 115200-8-N-1               |

> `PC8` 默认按 **高电平使能** 驱动；若你的板子 DRV_EN 低有效，把 `main.c` 中
> `BSP_DriverEnable(1)` 改为 `BSP_DriverEnable(0)`（或改 `bsp.c` 的电平逻辑）。

## 3. 需求 → 实现对照

| 需求             | 实现位置                                                              |
|------------------|-----------------------------------------------------------------------|
| SPI 配置         | `bsp.c` 的 `BSP_SpiInit()`（SPI1, 模式 3, 2.625 MHz）；`tmc5262.c` 的 40-bit 数据报读写 |
| 电流环 / FOC 内环 | `tmc5262.c` 写入 `IHOLD_IRUN`、`GLOBAL_SCALER`、`PWMCONF`（PWM 电流调节）；`control.c` 的 dq 电流环（Park/PI/逆 Park） |
| 有传感器编码器 A/B | `bsp.c` TIM2 正交解码（4 倍频）；`tmc5262.c` 的 `ENCMODE`/`X_ENC` 片上编码器接口 |
| 共振抑制         | `tmc5262.c` 使能 StealthChop（`GCONF.EN_PWM_MODE`、`TPWMTHRS`、`PWMCONF` 自动刻度） |
| 微步             | `tmc5262.c` 写入 `CHOPCONF.MRES` + `INTPOL`（默认 64 微步，1.8° 电机） |
| 调制配置         | `tmc5262.c` 的 `PWMCONF`（`PWM_OFS/PWM_GRAD/PWM_FREQ/PWM_AUTOSCALE/PWM_REG/PWM_LIM`）与 `CHOPCONF`（TOFF/HSTRT/HEND/TBL） |
| Step/Dir 外部脉冲 | `bsp.c` TIM3 外部时钟计 STEP、PC7 读 DIR；`control.c` 累计为位置给定 |

## 4. 控制结构

```
Step/Dir 输入 ──> 位置给定
                    │
   编码器(TIM2) ──> [位置环 PI] ──> 速度给定
                                    │
                          [速度环 PI] ──> 转矩给定 Iq_ref
                                    │
  线圈电流(DRV_STATUS) ──> [FOC dq 电流环 PI] ──> 电流幅值命令
                                    │
                        TMC5262_SetRunCurrent()（芯片内部 chopper 电流环）
```

控制周期固定为 **1 kHz**（`main.c` 主循环用 SysTick 定时）。所有 PID/环路参数集中在
`App\control.c` 的 `CONTROL_GetDefaultConfig()`，按你的电机整定即可。

## 5. 关于 TMC5262 寄存器表（重要）

`TMC5262` 采用 Trinamic 两相闭环步进（TMC5160 / TMC5272 家族）的寄存器架构。本项目
把**所有寄存器地址与位域集中放在 `App\tmc5262_regs.h`**。若最终 TMC5262 数据手册中
个别地址/位域不同，**只改这一个头文件即可**，驱动逻辑无需改动。

SPI 数据报为 **40 bit（5 字节），MSB 在前**：

- 第 1 字节 = 寄存器地址，`bit7 = 1` 写 / `0` 读；
- 后 4 字节 = 32 位数据（MSB 在前）；读操作的数据在同一事务的后 4 字节返回。

## 6. 关键配置默认值（`tmc5262.c` 的 `TMC5262_GetDefaultConfig`）

- 微步：64（1.8° 电机，200×64=12800 步/圈）；`TOFF=4`；`HSTRT=5`
- 电流：`IHOLD=8`、`IRUN=16`、`GLOBAL_SCALER=128`（约 50% 满量程）
- 调制/共振抑制：StealthChop 使能，`PWM_AUTOSCALE=1`、`PWM_AUTOGRAD=1`
- 编码器：正交模式、`ENC_CONST=10000`（编码器每圈 10000 计数）

这些参数请根据实际电机、供电电压、采样电阻与编码器线数调整。

## 7. 运行时命令（速度与脉冲个数可设置）

串口（USART2，115200-8-N-1，PA2 TX / PA3 RX）下发送：

| 命令    | 说明                                        |
|---------|---------------------------------------------|
| `V<pps>`  | 设置运行速度（脉冲/秒），例如 `V20000`     |
| `P<+/-n>` | 按当前速度相对移动 n 个脉冲，例如 `P1000` 或 `P-1000` |
| `A<pos>`  | 移动到绝对编码器位置                       |
| `X`       | 停止当前运动                               |
| `?`       | 帮助                                       |

也可以在代码里直接调用：

```c
CONTROL_SetSpeed(20000);      /* 速度：20000 脉冲/秒 */
CONTROL_MoveRelative(1000);   /* 移动 1000 个脉冲   */
```

这里“脉冲”指微步：64 细分下 1 圈 = 200 × 64 = 12800 脉冲。命令接口（速度、脉冲个数、
外部 Step/Dir）都按微步计，内部会自动换算成编码器计数（10000 计数/圈）来闭环，
换算系数 = 10000 / 12800 = 0.78125。

移动命令会启动一个梯形速度规划（加速 → 匀速 → 减速），目标位置 = 当前位置 ± 脉冲个数；
规划器输出作为位置给定，速度前馈叠加到速度环，最终由编码器闭环精确定位。
未执行移动命令时，仍使用外部 Step/Dir 脉冲作为位置给定。

## 8. 目录结构

```
TMC5262\
├── MDK-ARM\
│   ├── TMC5262_F407.uvprojx      Keil 工程
│   └── startup_stm32f407xx.s     启动文件
├── Core\
│   ├── Inc\
│   │   ├── core.h                Cortex-M4 最小内核访问
│   │   └── stm32f4xx.h           精简器件头（RCC/GPIO/SPI/TIM/USART）
│   └── Src\
│       ├── main.c                主程序 + 1 kHz 控制循环
│       └── system_stm32f4xx.c    SystemInit（HSI→PLL 168 MHz）
└── App\
    ├── bsp.h / bsp.c             板级支持（GPIO/SPI/编码器/Step-Dir/串口）
    ├── tmc5262_regs.h            寄存器表与位域（集中维护）
    ├── tmc5262.h / tmc5262.c     TMC5262 驱动
    └── control.h / control.c     位置/速度/FOC 电流闭环
```
