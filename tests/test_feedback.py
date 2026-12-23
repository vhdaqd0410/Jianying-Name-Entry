"""工作台提示音与事件路由。测试期间不改变系统音量，不连接剪映。"""
import importlib.util
from pathlib import Path
import sys
import tempfile
import tkinter as tk
import wave
import winsound
from unittest.mock import patch

sys.stdout.reconfigure(encoding='utf-8')
spec=importlib.util.spec_from_file_location('gb',Path(__file__).resolve().parents[1]/'gui_batch.pyw')
g=importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)


def check(label,ok):
    assert ok,label
    print('[OK]',label)


with tempfile.TemporaryDirectory() as temp, patch.object(g.App,'_start_link_polling'), \
        patch.object(winsound,'PlaySound') as play, patch.object(g.App,'_result_window'), \
        patch.object(g.App,'_run_worker'),patch.object(g.os,'startfile'):
    path=Path(temp)
    g.SETTINGS_FILE=str(path/'config.json')
    root=tk.Tk()
    a=g.App(root)
    a.open_dir_var.set(False)
    a.outdir_var.set(str(path/'output'))
    a.final_root_var.set(str(path))
    (path/'Series').mkdir()
    def events():
        return [Path(item.args[0]).stem for item in play.call_args_list]
    for name in a.cue_vars:
        with wave.open(g.resource_path('sounds/'+name+'.wav')) as clip:
            check(name+' 格式和时长',clip.getsampwidth()==2 and 0.08<clip.getnframes()/clip.getframerate()<1.0)
    a._set_names(['Ann','Ben'])
    a._approve('Series')
    root.update()
    check('选中项目立即反馈',events()==['match'] and a._notice.winfo_ismapped())
    check('异步播放',play.call_args.args[1]&winsound.SND_ASYNC)
    a.choose_route(0)
    check('切回仅输出立即隐藏提示',not a._notice)
    a.start()
    a._on_progress(1,2,'Ann','fail')
    a._on_progress(2,2,'Ben','fail')
    a._finish({'Ann':False,'Ben':False},['Ann','Ben'])
    check('首次失败提醒，后续失败和汇总不重复',events()==['match','start','fail'])
    play.reset_mock()
    a.start()
    a._finish({'Ann':True,'Ben':True},['Ann','Ben'])
    check('完整成功播放完成音',events()==['start','ok'])
    play.reset_mock()
    a.start()
    a._finish(None,['Ann','Ben'])
    check('无法启动播放失败音',events()==['start','fail'])
    play.reset_mock()
    a.start()
    a._cancel_requested=True
    a._finish(None,['Ann','Ben'])
    check('主动停止不误报',events()==['start'])
    play.reset_mock()
    a.cue_vars['start'].set(False)
    a._play_beep('start')
    a._play_beep('match')
    check('可单独静音',events()==['match'])
    a.sound_var.set(False)
    a._play_beep('ok')
    check('总开关静音',events()==['match'])
    a.options(4)
    root.update()
    def walk(w):
        for c in w.winfo_children():
            yield c
            yield from walk(c)
    frame=a.tabs.nametowidget(a.tabs.select())
    buttons=[w for w in walk(frame) if w.winfo_class()=='TButton' and w['text'].strip()=='试听']
    check('四个试听按钮均可见',len(buttons)==4 and all(w.winfo_ismapped() and
          w.winfo_rooty()+w.winfo_height()<=frame.winfo_rooty()+frame.winfo_height() for w in buttons))
    for button in buttons:button.invoke()
    check('静音仍可手动试听',events()[1:]==list(a.cue_vars))
    a._close_options()
    a.sound_var.set(True)
    a.cue_vars['start'].set(True)
    a._load_all_settings()
    check('提示音偏好持久化',not a.sound_var.get() and not a.cue_vars['start'].get())
    root.destroy()
