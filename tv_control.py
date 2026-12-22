# -*- coding: utf-8 -*-
"""
电视盒子键鼠控制脚本（PC 端运行）

通过无线 ADB 控制局域网里的 Android 电视盒子：
  - 用 scrcpy 把盒子画面镜像到电脑，鼠标键盘直接操作
    （解决有些 App 的按钮遥控器方向键根本选不到的问题）
  - 自动开关 v2rayNG 的连接按钮：uiautomator dump 找按钮坐标，
    再用 input tap 点下去，不用起身找遥控器
  - 查看 VPN 是否已连接（看 tun0 网卡，不打扰电视画面）

使用前：
  1. 盒子打开 ADB 调试，和电脑在同一个局域网
  2. 把下面 BOX_IP 改成你自己盒子的局域网 IP
  3. 电脑装好 adb（platform-tools）和 scrcpy，
     放到本脚本同目录或加入 PATH 均可
"""
import glob
import os
import re
import subprocess
import sys
import time

# ←←← 改成你自己盒子的局域网 IP（这里只是占位示例）
BOX_IP = os.environ.get('TV_BOX_IP', '192.168.1.100')
DEVICE = BOX_IP + ':5555'

BASE = os.path.dirname(os.path.abspath(__file__))


def find_tool(*candidates):
    for c in candidates:
        hits = glob.glob(os.path.join(BASE, c))
        if hits:
            return hits[0]
    return candidates[-1].split('/')[-1]  # 退回 PATH 里找


ADB = find_tool('platform-tools/adb.exe', 'adb.exe', 'adb')
SCRCPY = find_tool('scrcpy/scrcpy.exe', 'scrcpy/*/scrcpy.exe',
                   'scrcpy.exe', 'scrcpy')
V2RAY_ACTIVITY = 'com.v2ray.ang/.ui.main.MainActivity'


def run(cmd, timeout=25):
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout)
        return r.stdout, r.stderr, r.returncode
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return b'', b'timeout or not found', 1


def adb(args, timeout=25, binary=False):
    out, err, rc = run([ADB, '-s', DEVICE] + args, timeout=timeout)
    if binary:
        return out, rc
    return out.decode('utf-8', 'ignore'), err.decode('utf-8', 'ignore'), rc


def ensure_device():
    """确保 adb 已连接盒子，必要时自动 adb connect（无线 ADB 偶尔掉线）"""
    for _ in range(3):
        out, _, _ = run([ADB, 'devices'], timeout=10)
        for line in out.decode('utf-8', 'ignore').splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == DEVICE and parts[1] == 'device':
                return True
        run([ADB, 'connect', DEVICE], timeout=10)
        time.sleep(1.5)
    print('  [错误] 连不上盒子 %s' % DEVICE)
    print('  请确认：盒子已开机、和电脑在同一个 WiFi/局域网、盒子的 ADB 调试已打开。')
    return False


def vpn_on():
    """通过 tun0 网卡判断 VPN 是否已连接（不干扰电视画面）"""
    out, _, _ = adb(['shell', 'ip addr show tun0 2>/dev/null'])
    return 'inet ' in out


def dump_ui():
    for _ in range(4):
        adb(['shell', 'uiautomator dump /sdcard/ui.xml >/dev/null 2>&1'],
            timeout=20)
        out, _ = adb(['exec-out', 'cat /sdcard/ui.xml'], timeout=20,
                     binary=True)
        s = out.decode('utf-8', 'ignore')
        if len(s) > 1000 and '<hierarchy' in s:
            return s
        time.sleep(1.0)
    return ''


def parse_nodes(s):
    res = []
    for m in re.finditer(r'<node ([^>]*)/?>', s):
        a = m.group(1)

        def g(k):
            mm = re.search(k + r'="([^"]*)"', a)
            return mm.group(1) if mm else ''

        res.append({'desc': g('content-desc'), 'text': g('text'),
                    'bounds': g('bounds')})
    return res


def center(bounds):
    m = re.match(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', bounds)
    if not m:
        return None
    x1, y1, x2, y2 = map(int, m.groups())
    return (x1 + x2) // 2, (y1 + y2) // 2


def set_vpn(want_on):
    """开关 v2rayNG：它的连接按钮在右下角，遥控器方向键选不到，
    所以用 uiautomator 找到按钮坐标后模拟点击。"""
    label = '开启' if want_on else '关闭'
    if not ensure_device():
        return False
    if vpn_on() == want_on:
        print('  VPN 已经是%s状态。' % label)
        return True

    adb(['shell', 'am start -n ' + V2RAY_ACTIVITY])
    time.sleep(2.0)
    fab = None
    for n in parse_nodes(dump_ui()):
        if n['desc'] in ('启动服务', '停止服务'):
            fab = center(n['bounds'])
            break
    if not fab:
        fab = (1842, 982)  # 兜底：1920x1080 下连接按钮中心

    print('  正在%s VPN，请稍候...' % label)
    adb(['shell', 'input tap %d %d' % fab])

    for i in range(15):
        time.sleep(1.0)
        if vpn_on() == want_on:
            print('  VPN 已%s。' % label)
            return True
        # 首次开启可能弹出系统“连接请求”授权框，自动点“确定/允许”
        if want_on and i in (2, 5):
            for n in parse_nodes(dump_ui()):
                if (n['text'] or n['desc']) in ('确定', '允许', 'OK', '连接'):
                    c = center(n['bounds'])
                    if c:
                        adb(['shell', 'input tap %d %d' % c])
                        break
    print('  [失败] 没有检测到状态变化，请看一下电视屏幕是否停留在 v2rayNG 界面。')
    return False


def show_status():
    if ensure_device():
        print('  VPN 状态：%s' % ('已连接' if vpn_on() else '未连接'))


def run_scrcpy():
    """打开 scrcpy 镜像窗口，用电脑鼠标键盘直接操作盒子。
    Android 7 不支持 scrcpy 音频转发（需 Android 11+），必须 --no-audio。"""
    if not ensure_device():
        return
    env = os.environ.copy()
    env['ADB'] = ADB
    print('  正在打开镜像窗口（关闭该窗口即可退出）...')
    print('  窗口里可以直接用鼠标点击盒子画面、用电脑键盘输入文字。')
    try:
        subprocess.run([SCRCPY, '-s', DEVICE, '--no-audio', '--stay-awake',
                        '--window-title', 'TV Box - Mouse & Keyboard'],
                       env=env)
    except (KeyboardInterrupt, FileNotFoundError):
        print('  [错误] 没找到 scrcpy，请确认已安装并放在脚本同目录或 PATH 里。')


def main():
    menu = [
        ('1', '用电脑键鼠控制盒子（打开 scrcpy 镜像窗口）'),
        ('2', '开启 v2rayNG 连接（自动点遥控器选不到的按钮）'),
        ('3', '关闭 v2rayNG 连接'),
        ('4', '查看 VPN 状态'),
        ('0', '退出'),
    ]
    while True:
        print()
        print('======== 电视盒子键鼠控制 (%s) ========' % BOX_IP)
        for k, name in menu:
            print('  %s. %s' % (k, name))
        try:
            choice = input('请选择: ').strip()
        except (EOFError, KeyboardInterrupt):
            break
        print()
        if choice == '1':
            run_scrcpy()
        elif choice == '2':
            set_vpn(True)
        elif choice == '3':
            set_vpn(False)
        elif choice == '4':
            show_status()
        elif choice == '0':
            break
        else:
            print('  无效选择，请输入 0-4。')
            continue
        try:
            input('\n按回车返回菜单...')
        except (EOFError, KeyboardInterrupt):
            break


if __name__ == '__main__':
    main()
