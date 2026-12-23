"""工作台界面字体。仅使用本机已有字族，不改系统字体或剪映模板。"""
from tkinter import font as tkfont

_available = set()


def init_fonts(root):
    global _available
    _available = set(tkfont.families(root))


def face(size=13, bold=False):
    # 小字号略微放大。优先用字体自带字重，避免 Tk 合成粗体糊住笔画。
    px = size + (size <= 14)
    if bold and size >= 16:
        candidates = ('思源黑体 CN Bold', '思源黑体 CN Medium', 'Noto Sans SC Medium')
    elif bold:
        candidates = ('思源黑体 CN Medium', 'Noto Sans SC Medium', 'PingFang SC Medium')
    else:
        candidates = ('思源黑体 CN Regular', 'Noto Sans SC', '思源黑体 CN Normal')
    for family in candidates:
        if family in _available:
            return (family, -px, 'normal')
    return ('Microsoft YaHei UI', -px, 'bold' if bold else 'normal')


def latin(size, bold=False):
    candidates = ('Inter SemiBold', 'Segoe UI Semibold') if bold else ('Inter Medium', 'Inter')
    for family in candidates:
        if family in _available:
            return (family, -size, 'normal')
    return ('Segoe UI', -size, 'bold' if bold else 'normal')
