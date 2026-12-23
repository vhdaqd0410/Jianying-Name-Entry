"""项目匹配推荐与实际输出必须分离。文件投送在隔离目录完成。"""
import sys, json, time, tempfile, tkinter as tk, importlib.util
from unittest.mock import patch
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
spec=importlib.util.spec_from_file_location('gb',Path(__file__).resolve().parents[1]/'gui_batch.pyw')
g=importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)


def check(name,condition):
    assert condition,name
    print('[OK]',name)


def write_video(self,name,snap):
    file=Path(self._outdir_actual)/(name+'.mp4')
    file.write_bytes(b'new')
    self._produced.append(str(file))
    return True


with tempfile.TemporaryDirectory() as tmp,patch.object(g.App,'_start_link_polling'),\
        patch.object(g.BatchRunner,'process_one',write_video),patch.object(g,'T_BETWEEN_NAMES',0):
    home=Path(tmp)
    projects=home/'projects'
    project=projects/'023_旧剧'
    second=projects/'023_旧剧番外'
    out=home/'out'
    project.mkdir(parents=True)
    second.mkdir()
    cfg=home/'config.json'
    cfg.write_text(json.dumps(dict(final_root=str(projects),final_title='旧剧',resume=True,
                                   output_dir=str(out),project='上次',final_conflict='overwrite')),encoding='utf8')
    g.SETTINGS_FILE=str(home/'studio_config.json')
    with patch.object(g,'app_dir',return_value=str(home)):
        g.migrate_v2()
    check('保留旧版配置',json.loads(cfg.read_text())['final_title']=='旧剧')
    root=tk.Tk()
    a=g.App(root)
    check('继承输出目录和项目库',a.outdir_var.get()==str(out) and a.final_root_var.get()==str(projects))
    check('旧剧和续跑不自动带入',not a._plan().project and not a.resume_var.get() and not a.project_var.get())
    a._set_names(['Jane'])
    r=a._make_runner(a._plan(),{})
    with patch.object(g,'match_project',side_effect=AssertionError('不应查找项目')):
        check('手输只在输出目录生成',r.run(['Jane'])=={'Jane':True} and (out/'Jane.mp4').exists())
    check('不创建归档子目录',not (project/'人名条').exists())
    path=home/'旧剧_角色场景表.csv'
    path.write_text('序号,中文名,英文名\n1,,Ada\n2,,Lin\n',encoding='utf-8-sig')
    a.import_file(str(path))
    def wait():
        if a._candidate:root.quit()
        else:root.after(30,wait)
    root.after(30,wait)
    root.after(3500,root.quit)
    root.mainloop()
    check('文件匹配仅建议',a._candidate==project.name and a._get_names()==['Ada','Lin'] and not a._plan().root)
    check('推荐不能创建目录',not (project/'人名条').exists())
    check('未确认不传递项目参数',not a._make_runner(a._plan(),{}).final_root)
    a._approve(second.name)
    approved=a._plan()
    check('可选择不同于推荐的项目',approved.project==second.name)
    check('完整去向与执行一致',a.footer_path['text']==approved.destination)
    a.preview()
    dialogs=[w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and w.title()=='输出预览']
    check('预览不创建目录',len(dialogs)==1 and not (second/'人名条').exists())
    dialogs[0].destroy()
    r=a._make_runner(approved,{})
    a._selected={2}
    a._selection_changed()
    check('勾选即退出旧归档',a._get_names()==['Lin'] and not a._plan().project)
    check('启动后参数不受界面变化影响',r.pinned_project==second.name)
    with patch.object(g,'match_project',side_effect=AssertionError('不可二次匹配')):
        r.run(['Ada'])
    check('实际投送仅进指定项目',(second/'人名条'/'Ada.mp4').exists() and not (project/'人名条').exists())
    check('仅移动本次生成文件',(out/'Jane.mp4').exists() and not (out/'Ada.mp4').exists())
    a._approve(project.name)
    a._current_plan=a._plan()
    a._finish_scope()
    check('任务结束自动退出归档',not a._plan().root)
    a._approve(project.name)
    a.name_box.insert('end','x')
    check('即使事件尚未分发也不能沿用',not a._plan().root)
    root.update()
    check('编辑清空推荐与选择',not a._candidate and not a._active_project)
    a._approve(project.name)
    ticket=a._revision
    a._paste_list('May\nJune')
    a._offer(ticket,second.name,'旧请求')
    check('迟到结果丢弃',not a._candidate and not a._active_project)
    a._approve(project.name)
    a._apply_settings(dict(final_title='旧剧',final_root=str(projects)))
    check('应用模板不自动归档',not a._plan().root)
    a._approve(project.name)
    a.set_mode('双文本')
    check('切换模式立即失效',not a._plan().root)
    a._paste_list('Jill\tCEO\nAnn\tArtist')
    a._approve(project.name)
    a.clear_names()
    check('清空不再携带归档',not a._plan().root)
    a._set_names(['Rose\tTeacher'])
    a._approve(project.name)
    a.final_subdir_var.set('另一个目录')
    check('改变子目录需要重新确认',not a._plan().root)
    for bad in ['..',r'..\escape','C:/temp','.']:
        try:a._plan(bad)
        except ValueError:check('拒绝危险子路径 '+bad,True)
        else:raise AssertionError(bad)
    a._approve(project.name)
    plan=a._plan()
    project.rename(projects/'renamed')
    try:plan.validate()
    except ValueError:check('项目失效时不改投',True)
    else:raise AssertionError('不应改投')
    root.destroy()
