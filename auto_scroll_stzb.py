# -*- coding: utf-8 -*-
"""
自动滚动率土之滨界面脚本（后台模拟拖拽）
功能：向指定窗口发送鼠标按下->拖动->释放消息，不占用真实鼠标
依赖：pip install pywin32
"""
import argparse
import ctypes
import time
import sys
import win32gui
import win32con
import win32api

# 配置参数
WINDOW_TITLE = "大神桌面版"       # 窗口标题关键词（模糊匹配）
LOOP_MODE = True                # True=循环滚动直到按Ctrl+C, False=滚动指定次数后停止
SCROLL_COUNT = 10               # 滚动次数（仅在 LOOP_MODE=False 时生效）
DRAG_DISTANCE = 1000             # 每次拖动距离（像素）
SCROLL_INTERVAL = 0.5           # 每次滚动间隔（秒）
DRAG_DURATION = 0.1            # 拖动持续时间（秒）


def find_window(title_keyword):
    """查找包含指定关键词的窗口"""
    found_windows = []

    def enum_callback(hwnd, results):
        if win32gui.IsWindowVisible(hwnd):
            window_title = win32gui.GetWindowText(hwnd)
            if window_title and title_keyword.lower() in window_title.lower():
                results.append((hwnd, window_title))

    win32gui.EnumWindows(enum_callback, found_windows)
    return found_windows


def configure_console():
    # Windows GBK 控制台遇到其他窗口标题中的零宽字符时，不能直接崩溃退出。
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors='backslashreplace')


def enable_dpi_awareness():
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except (AttributeError, OSError):
        pass


def find_input_window(root):
    """选择启用的游戏输入窗口，跳过只负责显示的禁用渲染子窗口。"""
    if not win32gui.IsWindowEnabled(root):
        raise ValueError('游戏主窗口被禁用，请先关闭游戏中的模态对话框')
    candidates = []

    def collect(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd) or not win32gui.IsWindowEnabled(hwnd):
            return
        _, _, width, height = win32gui.GetClientRect(hwnd)
        if width < 100 or height < 100:
            return
        cls = win32gui.GetClassName(hwnd)
        title = win32gui.GetWindowText(hwnd)
        rank = 2 if cls == 'subWin' else (1 if title == 'GLEmulator' else 0)
        if rank:
            candidates.append((rank, width * height, hwnd))

    win32gui.EnumChildWindows(root, collect, None)
    return max(candidates)[2] if candidates else root


def drag_points(width, height, distance):
    """拖动限制在内容区中间 70%，给标题栏、边框及游戏控件留出空间。"""
    if width < 20 or height < 20:
        raise ValueError('窗口内容区过小或已最小化')
    if distance <= 0:
        raise ValueError('拖动距离必须大于 0')
    actual_distance = max(1, min(int(distance), int(height * 0.7)))
    x, center_y = width // 2, height // 2
    return (x, center_y + actual_distance // 2), (x, center_y - (actual_distance + 1) // 2)


def get_window_info(hwnd):
    """获取窗口信息"""
    try:
        rect = win32gui.GetWindowRect(hwnd)
        # 转换为客户区坐标
        client_rect = win32gui.GetClientRect(hwnd)
        width = client_rect[2]
        height = client_rect[3]
        center_x = width // 2
        center_y = height // 2
        return center_x, center_y, rect, width, height
    except Exception as e:
        print(f"获取窗口信息失败: {e}")
        return None, None, None, None, None


def simulate_drag_scroll(hwnd, center_x, center_y, distance, duration):
    """
    后台模拟鼠标拖拽滑动（从下往上）
    hwnd: 窗口句柄
    center_x, center_y: 中心点坐标（客户区坐标）
    distance: 拖动距离（像素）
    duration: 拖动持续时间（秒）
    """
    if duration <= 0:
        raise ValueError('拖动时长必须大于 0')
    _, _, width, height = win32gui.GetClientRect(hwnd)
    (start_x, start_y), (end_x, end_y) = drag_points(width, height, distance)
    lParam_start = win32api.MAKELONG(start_x, start_y)
    lParam_current = lParam_start
    win32gui.PostMessage(hwnd, win32con.WM_MOUSEMOVE, 0, lParam_start)
    time.sleep(0.01)
    pressed = False
    try:
        win32gui.PostMessage(hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lParam_start)
        pressed = True
        time.sleep(0.05)
        steps = max(1, int(duration * 100))
        for i in range(1, steps + 1):
            progress = i / steps
            current_y = round(start_y + (end_y - start_y) * progress)
            lParam_current = win32api.MAKELONG(start_x, current_y)
            win32gui.PostMessage(hwnd, win32con.WM_MOUSEMOVE, win32con.MK_LBUTTON, lParam_current)
            time.sleep(duration / steps)
    finally:
        if pressed:
            win32gui.PostMessage(hwnd, win32con.WM_LBUTTONUP, 0, lParam_current)


def auto_scroll(args=None):
    """自动滚动主函数"""
    print('=' * 60)
    print('率土之滨自动滚动脚本 (后台拖拽模式)')
    print('=' * 60)
    print(f'窗口标题关键词: {WINDOW_TITLE}')
    print(f'模式: {"循环模式 (按Ctrl+C停止)" if LOOP_MODE else f"定次模式 ({SCROLL_COUNT}次)"}')
    print(f'拖动距离: {DRAG_DISTANCE} 像素')
    print(f'拖动时长: {DRAG_DURATION} 秒')
    print(f'滚动间隔: {SCROLL_INTERVAL} 秒')
    print('=' * 60)

    # 查找窗口
    print(f'\n正在查找包含 "{WINDOW_TITLE}" 的窗口...')
    windows = [(args.hwnd, win32gui.GetWindowText(args.hwnd))] if args and args.hwnd else find_window(WINDOW_TITLE)

    if not windows:
        print(f'✗ 未找到包含 "{WINDOW_TITLE}" 的窗口')
        print('\n可用窗口列表:')
        list_all_windows()
        raise ValueError('未找到目标窗口，请确认游戏已打开，或使用 --title 指定窗口标题')

    exact = [(h, t) for h, t in windows if t == WINDOW_TITLE]
    if exact:
        windows = exact
    if len(windows) != 1:
        for handle, title in windows:
            print(f'  HWND={handle} {title}')
        raise ValueError('匹配到多个窗口，请使用 --hwnd 指定目标')
    root, title = windows[0]
    if args and args.hwnd:
        root = args.hwnd
    if not win32gui.IsWindow(root):
        raise ValueError('目标窗口已关闭，请重新查看窗口列表')
    if win32gui.IsIconic(root):
        print('游戏窗口已最小化，继续向启用的内容子窗口发送后台拖拽消息')
    hwnd = root if args and args.root_window else find_input_window(root)
    print(f'找到窗口: {title} (HWND={root})')
    print(f'输入目标: HWND={hwnd} class={win32gui.GetClassName(hwnd)} title={win32gui.GetWindowText(hwnd)} enabled={bool(win32gui.IsWindowEnabled(hwnd))}')

    # 获取窗口信息
    center_x, center_y, rect, width, height = get_window_info(hwnd)
    if center_x is None:
        print('✗ 无法获取窗口信息')
        return

    print(f'窗口位置: ({rect[0]}, {rect[1]}) - ({rect[2]}, {rect[3]})')
    print(f'客户区大小: {width} x {height}')
    print(f'拖动中心: ({center_x}, {center_y}) (客户区坐标)')
    print(f'安全拖动范围: {drag_points(width, height, DRAG_DISTANCE)}（客户区坐标，自动限制距离）')
    if args and args.dry_run:
        print('诊断完成，未发送拖拽消息')
        return

    # 执行滚动
    if LOOP_MODE:
        print(f'\n开始循环滚动... (按 Ctrl+C 停止)\n')
    else:
        print(f'\n开始滚动...\n')

    try:
        count = 0
        while True:
            if not win32gui.IsWindow(root):
                print('游戏窗口已关闭，停止滚动')
                break
            # 窗口调整大小或渲染句柄重建后，重新选取输入目标及客户区尺寸。
            hwnd = root if args and args.root_window else find_input_window(root)
            count += 1

            if LOOP_MODE:
                print(f'[{count}] 后台拖动，最大距离 {DRAG_DISTANCE}px，HWND={hwnd}')
            else:
                print(f'[{count}/{SCROLL_COUNT}] 后台拖动滑动 {DRAG_DISTANCE}px')

            # 执行后台拖拽
            simulate_drag_scroll(hwnd, center_x, center_y, DRAG_DISTANCE, DRAG_DURATION)

            time.sleep(SCROLL_INTERVAL)

            # 如果不是循环模式，滚动指定次数后退出
            if not LOOP_MODE and count >= SCROLL_COUNT:
                break

        if not LOOP_MODE:
            print(f'\n✓ 完成！共滚动 {SCROLL_COUNT} 次')

    except KeyboardInterrupt:
        print(f'\n\n✗ 用户中断 (共滚动 {count} 次)')
        sys.exit(0)
    except Exception as e:
        print(f'\n\n✗ 错误: {e}')
        import traceback
        traceback.print_exc()
        sys.exit(1)


def list_all_windows():
    """列出所有可见窗口（用于调试）"""
    all_windows = []

    def enum_callback(hwnd, results):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title:
                results.append((hwnd, title))

    win32gui.EnumWindows(enum_callback, all_windows)

    for i, (hwnd, title) in enumerate(all_windows[:30], 1):
        print(f'  {i}. HWND={hwnd} {title} [{win32gui.GetClassName(hwnd)}]')

    if len(all_windows) > 30:
        print(f'  ... 还有 {len(all_windows) - 30} 个窗口')


def list_windows():
    """列出所有可见窗口"""
    print('=' * 60)
    print('所有可见窗口列表')
    print('=' * 60)
    list_all_windows()


def main(argv=None):
    global WINDOW_TITLE, LOOP_MODE, SCROLL_COUNT, DRAG_DISTANCE, SCROLL_INTERVAL, DRAG_DURATION
    configure_console()
    enable_dpi_awareness()
    parser = argparse.ArgumentParser(description='大神桌面版后台滚动（Ctrl+C 停止）')
    parser.add_argument('command', nargs='?', choices=['list'])
    parser.add_argument('--title', default=WINDOW_TITLE)
    parser.add_argument('--hwnd', type=lambda value: int(value, 0), help='目标窗口句柄，支持十进制或 0x 十六进制')
    parser.add_argument('--count', type=int, help='只滚动指定次数；默认循环')
    parser.add_argument('--distance', type=int, default=DRAG_DISTANCE, help='最大拖动距离，自动限制在内容区内')
    parser.add_argument('--interval', type=float, default=SCROLL_INTERVAL)
    parser.add_argument('--duration', type=float, default=DRAG_DURATION)
    parser.add_argument('--root-window', action='store_true', help='向外层窗口发送输入，兼容旧客户端')
    parser.add_argument('--dry-run', action='store_true', help='只检查目标窗口和拖动范围，不发送输入')
    args = parser.parse_args(argv)
    if args.command == 'list':
        list_windows()
        return
    if args.distance <= 0 or args.duration <= 0 or args.interval < 0 or (args.count is not None and args.count <= 0):
        parser.error('距离、时长、次数必须大于 0，间隔不能小于 0')
    WINDOW_TITLE, DRAG_DISTANCE = args.title, args.distance
    SCROLL_INTERVAL, DRAG_DURATION = args.interval, args.duration
    if args.count is not None:
        LOOP_MODE, SCROLL_COUNT = False, args.count
    try:
        auto_scroll(args)
    except (ValueError, win32gui.error) as error:
        print(f'无法滚动: {error}')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
