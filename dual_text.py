"""双文本名单和批次内的轨道绑定。坐标只对本次剪映窗口有效。"""
import csv
import io
import os
import re
import time
import ctypes
from ctypes import wintypes
import tkinter as tk
from tkinter import ttk

NAME = ('英文名', '英文姓名', 'english name', 'english', 'en', '姓名', '名字', '人物姓名', 'name', '中文名')
ROLE = ('英文身份', '英文称号', '身份', '人物身份', '称号', 'role', 'identity', 'title', 'description', '职位')
# 不删除空身份所在的剪映文本片段，以便下一人仍能沿用其字体和动画。
BLANK = '\u200b'


def parse_pairs(rows):
    data = [[str(c if c is not None else '').strip() for c in row] for row in rows]
    data = [row for row in data if any(row)]
    if not data:
        raise ValueError('名单为空')
    header = [s.lstrip('\ufeff').lower() for s in data[0]]
    ni = next((header.index(h) for h in NAME if h in header), None)
    ri = next((header.index(h) for h in ROLE if h in header), None)
    headed = ni is not None or ri is not None
    if headed and (ni is None or ri is None):
        raise ValueError('表头须包含姓名、身份两列，也支持「英文名、称号」。')
    if not headed:
        ni, ri = 0, 1
    result, seen = {}, set()
    for i, row in enumerate(data[int(headed):], 1 + int(headed)):
        if not headed and any(row[2:]):
            raise ValueError(f'第 {i} 行超过两列，请加表头或用 Tab 分隔姓名和身份。')
        name = row[ni] if ni < len(row) else ''
        role = row[ri] if ri < len(row) else ''
        if (not name or re.search(r'[\\/:*?"<>|\x00-\x1f]', name) or name.endswith('.')
                or re.fullmatch(r'(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?', name)
                or len(name) > 150 or BLANK in name):
            raise ValueError(f'第 {i} 行姓名为空或不能用作文件名。')
        if re.search(r'[\x00-\x1f]', role):
            raise ValueError(f'第 {i} 行身份请写成一行。')
        if name.casefold() in seen:
            raise ValueError(f'第 {i} 行姓名重复「{name}」，请区分同名角色后再导出。')
        seen.add(name.casefold())
        result[name] = role
    if not result:
        raise ValueError('表头下面没有角色')
    return result


def parse_text(text, sep=None):
    text = text.lstrip('\ufeff')
    if not sep:
        sep = '\t' if '\t' in text else ('|' if '|' in text else ',')
    return parse_pairs(csv.reader(io.StringIO(text), delimiter=sep, strict=True))


def load_pairs(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == '.xlsx':
        import openpyxl
        book = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            return parse_pairs(book.active.values)
        finally:
            book.close()
    with open(path, 'rb') as f:
        raw = f.read()
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('gb18030')
    return parse_text(text, ',' if ext == '.csv' else None)


def pick_tracks(root, image):
    """只在本地截图上标记，不在真实时间线上拖动片段。"""
    from PIL import ImageTk
    win = tk.Toplevel(root)
    win.title('双文本 · 定位剪映轨道')
    win.attributes('-topmost', True)
    win.resizable(False, False)
    w, h = image.size
    k = min(1, (root.winfo_screenwidth()-80)/w, (root.winfo_screenheight()-210)/h)
    sw, sh = round(w*k), round(h*k)
    photo = ImageTk.PhotoImage(image.resize((sw, sh)))
    step = tk.StringVar(value='① 点击姓名文字条中部，避开白色播放头和片段边缘')
    ttk.Label(win, textvariable=step, font=('Microsoft YaHei', 11, 'bold')).pack(anchor='w', padx=15, pady=12)
    canvas = tk.Canvas(win, width=sw, height=sh, highlightthickness=0, cursor='crosshair')
    canvas.pack()
    canvas.create_image(0, 0, anchor='nw', image=photo)
    bar = ttk.Frame(win)
    bar.pack(fill='x', padx=12, pady=10)
    points, result = [], []

    def mark(e):
        if len(points) >= 2:
            return
        x, y = round(e.x*w/sw), round(e.y*h/sh)
        if points and abs(y-points[0][1]) < 10:
            step.set('请选择另一条轨道，姓名和身份不能放在同一轨。')
            return
        color = ('#40e9c3', '#ffcc54')[len(points)]
        points.append((x, y))
        canvas.create_oval(e.x-7, e.y-7, e.x+7, e.y+7, outline=color, width=3, tags='mark')
        canvas.create_text(e.x+22, e.y, text=str(len(points)), fill=color, tags='mark',
                           font=('Microsoft YaHei', 11, 'bold'))
        if len(points) == 1:
            step.set('② 点击身份文字条中部，避开白色播放头和片段边缘')
        else:
            step.set('① 姓名    ② 身份     核对标记后开始，运行期间请勿操作剪映。')
            ok.configure(state='normal')

    def reset():
        points.clear()
        canvas.delete('mark')
        ok.configure(state='disabled')
        step.set('① 点击姓名文字条中部，避开白色播放头和片段边缘')

    def accept():
        result.extend(points)
        win.destroy()

    canvas.bind('<Button-1>', mark)
    ttk.Button(bar, text='重新标记', command=reset).pack(side='left')
    ok = ttk.Button(bar, text='确认并开始', command=accept, state='disabled')
    ok.pack(side='right')
    ttk.Button(bar, text='取消', command=win.destroy).pack(side='right', padx=8)
    win.bind('<Escape>', lambda _: win.destroy())
    win.update_idletasks()
    win.geometry('+%d+%d' % (max(0, (root.winfo_screenwidth()-win.winfo_width())//2),
                              max(0, (root.winfo_screenheight()-win.winfo_height())//2)))
    win.grab_set()
    root.wait_window(win)
    return result


class DualTracks:
    labels = ('姓名', '身份')

    def __init__(self, runner, click, paste):
        self.runner, self.click, self.paste = runner, click, paste
        self.window = runner.ctrl.app
        self.hwnd = self.window.NativeWindowHandle
        self.original = []
        self.expected = []
        self.dirty = set()
        self.user = ctypes.windll.user32

    def bounds(self):
        rect = wintypes.RECT()
        if not self.user.GetWindowRect(self.hwnd, ctypes.byref(rect)) or self.user.IsIconic(self.hwnd):
            raise RuntimeError('请保持剪映编辑窗口可见。')
        return rect.left, rect.top, rect.right, rect.bottom

    def check(self):
        if self.user.GetForegroundWindow() != self.hwnd or self.bounds() != self.rect:
            raise RuntimeError('剪映失去焦点或窗口位置变化，已停止写入。')

    def bind(self, picker):
        from PIL import ImageGrab
        self.window.SetActive()
        time.sleep(.45)
        self.rect = self.bounds()
        self.check()
        l, t, r, b = self.rect
        # 截取时间线区域。窗口可能有一部分位于屏幕以外。
        top = t + int((b-t)*.45)
        snapshot = ImageGrab.grab(bbox=(l, top, r, b), all_screens=True)
        points = picker(snapshot)
        if len(points) != 2:
            raise RuntimeError('已取消轨道定位，未修改文字。')
        self.points = [(l+x, top+y) for x, y in points]
        self.window.SetActive()
        time.sleep(.45)
        self.original = [self.read(i)[0] for i in (0, 1)]
        if self.original[0] == self.original[1]:
            raise RuntimeError('读到相同文字，请让两个文本框内容不同，再重新定位。')
        self.expected = self.original.copy()
        self.runner._log(f'原始姓名「{self.original[0]}」  身份「{self.original[1]}」')

    def read(self, i):
        self.check()
        self.click(*self.points[i])
        time.sleep(.26)
        tb = self.runner.get_textbox(timeout=3, dual=True)
        if not tb:
            raise RuntimeError(f'没有读到{self.labels[i]}文本框，请确认轨道可编辑并重新标记。')
        self.check()
        return tb

    def write(self, i, value, restoring=False):
        tb = self.read(i)
        if tb[0] == value:
            self.expected[i] = value
            return
        if tb[0] != self.expected[i]:
            raise RuntimeError(f'{self.labels[i]}轨内容已改变，停止以防写错轨道。')
        if not restoring and self.runner._stop.is_set():
            raise RuntimeError('已停止')
        self.dirty.add(i)
        self.expected[i] = value
        self.paste(value, tb, self.check)
        for _ in range(4):
            current = self.runner.get_textbox(timeout=1, dual=True)
            if current and current[0] == value:
                return
            time.sleep(.2)
        raise RuntimeError(f'{self.labels[i]}写入后读回不一致')

    def verify(self, values):
        for i in (0, 1):
            if self.read(i)[0] != values[i]:
                raise RuntimeError(f'{self.labels[i]}切轨复核失败，已阻止导出。')

    def replace(self, name, role):
        values = [name, role or BLANK]
        for i, value in enumerate(values):
            self.write(i, value)
        self.verify(values)
        self.check()

    def restore(self):
        if not self.dirty:
            return
        if self.user.GetForegroundWindow() != self.hwnd and self.runner._stop.is_set():
            self.window.SetActive()
            time.sleep(.4)
        for i in sorted(self.dirty):
            self.write(i, self.original[i], restoring=True)
        self.verify(self.original)
        self.dirty.clear()
        self.runner._log('已恢复并复核两条原始文字。')
