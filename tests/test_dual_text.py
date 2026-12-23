"""双文本的文件解析、双轨校验、GUI 和续跑回归。"""
import importlib.util
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
import tkinter as tk
import openpyxl

sys.stdout.reconfigure(encoding='utf-8')
base = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('gb', base / 'gui_batch.pyw')
gb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gb)
dual = gb.dual_text


def check(label, condition):
    assert condition, label
    print('[OK]', label)


def rejects(text):
    try:
        dual.parse_text(text)
    except ValueError:
        return True
    return False


expected = {'Kate': "The male lead's ex-wife", 'Lily': ''}
check('两列粘贴和空身份', dual.parse_text("姓名\t身份\nKate\tThe male lead's ex-wife\nLily\t") == expected)
check('引号和逗号', dual.parse_text('Name,Title\nA,"Director, US"') == {'A': 'Director, US'})
check('优先英文身份', dual.parse_text('序号,中文名,称号,英文名,英文身份\n1,琳,医生,Lynn,Doctor') == {'Lynn': 'Doctor'})
check('兼容插件表头', dual.parse_text('序号,中文名,称号,英文名\n1,琳,医生,Lynn') == {'Lynn': '医生'})
check('无表头和竖线', dual.parse_text('Mary Sue | Aunt') == {'Mary Sue': 'Aunt'})
check('拒绝重复姓名', rejects('Amy,Actress\namy,Director'))
check('列错位或姓名为空', rejects('Amy,A,B') and rejects('\tCEO'))
check('文件名安全', all(rejects(s) for s in ('../a,b', 'con,n', 'nul.mp4,b', 'A*,b')))
check('有表头缺身份列需提示', rejects('序号,中文名,英文名\n1,,Kit'))

with tempfile.TemporaryDirectory() as temp:
    path = Path(temp)
    book = openpyxl.Workbook()
    book.active.append(['姓名', '身份'])
    for row in expected.items():
        book.active.append(row)
    book.save(path / 'test.xlsx')
    check('真实工作簿', dual.load_pairs(path / 'test.xlsx') == expected)
    (path / 'test.csv').write_bytes('姓名,身份\nAnn,演员'.encode('gbk'))
    check('GBK CSV', dual.load_pairs(path / 'test.csv') == {'Ann': '演员'})
    runner = gb.BatchRunner(None, temp, pairs=expected)
    with patch.object(gb, 'DEFAULT_OUTDIR', str(path / 'desktop')):
        (path / 'desktop').mkdir()
        check('双文本识别默认剪映子目录', str(path / 'desktop') in runner.export_dirs())
    for filename in ('gui_batch.spec', 'gui_batch_lite.spec'):
        check(filename+' 包含截图组件', "'PIL'," not in (base / filename).read_text(encoding='utf8'))
    target = path / 'Kate.mp4'
    target.write_bytes(b'video')
    runner.saved_pairs['Kate'] = [str(target)]
    runner._record_pair('Kate')
    check('续跑准确识别', runner._matched_pairs() == {'Kate'})
    runner.pairs = {'Kate': 'Mother'}
    check('换身份不跳过', not runner._matched_pairs())
    runner.pairs = expected
    target.write_bytes(b'changed video')
    check('成片更改不跳过', not runner._matched_pairs())

    class Tracks(dual.DualTracks):
        def __init__(self):
            from unittest.mock import Mock
            self.user = Mock()
            self.hwnd = self.user.GetForegroundWindow.return_value
            self.runner = runner
            self.dirty = set()
            self.original = ['Name1', 'Role1']
            self.expected = self.original.copy()
            self.items = self.original.copy()
        def read(self, i):
            return self.items[i], i
        def paste(self, value, tb, check):
            self.items[tb[1]] = value
        def check(self):
            pass

    tracks = Tracks()
    runner.get_textbox = lambda **kwargs: (tracks.items[0] if 1 not in tracks.dirty else tracks.items[1],)
    def paste(value, tb, check):
        tracks.items[tb[1]] = value
        runner.get_textbox = lambda **kwargs: (tracks.items[tb[1]],)
    tracks.paste = paste
    tracks.replace('Lily', '')
    check('空身份不残留', tracks.items == ['Lily', dual.BLANK])
    tracks.replace('Kate', expected['Kate'])
    check('切换复核', tracks.items == ['Kate', expected['Kate']])
    tracks.restore()
    check('恢复原文', tracks.items == tracks.original)
    tracks.items[0] = 'unexpected'
    try:
        tracks.replace('Mary', 'Doctor')
        raise AssertionError('意外文字不应写入')
    except RuntimeError:
        check('错轨阻断', tracks.items[0] == 'unexpected')
    with patch.object(dual, 'DualTracks') as factory, patch.object(gb, 'T_BETWEEN_NAMES', 0):
        factory.return_value.replace.side_effect = RuntimeError('写错轨道')
        runner._export_one = lambda *args: (_ for _ in ()).throw(AssertionError('禁止导出'))
        results = runner.run(list(expected))
        check('中断不误报成功', results == dict.fromkeys(expected, False))
        check('异常触发恢复', factory.return_value.restore.called)

    gb.SETTINGS_FILE = str(path/'config.json')
    root = tk.Tk()
    root.withdraw()
    with patch.object(gb.App, '_start_link_polling'):
        app = gb.App(root)
        app._set_names(['Test A'])
        app.mode_var.set('双文本')
        app._change_mode()
        app._show_pairs(expected)
        check('界面两列回读', app._get_names() == list(expected) and app._pair_data == expected)
        app.mode_var.set('单文本')
        app._change_mode()
        check('切回保留单文本', app._get_names() == ['Test A'])
        app.mode_var.set('双文本')
        app._change_mode()
        check('双文本名单保留', app._get_names() == list(expected))
    root.destroy()
