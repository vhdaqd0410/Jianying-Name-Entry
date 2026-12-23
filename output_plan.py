"""Output plans are immutable and belong to one run. A run always uses the chosen project, without rematching."""
from dataclasses import dataclass
import os
import re
import time


# 字幕是自由文本。只在生成文件时转义 Windows 禁用字符，不改写剪映内容。
_FORBIDDEN = '\\/:*?"<>|'
_TRANSLATE = str.maketrans(_FORBIDDEN, '＼／：＊？＂＜＞｜')


def title_key(text):
    return re.sub(r'[^0-9a-z\u4e00-\u9fff]+', '', text.casefold())


def title_matches(folders, title):
    """完整剧名优先于片段。保留数字、句点后的单词，避免同系列项目错投。"""
    key = title_key(title)
    if not key:
        return []
    exact, partial = [], []
    for folder in folders:
        normalized = title_key(folder)
        if key not in normalized:
            continue
        inner = re.search(r'《([^》]+)》', folder)
        bare = re.sub(r'^(?:\d+[_\-\s]+)+', '', folder)
        if key in (normalized, title_key(inner.group(1) if inner else bare)):
            exact.append(folder)
        else:
            partial.append(folder)
    return exact or partial


def media_stem(text):
    value = text.strip()
    if not value or re.search(r'[\x00-\x1f]', value):
        raise ValueError('请将每条文字写在一行内。')
    stem = value.translate(_TRANSLATE)
    base = stem.rstrip('. ')
    stem = base + stem[len(base):].replace('.', '．').replace(' ', '　')
    if re.match(r'(?i)^(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]) *(?:\.|$)', stem):
        stem = '_' + stem
    if len(stem.encode('utf-16-le')) > 320:
        import hashlib
        stem = stem[:72] + '_' + hashlib.sha256(value.encode()).hexdigest()[:10]
    return stem


def folder_name(value):
    v = value.strip()
    if (not v or v in ('.', '..') or v.endswith('.') or re.search(r'[\\/:*?"<>|\x00-\x1f]', v)
            or re.match(r'(?i)^(con|prn|aux|nul|com\d|lpt\d)(\.|$)', v)):
        raise ValueError('文件夹名称不能包含路径分隔符、特殊字符，或以句点结尾。')
    return v


@dataclass(frozen=True)
class OutputPlan:
    output: str
    root: str = ''
    project: str = ''
    child: str = ''
    move: bool = False
    policy: str = 'ask'

    @property
    def destination(self):
        return os.path.join(self.root, self.project, self.child) if self.project else self.output

    def options(self):
        return dict(final_root=self.root, final_title=self.project, final_subdir=self.child,
                    final_move=self.move, conflict_policy=self.policy, pinned_project=self.project)

    def validate(self):
        if not self.project:
            return
        project = os.path.join(self.root, self.project)
        if not os.path.isdir(project):
            raise ValueError('所选项目已不可用。请重新选择项目或切换为仅输出。')
        base = os.path.normcase(os.path.realpath(project))
        dest = os.path.normcase(os.path.realpath(self.destination))
        if os.path.dirname(dest) != base:
            raise ValueError('归档子目录指向项目以外的位置，请更换子目录。')
        if dest == os.path.normcase(os.path.realpath(self.output)):
            raise ValueError('输出目录与归档目录相同，请改用仅输出。')


def plan_for(output, group='', root='', selected='', child='人名条', move=True, policy='ask'):
    if not output.strip() or not os.path.isabs(output):
        raise ValueError('请选择完整的输出路径。')
    folder = os.path.normpath(output)
    if group.strip():
        folder = os.path.join(folder, folder_name(group) + '_' + time.strftime('%Y%m%d'))
    if not selected:
        return OutputPlan(folder)
    if not os.path.isabs(root):
        raise ValueError('请先设置项目根目录。')
    return OutputPlan(folder, os.path.normpath(root), folder_name(selected), folder_name(child), move, policy)
