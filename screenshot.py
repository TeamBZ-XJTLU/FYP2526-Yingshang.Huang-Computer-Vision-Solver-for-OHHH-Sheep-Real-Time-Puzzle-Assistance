# screenshot.py
import os
import time

import pyautogui as pa
import pygetwindow as gw


# 确保截图保存目录存在
def ensure_dir(dir_path):
    if not os.path.exists(dir_path):
        os.makedirs(dir_path)


# 根据窗口标题获取窗口对象
def get_window(window_title):
    windows = gw.getWindowsWithTitle(window_title)
    if not windows:
        raise Exception(f"未找到标题包含「{window_title}」的窗口")
    return windows[0]


def activate_window(window):
    try:
        window.activate()
        time.sleep(0.5)
    except Exception as e:
        print(f"激活窗口失败，尝试直接操作：{e}")


def activate_window_by_title(window_title):
    target_window = get_window(window_title)
    activate_window(target_window)
    return {
        "window_title": window_title,
        "left": target_window.left + 1,
        "top": target_window.top + 1,
        "width": target_window.width - 2,
        "height": target_window.height - 2,
    }


# 根据窗口标题获取窗口的位置和大小
# 返回值：(x, y, width, height)
def get_window_rect(window_title):
    target_window = get_window(window_title)
    activate_window(target_window)

    x = target_window.left + 1
    y = target_window.top + 1
    width = target_window.width - 2
    height = target_window.height - 2
    return x, y, width, height


def get_window_context(window_title):
    x, y, width, height = get_window_rect(window_title)
    return {
        "window_title": window_title,
        "left": x,
        "top": y,
        "width": width,
        "height": height,
    }


def _resolve_save_path(save_path):
    if save_path is None:
        screenshot_dir = os.path.join("images", "screenshots")
        save_path = os.path.join(screenshot_dir, "game_screenshot.png")
    ensure_dir(os.path.dirname(save_path))
    return save_path


def capture_window_image(window_context, save_path):
    x = window_context["left"]
    y = window_context["top"]
    width = window_context["width"]
    height = window_context["height"]

    try:
        screenshot = pa.screenshot(region=(x, y, width, height))
    except Exception as e:
        raise Exception(f"截图失败：{e}")

    screenshot.save(save_path)
    print(f"窗口截图已保存至：{os.path.abspath(save_path)}")
    return save_path


# 截图游戏窗口（返回截图保存路径）
def capture_window(window_title, save_path=None):
    save_path = _resolve_save_path(save_path)
    window_context = get_window_context(window_title)
    return capture_window_image(window_context, save_path)


def capture_window_context(window_title, save_path=None):
    window_context = get_window_context(window_title)
    save_path = _resolve_save_path(save_path)
    screenshot_path = capture_window_image(window_context, save_path)
    window_context["screenshot_path"] = screenshot_path
    return window_context


if __name__ == "__main__":
    # 测试截图功能
    target_window_title = "羊了个羊"
    try:
        capture_window(target_window_title)
    except Exception as e:
        print(f"操作失败：{e}")
