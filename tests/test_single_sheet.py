"""单文本角色场景表、进度、日志与暂停控制。所有成片仅在临时目录模拟。"""
import csv
import importlib.util
import sys
import tempfile
import tkinter as tk
from pathlib import Path
from unittest.mock import patch

sys.stdout.reconfigure(encoding='utf-8')
spec = importlib.util.spec_from_file_location('gb', Path(__file__).resolve().parents[1]/'gui_batch.pyw')
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)


def check(msg, result):
    assert result, msg
    print('[OK]', msg)


with tempfile.TemporaryDirectory() as tmp, patch.object(g.App, '_start_link_polling'):
    home = Path(tmp)
    projects = home/'projects'
    project = projects/'P300《Sample Series》'
    project.mkdir(parents=True)
    out = home/'out'
    out.mkdir()
    names = ['Alice / Ally', 'B.', 'Ten years ago', '$3,000 in cash', 'A year later.']
    sheet = home/'Sample Series_角色场景表.csv'
    with sheet.open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['序号','中文名','英文名','对应集数'])
        for i, name in enumerate(names, 1):
            w.writerow([i if i<3 else '', '', name, '第一集' if i>=3 else ''])
    g.SETTINGS_FILE = str(home/'config.json')
    root = tk.Tk()
    root.geometry('890x648')
    a = g.App(root)
    a.final_root_var.set(str(projects))
    a.outdir_var.set(str(out))
    with patch.object(g.messagebox, 'showerror', side_effect=AssertionError):
        a.import_file(str(sheet))
    def wait():
        if a._candidate:root.quit()
        else:root.after(25,wait)
    root.after(25,wait)
    root.after(3000, root.quit)
    root.mainloop()
    check('上屏文字完整保留', a._get_names()==names)
    check('带标点时仍自动归档', a._candidate==project.name and a._plan().project==project.name)
    check('开始按钮与归档目录一致', '生成并归档' in a.start_btn['text'] and a.footer_path['text']==str(project/'人名条'))
    a.select_kind(False)
    check('选角色时保留归档', a._get_names()==names[:2] and a._plan().project==project.name)
    a.select_kind(True)
    check('金额场景完整', a._get_names()==names[2:])
    a._toggle_all()
    a.preview()
    root.update()
    win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and w.title()=='输出预览')
    check('预览返回按钮可见',any(c.winfo_ismapped() and c.winfo_class()=='TButton' for f in win.winfo_children() for c in f.winfo_children()))
    win.destroy()
    r=a._make_runner(a._plan(),{})
    a._runner=r
    for n in names+['../bad','A: title','con','NUL.txt','..','X?Y']:
        p=Path(r.target_path(n))
        check('路径安全 '+n,p.parent==out and p.suffix=='.mp4')
        p.write_bytes(b'x')
    check('改名后的成片可续跑',r.completed_names(names)==set(names))
    check('文件重名不覆盖',r.target_path(names[0]).endswith('(1).mp4'))
    a._running=True
    a._total=len(names)
    r._skipped=names[:1]
    a._on_progress(1,4,names[1],'running')
    check('处理中不提前计入完成',a.percent['text']=='20%')
    a._on_progress(1,4,names[1],'ok')
    check('进度包含已跳过成片',a.percent['text']=='40%')
    a.toggle_pause()
    check('第一次点击确实暂停',r.is_paused)
    a.toggle_pause()
    check('第二次点击确实继续',not r.is_paused)
    a._running=False
    a._log('导出失败 XYZ')
    root.update()
    a.level.set('异常')
    check('异常日志筛选', 'XYZ' in a.log_box.get('1.0','end') and '自动' not in a.log_box.get('1.0','end'))
    a.search.set('none')
    check('筛选不删除完整日志','XYZ' not in a.log_box.get('1.0','end') and 'XYZ' in a._log_text())
    check('日志与进度常驻',a.brief.winfo_ismapped() and a.pbar.winfo_ismapped())
    for i in range(4):
        a.options(i)
        root.update()
        check('设置页面 '+str(i),a.tabs.index('current')==i and a.tabs.nametowidget(a.tabs.select()).winfo_ismapped())
        a._close_options()
    root.destroy()
