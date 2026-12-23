"""工作台布局回归。替代已移除的 v1.8 折叠卡片和常驻日志断言。"""
import sys, tempfile, importlib.util, tkinter as tk
from pathlib import Path
from unittest.mock import patch
sys.stdout.reconfigure(encoding='utf-8')
spec=importlib.util.spec_from_file_location('gb',Path(__file__).resolve().parents[1]/'gui_batch.pyw')
g=importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)


def check(name,condition):
    assert condition,name
    print('[OK]',name)


with tempfile.TemporaryDirectory() as tmp,patch.object(g.App,'_start_link_polling'):
    g.SETTINGS_FILE=str(Path(tmp)/'cfg.json')
    root=tk.Tk()
    app=g.App(root)
    for geometry in ['890x648','968x808','1100x880']:
        root.geometry(geometry)
        root.update()
        for widget in [app.name_box,app.start_btn,app.preview_btn,app.footer_path,
                       app.select_all,app.path_btn,app.project_btn,app.format_label,*app.mode_buttons]:
            x=widget.winfo_rootx()-root.winfo_rootx()
            y=widget.winfo_rooty()-root.winfo_rooty()
            check(geometry+' '+str(widget),widget.winfo_ismapped() and x>=0 and y>=0 and
                  x+widget.winfo_width()<=root.winfo_width() and y+widget.winfo_height()<=root.winfo_height())
        check('两种去向同时可见',all(r[0].winfo_ismapped() and r[0].winfo_height()>=49 for r in app.routes))
        check('输入区有足够高度',app.name_box.winfo_height()>180)
    check('日志默认收起',not app.log_box.winfo_ismapped())
    app.logs()
    root.update()
    check('日志可打开',app.log_box.winfo_ismapped())
    app.log_win.withdraw()
    app.options(2)
    root.update()
    check('项目设置可见',app.tabs.index('current')==2 and app.settings.winfo_ismapped())
    app._close_options()
    app._paste_list('姓名\t身份\nAnna\tTeacher\nSam\t')
    root.update()
    check('双列粘贴自动切换',app._dual and app.second.winfo_ismapped() and app._get_names()==['Anna','Sam'])
    check('名单计数',app.counter['text']=='2 人')
    app._selected={2}
    app._selection_changed()
    check('只导出选中项',app._get_names()==['Sam'] and app._pair_data=={'Sam':''})
    app._toggle_all()
    check('恢复全部',app._get_names()==['Anna','Sam'])
    app._controls(True)
    root.update()
    check('任务期间禁止编辑',app.name_box['state']=='disabled' and app.mode_buttons[0].instate(['disabled']))
    check('暂停和停止替代启动按钮',app.pause_btn.winfo_ismapped() and app.stop_btn.winfo_ismapped() and not app.start_btn.winfo_ismapped())
    app._controls(False)
    root.update()
    check('任务后可再次编辑',app.name_box['state']=='normal' and app.start_btn.winfo_ismapped())
    root.destroy()
