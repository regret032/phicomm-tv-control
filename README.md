# phicomm-tv-control：用电脑键鼠控制电视盒子（ADB + scrcpy）

家里一台斐讯 q201 电视盒子（Android 7.1.2），有些 App 根本不是为遥控器设计的：
方向键的焦点被困在列表里，右下角的圆形按钮怎么按都选不到。
这个小工具用无线 ADB + scrcpy，把盒子画面镜像到电脑上，
直接用鼠标键盘操作；还能一键自动点掉那个遥控器选不到的开关按钮。

![原理示意](docs/intro.png)

## 功能

- **电脑键鼠控制**：scrcpy 镜像盒子画面，鼠标点击、键盘输入，和操作手机一样
- **一键开关 v2rayNG**：`uiautomator dump` 找到连接按钮坐标 → `input tap` 模拟点击 →
  轮询 `tun0` 网卡确认状态，首次弹出的系统授权框也会自动点「确定」
- **查看 VPN 状态**：只看 `tun0` 网卡，不打扰电视画面
- 双击 bat 就能用，不用敲命令

![运行截图](docs/menu.png)

## 踩过的坑

1. **遥控器选不到开关**：用 `uiautomator dump` 实测 v2rayNG 2.3.15，
   方向键焦点只能在配置列表行内移动（向上最多停在首行），
   右下角连接按钮（`content-desc="启动服务"`，bounds `[1800,940][1884,1024]`）
   和顶部工具栏都无法聚焦。解决办法就是不跟焦点较劲，
   直接 dump 界面找按钮中心坐标，用 `input tap` 点。
2. **Android 7 必须 `--no-audio`**：scrcpy 音频转发需要 Android 11+，
   老盒子不加这个参数直接起不来，只投画面和控制没问题。
3. **无线 ADB 偶尔掉线**：脚本每次操作前先 `adb devices` 检查、
   没有就自动 `adb connect` 重连；盒子上执行
   `setprop persist.adb.tcp.port 5555` 可以让端口重启后仍生效
   （前提是系统 ADB 调试开关没关）。
4. **scrcpy 启动偶发警告**：`adb reverse` 报 `more than one device/emulator`
   时 scrcpy 会自动回退到 `adb forward`，不影响投屏控制，不用管。
5. **中文输入法会吞 `input text`**：盒子默认讯飞输入法时，
   `adb shell input text` 可能被转成汉字、斜杠错乱，
   要写配置就别走输入框。

## 使用方法

前提：盒子已打开 ADB 调试，和电脑在同一个局域网；
电脑装好 Python 3、adb（platform-tools）和 scrcpy
（放到脚本同目录的 `platform-tools/`、`scrcpy/` 下，或加入 PATH）。

1. 把 `tv_control.py` 顶部的 `BOX_IP` 改成你自己盒子的局域网 IP
   （仓库里是占位示例 `192.168.1.100`），或设置环境变量 `TV_BOX_IP`
2. 双击 `电视盒子控制.bat` 打开菜单，按数字选择
3. 只想开镜像窗口的话，把 `远程键鼠控制.bat` 里的 `BOX_IP` 改好后双击

## 文件说明

| 文件 | 说明 |
| --- | --- |
| `tv_control.py` | 主脚本：菜单、scrcpy 启动、自动点开关、状态查看 |
| `电视盒子控制.bat` | 双击打开菜单 |
| `远程键鼠控制.bat` | 双击直接开 scrcpy 镜像窗口 |

## 友链

- [LINUX DO 社区](https://linux.do)：本项目在 LINUX DO 开源推广，
  感谢佬友们的反馈和监督。
