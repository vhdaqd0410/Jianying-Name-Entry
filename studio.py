"""人名条工作台：任务编辑、去向确认、运行状态分离。"""
import csv
import io
import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageDraw, ImageTk
import dual_text
from output_plan import plan_for, folder_name

BG = '#F2F4F9'
PAPER = '#FFFFFF'
INK = '#19213A'
MUTED = '#64718A'
BORDER = '#E0E5EF'
ACCENT = '#5745D8'
LIGHT = '#EFEDFF'
SOFT = '#F6F7FB'
FONT = 'Microsoft YaHei UI'


def face(size=13, bold=False):
    return (FONT, -size, 'bold' if bold else 'normal')


def label(parent, text='', color=INK, size=13, bold=False, **kw):
    return tk.Label(parent, text=text, font=face(size, bold), fg=color,
                    bg=kw.pop('bg', parent['bg']), bd=0, padx=0, pady=0, **kw)


def row(parent, pad=0, gap=0, **kw):
    w = tk.Frame(parent, bg=parent['bg'], **kw)
    w.pack(fill='x', padx=pad, pady=gap)
    return w


def line(parent, pad=0, gap=0):
    tk.Frame(parent, height=1, bg=BORDER).pack(fill='x', padx=pad, pady=gap)


def icon(widget, kind, color, size=18):
    # 统一的线性图标，在不同 Windows 字体环境下不会变成方框。
    scale = 4
    im = Image.new('RGBA', (24*scale, 24*scale))
    d = ImageDraw.Draw(im)
    def coords(*p):
        return tuple(round(a*scale) for a in p)
    def stroke(*p):
        d.line(coords(*p), fill=color, width=7, joint='curve')
    def box(x,y,x1,y1,r=2):
        d.rounded_rectangle(coords(x,y,x1,y1),radius=r*scale,outline=color,width=7)
    if kind == 'logo':
        d.rounded_rectangle(coords(0,0,24,24),radius=7*scale,fill=ACCENT)
        d.rounded_rectangle(coords(4,6,20,9),radius=5,fill='#FFFFFF')
        d.rounded_rectangle(coords(4,11,15,14),radius=5,fill='#C2BBFF')
        d.rounded_rectangle(coords(4,16,11,19),radius=5,fill='#958AFF')
        d.polygon(coords(17,12,21,15,17,18),fill='white')
    elif kind == 'folder':
        stroke(2,10,22,10,20,20,3,20,2,5,9,5,11,7,20,7,20,10)
    elif kind == 'layers':
        stroke(2,8,12,3,22,8,12,13,2,8)
        stroke(2,12,12,17,22,12)
        stroke(2,16,12,21,22,16)
    elif kind == 'load':
        stroke(12,3,12,15)
        stroke(7,10,12,15,17,10)
        stroke(3,14,3,20,21,20,21,14)
    elif kind == 'paste':
        box(5,5,19,22)
        d.rounded_rectangle(coords(8,2,16,7),radius=5,fill=color)
        stroke(9,12,16,12)
        stroke(9,16,14,16)
    elif kind == 'tune':
        for y, x in ((6,8),(12,16),(18,10)):
            stroke(2,y,22,y)
            d.ellipse(coords(x-2.7,y-2.7,x+2.7,y+2.7),outline=color,fill=PAPER,width=6)
    elif kind == 'log':
        box(4,3,20,21)
        for y in (8,12,16):
            stroke(8,y,16 if y<16 else 13,y)
    elif kind == 'play':
        d.polygon(coords(6,3,21,12,6,21),fill=color)
    elif kind == 'video':
        box(2,5,16,19)
        stroke(16,10,22,6,22,18,16,14)
    elif kind == 'list':
        d.rounded_rectangle(coords(1,1,23,23),radius=22,fill=LIGHT)
        box(6,5,18,19)
        for y in (9,12,15):
            stroke(9,y,15 if y<15 else 13,y)
    return ImageTk.PhotoImage(im.resize((size,size), Image.Resampling.LANCZOS), master=widget)


def glyph(parent, kind, color=ACCENT, size=20):
    pic = icon(parent, kind, color, size)
    w = label(parent, image=pic)
    w.image = pic
    return w


def button(parent, text, command, variant='flat', symbol=None, pad=10):
    style = {'flat':'Flat', 'main':'Primary', 'soft':'Soft', 'link':'Link',
             'plain':'Plain', 'danger':'Danger'}[variant]+'.TButton'
    b = ttk.Button(parent, text=text, command=command, style=style, width=0, cursor='hand2',
                   padding=(pad, 9 if variant == 'main' else 6))
    if symbol:
        b.image = icon(b, symbol, PAPER if variant=='main' else (ACCENT if variant=='soft' else MUTED), 17)
        b.configure(image=b.image, compound='left', text='  '+text)
    return b


def check(parent, text, var):
    """用真实 BooleanVar 和键盘可操作的复选框，选中状态不依赖主题。"""
    w = tk.Checkbutton(parent, text='  '+text, variable=var, font=face(), bg=PAPER,
                       fg=INK, activebackground=PAPER, activeforeground=INK, bd=0,
                       cursor='hand2', highlightthickness=0, compound='left', indicatoron=False,
                       selectcolor=PAPER, relief='flat', overrelief='flat', offrelief='flat', anchor='w')
    pics = []
    for on in (False, True):
        im = Image.new('RGBA',(80,80))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((4,4,75,75),radius=17,fill=ACCENT if on else PAPER,
                            outline=ACCENT if on else '#B6C0D3',width=6)
        if on:
            d.line([(21,39),(34,52),(59,26)],fill=PAPER,width=9,joint='curve')
        pics.append(ImageTk.PhotoImage(im.resize((18,18), Image.Resampling.LANCZOS),master=w))
    w.images = pics
    w.configure(image=pics[0],selectimage=pics[1])
    return w


class Studio:
    def _setup_theme(self, root):
        root.configure(bg=BG)
        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('.', font=face(), foreground=INK, background=PAPER)
        style.configure('TEntry', fieldbackground=PAPER, padding=6, bordercolor=BORDER,
                        lightcolor=PAPER, darkcolor=PAPER)
        style.configure('TCombobox', padding=5, arrowsize=12, bordercolor=BORDER)
        style.map('TCombobox', fieldbackground=[('readonly', PAPER)], foreground=[('readonly',INK)])
        style.configure('Horizontal.TProgressbar', troughcolor='#EBEDF5', background=ACCENT,
                        borderwidth=0, lightcolor=ACCENT, darkcolor=ACCENT, thickness=4)
        style.configure('Vertical.TScrollbar', width=10, arrowsize=10, troughcolor=PAPER, background=BORDER)
        for key, bg, fg, hover, bold in (
                ('Flat', PAPER, INK, SOFT, False), ('Primary', ACCENT, PAPER, '#4934C4', True),
                ('Soft', LIGHT, ACCENT, '#E3DFFF', True), ('Link', PAPER, ACCENT, LIGHT, True),
                ('Plain', SOFT, MUTED, '#E9EDF5', False), ('Danger', '#FFEDEF','#BC3143','#FFDDE1',True)):
            name = key+'.TButton'
            style.layout(name, [('Button.padding', {'sticky':'nswe','children':[('Button.label',{'sticky':'nswe'})]})])
            style.configure(name, background=bg, foreground=fg, font=face(14 if key=='Primary' else 13,bold),
                            anchor='center',borderwidth=0)
            style.map(name,background=[('disabled', SOFT),('active',hover)],foreground=[('disabled','#9EA8BD')])
        style.configure('TNotebook',background=BG, borderwidth=0)
        style.configure('TNotebook.Tab',padding=(18,10),font=face(13,True))
        style.map('TNotebook.Tab',background=[('selected',PAPER)],foreground=[('selected',ACCENT)])
        self._init_state()
        self._header()
        self._footer()
        body = tk.Frame(root,bg=BG)
        body.pack(fill='both',expand=True,padx=22,pady=18)
        body.grid_columnconfigure(0,weight=1)
        body.grid_columnconfigure(1,minsize=324)
        body.grid_rowconfigure(0,weight=1)
        left = self.card(body)
        left.grid(row=0,column=0,sticky='nsew',padx=(0,16))
        side = tk.Frame(body,bg=BG,width=324)
        side.grid(row=0,column=1,sticky='nsew')
        side.grid_propagate(False)
        side.grid_columnconfigure(0,weight=1)
        side.grid_rowconfigure(0,weight=1)
        self._editor(left)
        self._destinations(side)
        self._tools()
        self._load_all_settings()
        self._refresh_templates()
        self._active_project = ''
        self._refresh_editor()
        for var in (self.outdir_var,self.final_root_var,self.final_subdir_var,self.project_var):
            var.trace_add('write',self._paths_changed)
        for var in (self.conflict_var,self.final_move_var,self.resume_var,self.transparent_var):
            var.trace_add('write',lambda *_: self._render_plan())
        self._render_plan()
        self._polling = False
        self._start_link_polling()
        root.bind('<Control-p>',lambda e:self._hotkey_toggle_pause())
        root.bind('<space>',lambda e:self._hotkey_toggle_pause())

    @staticmethod
    def card(parent):
        return tk.Frame(parent, bg=PAPER, highlightbackground=BORDER, highlightcolor=BORDER, highlightthickness=1)

    def _init_state(self):
        self._runner = self._thread = None
        self._running = self._dual = False
        self._last_fail_names, self._last_pairs = [], {}
        self._pair_data, self._draft_lists, self._templates = {}, {}, {}
        self._log_serial = self._revision = 0
        self._source = self._active_project = self._candidate = self._reason = ''
        self._approved_text = ''
        self._indices = set()
        self._selected = set()
        self._row_status = {}
        self._mutable = []
        self._snapshot = ''
        self._current_plan = None
        self._auto_title = None
        for attr, value in dict(jy_path='',outdir=self.default_output,export_dir='',final_root='',
             final_title='',final_subdir='人名条',conflict='询问',project='',draft='',ffmpeg=self.ffmpeg_default,
             mode='单文本',link_status='检测中',res='不修改',fps='不修改',progress_text='就绪',
             prog='',time='').items():
            setattr(self,attr+'_var',tk.StringVar(self.root,value=value))
        for attr,value in dict(auto_run=False,final_move=True,transparent=False,open_dir=True,resume=False).items():
            setattr(self,attr+'_var',tk.BooleanVar(self.root,value=value))
        self.draft_history = self._load_history()
        self.final_title_entry = None

    def _header(self):
        head = tk.Frame(self.root,bg=PAPER)
        head.pack(fill='x')
        inner = row(head,22,14)
        glyph(inner,'logo',size=36).pack(side='left')
        label(inner,'人名条工作台',size=20,bold=True).pack(side='left',padx=(11,9))
        label(inner,'  LITE  ' if self.lite else '  V3.0  ',ACCENT,11,True,bg=LIGHT).pack(side='left',ipady=2)
        for text, symbol, command in [('设置','tune',self.options),('运行日志','log',self.logs),
                                       ('剪映','video',lambda:self.options(0))]:
            b=button(inner,text,command,symbol=symbol)
            b.pack(side='right',padx=2)
            if symbol!='log':
                self._mutable.append(b)
        tk.Frame(inner,width=1,height=18,bg=BORDER).pack(side='right',padx=12)
        label(inner, textvariable=self.link_status_var,color=MUTED,size=12).pack(side='right')
        self.link_canvas=tk.Canvas(inner,bg=PAPER,width=16,height=16,highlightthickness=0)
        self.link_canvas.pack(side='right',padx=3)
        self.link_dot=self.link_canvas.create_oval(4,4,12,12,fill='#A0A9BE',outline='')
        line(head)

    def _editor(self, parent):
        top = row(parent,18,(17,14))
        label(top,'人物名单',size=17,bold=True).pack(side='left')
        self.counter = label(top,'0 人',MUTED,12)
        self.counter.pack(side='left',padx=9)
        self.mode_box=tk.Frame(top,bg=SOFT,padx=3,pady=3)
        self.mode_box.pack(side='right')
        self.mode_buttons=[]
        for text in ('单文本','双文本'):
            b=button(self.mode_box,text,lambda m=text:self.set_mode(m),'plain',pad=14)
            b.configure(padding=(13,5))
            b.pack(side='left')
            self.mode_buttons.append(b)
            self._mutable.append(b)
        tools=row(parent,18,(0,13))
        for text,command,style,symbol in [('导入名单',self.import_file,'soft','load'),
                                          ('粘贴',self.paste_names,'plain','paste'),
                                          ('清空',self.clear_names,'flat',None)]:
            b=button(tools,text,command,style,symbol)
            b.pack(side='left',padx=(0,6))
            self._mutable.append(b)
        self.select_all=button(tools,'全选',self._toggle_all,'link')
        self.select_all.pack(side='right')
        self._mutable.append(self.select_all)
        box=self.card(parent)
        box.pack(fill='both',expand=True,padx=18)
        columns=tk.Frame(box,bg=SOFT,height=34)
        columns.pack(fill='x')
        columns.pack_propagate(False)
        label(columns,'选择',MUTED,12).place(x=12,y=8)
        label(columns,'姓名',MUTED,12,True).place(x=70,y=8)
        self.second=label(columns,'身份（选填）',MUTED,12,True)
        self.single_hint=label(columns,'每行一人',MUTED,12)
        line(box)
        self.gutter=tk.Canvas(box,bg=PAPER,width=59,highlightthickness=0,cursor='hand2')
        self.gutter.pack(side='left',fill='y')
        self.gutter.bind('<Button-1>',self._check_line)
        bar=ttk.Scrollbar(box,orient='vertical')
        bar.pack(side='right',fill='y')
        def scroll(a,b):
            bar.set(a,b)
            self._paint_gutter()
        self.name_box=tk.Text(box,width=1,height=1,wrap='none',bg=PAPER,fg=INK,insertbackground=ACCENT,
                              font=face(15),padx=10,pady=7,spacing1=6,spacing3=6,undo=True,
                              relief='flat',bd=0,highlightthickness=0,yscrollcommand=scroll,
                              selectbackground='#DCD8FF',selectforeground=INK,tabstyle='tabular')
        self.name_box.pack(fill='both',expand=True)
        bar.config(command=self.name_box.yview)
        self.name_box.bind('<<Modified>>',self._modified)
        self.name_box.bind('<<Paste>>',self._paste_event)
        self.name_box.bind('<Configure>',self._resize_columns)
        self.name_box.bind('<FocusIn>',lambda e:self.empty.place_forget())
        self.name_box.bind('<FocusOut>',lambda e:self.root.after_idle(self._empty_hint))
        for name,color in (('run','#FFF2CD'),('ok','#E0F7EE'),('fail','#FFE9EE'),('pick',LIGHT)):
            self.name_box.tag_configure('hl_'+name,background=color)
        self.empty=tk.Frame(box,bg=PAPER,cursor='xterm')
        glyph(self.empty,'list',size=54).pack(pady=(0,9))
        label(self.empty,'导入表格，或点这里直接输入',INK,14,True).pack()
        self.empty_tip=label(self.empty,'',MUTED,12)
        self.empty_tip.pack(pady=(6,0))
        for w in [self.empty]+self.empty.winfo_children():
            w.bind('<Button-1>',lambda e:self.name_box.focus_set())
        strip=row(parent,18,13)
        self.source_label=label(strip,'',MUTED,12,anchor='w',width=1)
        self.source_label.pack(side='left',fill='x',expand=True)
        self.scope_label=label(strip,'',ACCENT,12,True)
        self.scope_label.pack(side='right')
        self._resize_columns()

    def _destinations(self,side):
        dest=self.card(side)
        dest.grid(row=0,column=0,sticky='nsew')
        label(dest,'成片去向',size=17,bold=True).pack(anchor='w',padx=18,pady=(18,12))
        self.routes=[]
        for i,(title,sym) in enumerate([('仅输出','folder'),('项目归档','layers')]):
            if self.lite and i: break
            card=tk.Frame(dest,bg=PAPER,highlightthickness=1,cursor='hand2')
            card.pack(fill='x',padx=17,pady=(0,10))
            head=row(card,12,(10,4))
            badge=glyph(head,sym,ACCENT)
            badge.pack(side='left')
            lb=label(head,title,size=14,bold=True)
            lb.pack(side='left',padx=7)
            dot=tk.Canvas(head,width=18,height=18,bg=PAPER,highlightthickness=0)
            dot.pack(side='right')
            desc=label(card,color=MUTED,size=12,anchor='w',justify='left',wraplength=253)
            desc.pack(fill='x',padx=12,pady=(0,10))
            for w in (card,head,badge,lb,dot,desc):
                w.bind('<Button-1>',lambda e,n=i: self.choose_route(n))
            self.routes.append((card,head,badge,lb,dot,desc))
        info=row(dest,16)
        self.path_btn=button(info,'更改输出目录',self.pick_dir,'link',pad=3)
        self.path_btn.pack(side='left')
        self._mutable.append(self.path_btn)
        if not self.lite:
            self.project_btn=button(info,'选择项目',self.project_dialog,'link',pad=3)
            self.project_btn.pack(side='right')
            self._mutable.append(self.project_btn)
        self.route_note=label(dest,color=MUTED,size=12,justify='left',anchor='nw',wraplength=278)
        self.route_note.pack(fill='both',expand=True,padx=18,pady=(4,8))
        opts=self.card(side)
        opts.grid(row=1,column=0,sticky='ew',pady=(14,0))
        header=row(opts,18,(13,5))
        label(header,'导出选项',size=15,bold=True).pack(side='left')
        self.format_label=label(header,'MP4',ACCENT,12,True)
        self.format_label.pack(side='right')
        for text,var in [('导出后转透明通道 MOV',self.transparent_var),('断点续跑，跳过已有成片',self.resume_var),
                         ('完成后打开目录',self.open_dir_var)]:
            c=check(opts,text,var)
            c.pack(anchor='w',padx=17,pady=3)
            self._mutable.append(c)
        tk.Frame(opts,height=10,bg=PAPER).pack()

    def _footer(self):
        base=tk.Frame(self.root,bg=PAPER)
        base.pack(side='bottom',fill='x')
        self.pbar=ttk.Progressbar(base,mode='determinate')
        line(base)
        strip=row(base,22,(12,14))
        actions=tk.Frame(strip,bg=PAPER)
        actions.pack(side='right',padx=(15,0))
        self.start_btn=button(actions,'开始批量',self.start,'main','play',19)
        self.preview_btn=button(actions,'预览',self.preview,'plain',pad=14)
        self.rerun_btn=button(actions,'重跑失败',self.rerun_failed,'link')
        self.stop_btn=button(actions,'停止',self.stop,'danger')
        self.pause_btn=button(actions,'暂停',self.toggle_pause,'soft')
        self.stop_btn.configure(state='disabled')
        self.pause_btn.configure(state='disabled')
        self.rerun_btn.configure(state='disabled')
        self._controls(False)
        self.footer_title=label(strip,'',size=14,bold=True,anchor='w')
        self.footer_title.pack(fill='x')
        self.footer_path=label(strip,'',MUTED,12,anchor='w',justify='left')
        self.footer_path.pack(fill='x',pady=(3,0))
        self.footer_path.bind('<Configure>',lambda e:self.footer_path.configure(wraplength=max(300,e.width-4)))
        self.footer_path.bind('<Button-1>',lambda e:self.copy_destination())
        self.footer_path.configure(cursor='hand2')
        self.live=tk.Frame(base,bg=PAPER)
        label(self.live,textvariable=self.progress_text_var,size=13,bold=True,anchor='w',width=1).pack(side='left',fill='x',expand=True)
        label(self.live,textvariable=self.time_var,color=MUTED,size=12).pack(side='right')
        label(self.live,textvariable=self.prog_var,color=ACCENT,size=12).pack(side='right',padx=10)

    def _controls(self, running):
        for w in (self.start_btn,self.preview_btn,self.rerun_btn,self.pause_btn,self.stop_btn):
            w.pack_forget()
        items=(self.stop_btn,self.pause_btn) if running else (self.start_btn,self.preview_btn)
        for w in items:
            w.pack(side='right',padx=(8,0))
        if not running and self._last_fail_names:
            self.rerun_btn.pack(side='right')
        for b in self._mutable:
            b.configure(state='disabled' if running else 'normal')
        if hasattr(self,'name_box'):
            self.name_box.configure(state='disabled' if running else 'normal')
        if running:
            self.pbar.pack(fill='x',padx=22)
            self.live.pack(fill='x',padx=22,pady=(6,10))
        elif hasattr(self,'pbar'):
            self.pbar.pack_forget()


    def _tools(self):
        self.log_win=tk.Toplevel(self.root)
        self.log_win.withdraw()
        self.log_win.title('运行日志')
        self.log_win.geometry('720x500')
        self.log_win.protocol('WM_DELETE_WINDOW',self.log_win.withdraw)
        self.log_win.configure(bg=PAPER)
        head=row(self.log_win,16,12)
        label(head,'运行日志',size=17,bold=True).pack(side='left')
        for name,fn in [('清空',self.clear_log),('导出',self.export_log),('复制',self.copy_log)]:
            button(head,name,fn,'plain').pack(side='right',padx=4)
        self.log_box=tk.Text(self.log_win,state='disabled',relief='flat',font=face(13),bg=SOFT,fg=INK,
                             padx=15,pady=12,wrap='word',spacing3=3)
        self.log_box.pack(fill='both',expand=True,padx=16,pady=(0,14))
        top=self.settings=tk.Toplevel(self.root)
        top.withdraw()
        top.title('工作台设置')
        top.configure(bg=PAPER)
        top.protocol('WM_DELETE_WINDOW',self._close_options)
        top.bind('<Escape>',lambda e:self._close_options())
        self.tabs=ttk.Notebook(top)
        self.tabs.pack(fill='both',expand=True,padx=18,pady=15)

        def page(title):
            frame=tk.Frame(self.tabs,bg=PAPER,padx=14,pady=15)
            self.tabs.add(frame,text=title)
            return frame

        def field(parent,title,variable,pick=None):
            label(parent,title,INK,13,True).pack(anchor='w',pady=(9,5))
            strip=row(parent)
            if pick:
                button(strip,'浏览',pick,'soft').pack(side='right',padx=(8,0))
            entry=ttk.Entry(strip,textvariable=variable,width=44)
            entry.pack(fill='x',expand=True)
            return entry

        def actions(parent,items):
            bar=row(parent,0,9)
            for title,fn in items:
                button(bar,title,fn,'plain').pack(side='left',padx=(0,8))

        jy=page('剪映')
        field(jy,'剪映程序路径',self.jy_path_var,self.pick_jianying)
        actions(jy,[('自动探测',self.auto_detect_jianying),('启动剪映',self.launch_jianying)])
        field(jy,'剪映导出目录（自动查找失败时填写）',self.export_dir_var,self.pick_export_dir)
        line(jy,gap=16)
        label(jy,'最近的草稿',size=13,bold=True).pack(anchor='w')
        self.draft_combo=ttk.Combobox(jy,textvariable=self.draft_var,values=self.draft_history)
        self.draft_combo.pack(fill='x',pady=8)
        def open_editor():
            self._close_options()
            self.open_draft()
        self.draft_combo.bind('<Return>',lambda e:open_editor())
        check(jy,'打开草稿后自动开始当前名单',self.auto_run_var).pack(anchor='w')
        actions(jy,[('打开草稿并选字幕',open_editor)])
        export=page('输出')
        field(export,'输出目录',self.outdir_var,self.pick_dir)
        if not self.lite:
            field(export,'批次子目录（可选，自动追加日期）',self.project_var)
        field(export,'FFmpeg 路径',self.ffmpeg_var,self.pick_ffmpeg)
        label(export,'透明 MOV 使用黑底抠像，光晕处可能有残留。',MUTED,12).pack(anchor='w',pady=8)
        label(export,'分辨率与帧率沿用剪映导出窗口的设置。',MUTED,12).pack(anchor='w')
        if not self.lite:
            archive=page('项目归档')
            field(archive,'项目根目录',self.final_root_var,self.pick_final_root)
            field(archive,'项目内子文件夹',self.final_subdir_var)
            bar=row(archive,0,14)
            label(bar,'同名处理',bold=True).pack(side='left')
            ttk.Combobox(bar,values=('询问','覆盖','自动改名','跳过'),width=12,state='readonly',
                         textvariable=self.conflict_var).pack(side='left',padx=14)
            check(archive,'归档后移走输出目录中的成片（关闭则保留一份）',self.final_move_var).pack(anchor='w')
            label(archive,'匹配只提供建议。选择项目并确认后，本次任务才会归档。',MUTED,12).pack(anchor='w',pady=12)
        templates=page('模板与备份')
        label(templates,'输出预设',bold=True).pack(anchor='w')
        self.tpl_combo=ttk.Combobox(templates,state='readonly')
        self.tpl_combo.pack(fill='x',pady=10)
        self.tpl_combo.bind('<<ComboboxSelected>>',self._tpl_selected)
        actions(templates,[('另存为模板',self.save_template),('删除模板',self.delete_template)])
        line(templates,gap=14)
        actions(templates,[('备份配置',self.backup_config),('恢复配置',self.restore_config)])
        label(templates,'应用模板或恢复配置后，本次任务会回到仅输出。',MUTED,12).pack(anchor='w',pady=8)
        tail=row(top,20,(0,14))
        button(tail,'使用帮助',self.show_help,'link').pack(side='left')
        button(tail,'完成',self._close_options,'main',pad=23).pack(side='right')

    def logs(self):
        self.log_win.deiconify()
        self.log_win.lift()
        self.log_box.see('end')

    def options(self,index=1):
        if self._running: return
        self.tabs.select(index)
        top=self.settings
        top.transient(self.root)
        top.geometry('570x494+%d+%d'%(max(0,self.root.winfo_rootx()+(self.root.winfo_width()-570)//2),
                                      max(0,self.root.winfo_rooty()+32)))
        top.deiconify()
        top.lift()
        top.grab_set()

    def _close_options(self):
        self.settings.grab_release()
        self.settings.withdraw()
        self._save_all_settings()
        self._render_plan()

    def _resize_columns(self,e=None):
        self._tab=max(150,int((e.width if e else max(415,self.name_box.winfo_width()))*.42))
        self.name_box.configure(tabs=(self._tab,))
        if self._dual:
            self.second.place(x=70+self._tab,y=8)
            self.single_hint.place_forget()
        else:
            self.second.place_forget()
            self.single_hint.place(relx=1,x=-14,y=8,anchor='ne')

    def set_mode(self,mode):
        if self._running: return
        self.mode_var.set(mode)
        self._change_mode()

    def _change_mode(self,event=None):
        active=self.mode_var.get()=='双文本'
        if self._dual == active: return
        self._draft_lists[self._dual]=self._text()
        self._dual=active
        self._replace_text(self._draft_lists.get(active,''))
        self._resize_columns()

    def _text(self):
        return self.name_box.get('1.0','end-1c')

    def _replace_text(self,text):
        if self._running: return
        self.name_box.delete('1.0','end')
        self.name_box.insert('1.0',text)
        self.name_box.edit_reset()
        self.name_box.edit_modified(False)
        self._reset_batch()

    def _modified(self,event=None):
        if not self.name_box.edit_modified(): return
        self.name_box.edit_modified(False)
        if self._text()!=self._snapshot:
            previous=self._selected.copy() if self._snapshot.count('\n')==self._text().count('\n') else set()
            self._reset_batch()
            if previous:
                self._selected=previous & self._indices
                self._scope()
                self._render_plan()

    def _reset_batch(self):
        self._snapshot=self._text()
        self._source=''
        self._selected.clear()
        self._row_status.clear()
        self._last_fail_names=[]
        self._last_pairs={}
        self._active_project=self._candidate=self._approved_text=self._reason=''
        self.final_title_var.set('')
        self._revision+=1
        self._auto_title=None
        self.rerun_btn.pack_forget()
        self.live.pack_forget()
        self.pbar.configure(value=0)
        for tag in ('hl_run','hl_ok','hl_fail','hl_pick'):
            self.name_box.tag_remove(tag,'1.0','end')
        self._refresh_editor()
        self._render_plan()

    def _refresh_editor(self):
        for i,b in enumerate(self.mode_buttons):
            b.configure(style='Soft.TButton' if i==int(self._dual) else 'Plain.TButton')
        self._indices={i for i,s in enumerate(self._text().split('\n'),1) if s.strip()}
        self.counter.configure(text=f'{len(self._indices)} 人')
        self.empty_tip.configure(text='姓名和身份用 Tab 分隔，身份可以留空' if self._dual else '支持 Excel、CSV、TXT 和直接粘贴')
        self.source_label.configure(text=self._source or ('开始后依次标记姓名、身份两条轨道' if self._dual else '请先在剪映中选中姓名文字条'))
        self._empty_hint()
        self._scope()
        self.root.after_idle(self._paint_gutter)

    def _empty_hint(self):
        if not self._text() and self.root.focus_get()!=self.name_box:
            self.empty.place(relx=.5,rely=.55,anchor='center')
        else:
            self.empty.place_forget()

    def _paint_gutter(self,*args):
        if not hasattr(self,'name_box') or not hasattr(self,'_indices'): return
        g=self.gutter
        g.delete('all')
        i=int(self.name_box.index('@0,0').split('.')[0])
        while True:
            info=self.name_box.dlineinfo(f'{i}.0')
            if not info: break
            if i in self._indices:
                y=info[1]+info[3]//2
                on=i in self._selected
                g.create_rectangle(10,y-7,24,y+7,outline=ACCENT if on else '#C4CCDB',fill=ACCENT if on else PAPER)
                if on:g.create_line(13,y,16,y+3,22,y-4,width=2,fill=PAPER)
                color={'ok':'#14886B','fail':'#C03854','running':ACCENT}.get(self._row_status.get(i),MUTED)
                g.create_text(51,y,anchor='e',text=i,fill=color,font=face(12))
            i+=1
            if i>int(self.name_box.index('end-1c').split('.')[0]): break

    def _scope(self):
        n=len(self._selected)
        self.scope_label.configure(text=f'只做勾选的 {n} 人' if n else ('未勾选时处理全部' if self._indices else ''))
        self.select_all.configure(text='取消勾选' if n else '全选')
        self.name_box.tag_remove('hl_pick','1.0','end')
        for i in self._selected:
            self.name_box.tag_add('hl_pick',f'{i}.0',f'{i}.end')
        self._paint_gutter()

    def _check_line(self,e):
        i=int(self.name_box.index('@0,%d'%e.y).split('.')[0])
        info=self.name_box.dlineinfo(f'{i}.0')
        if not self._running and i in self._indices and info and info[1]<=e.y<info[1]+info[3]:
            self._selected.symmetric_difference_update([i])
            self._selection_changed()

    def _toggle_all(self):
        if self._running: return
        self._selected=set() if self._selected else self._indices.copy()
        self._selection_changed()

    def _selection_changed(self):
        self._active_project=self._approved_text=''
        self._last_fail_names=[]
        self.live.pack_forget()
        self.rerun_btn.pack_forget()
        self._scope()
        self._render_plan()

    def _set_names(self,names):
        self._replace_text('\n'.join(names))

    def clear_names(self):
        self._replace_text('')
        self.name_box.focus_set()

    def _get_names(self):
        if self._snapshot!=self._text():
            self._reset_batch()
        lines=self._text().split('\n')
        rows=[s for i,s in enumerate(lines,1) if s.strip() and (not self._selected or i in self._selected)]
        self._pair_data={}
        if not rows: return []
        try:
            if self._dual:
                self._pair_data=dual_text.parse_text('\n'.join(rows))
                return list(self._pair_data)
            names=[]
            for row_text in rows:
                if '\t' in row_text:
                    raise ValueError('检测到多列。请切换双文本，或只粘贴姓名一列。')
                names.append(folder_name(row_text))
            return list(dict.fromkeys(names))
        except Exception as ex:
            raise ValueError('名单需要检查\n'+str(ex)) from ex

    def _paste_event(self,event=None):
        if self._running:return 'break'
        try:
            text=self.root.clipboard_get()
            if '\n' in text or '\t' in text:
                self._paste_list(text)
                return 'break'
        except Exception as ex:
            messagebox.showwarning('无法粘贴',str(ex),parent=self.root)
            return 'break'

    def _paste_list(self,text):
        if self._dual:
            self._show_pairs(dual_text.parse_text(text))
        else:
            rows=[s.strip('\r') for s in text.splitlines() if s.strip()]
            if any('\t' in s for s in rows):
                pairs=dual_text.parse_text(text)
                self.set_mode('双文本')
                self._show_pairs(pairs)
            else:
                self._set_names(rows)
        self._log('已粘贴名单，本次仅输出。')

    def paste_names(self):
        try:self._paste_list(self.root.clipboard_get())
        except Exception as ex:messagebox.showwarning('无法粘贴',str(ex),parent=self.root)

    def import_file(self,path=None,auto_preview=True):
        if self._running: return
        path=path or filedialog.askopenfilename(title='导入人物名单',filetypes=[
            ('名单文件','*.xlsx *.csv *.txt *.tsv'),('所有文件','*.*')])
        if not path:return
        try:
            if self._dual:
                self._show_pairs(dual_text.load_pairs(path))
            else:
                ext=os.path.splitext(path)[1].lower()
                if ext=='.xlsx':
                    import openpyxl
                    book=openpyxl.load_workbook(path,read_only=True,data_only=True)
                    try:rows=list(book.active.values)
                    finally:book.close()
                else:
                    with open(path,'rb') as f:data=f.read()
                    try:text=data.decode('utf-8-sig')
                    except UnicodeDecodeError:text=data.decode('gb18030')
                    sep='\t' if ext=='.tsv' or (ext=='.txt' and '\t' in text) else ','
                    rows=list(csv.reader(io.StringIO(text),delimiter=sep))
                if not rows:raise ValueError('文件为空。')
                header=[str(x or '').strip().lower() for x in rows[0]]
                col=next((header.index(k) for k in dual_text.NAME if k in header),None)
                if col is None:col=self._detect_english_col(header)
                names=[]
                for cells in rows[int(col is not None):]:
                    pool=cells if col is None else cells[col:col+1]
                    value=next((str(c).strip() for c in pool if c and self._is_english_name(str(c))),None)
                    if value:names.append(value)
                if not names:raise ValueError('未找到英文名列，请检查表头和姓名。')
                self._set_names(list(dict.fromkeys(names)))
            self._source=os.path.basename(path)
            self._fill_title_from_path(path)
            self._refresh_editor()
            self._log(f'导入 {self._source}，共 {len(self._indices)} 人。')
            if auto_preview:self._run_match_preview_async()
        except Exception as ex:
            messagebox.showerror('导入失败',str(ex),parent=self.root)

    def load_csv(self,auto_preview=True):
        self.import_file(auto_preview=auto_preview)

    def load_txt(self,auto_preview=True):
        self.import_file(auto_preview=auto_preview)


    def _paths_changed(self,*args):
        self._revision+=1
        self._active_project=self._approved_text=self._candidate=self._reason=''
        if self._source and not self._running and self.final_root_var.get().strip():
            ticket=self._revision
            self.root.after_idle(lambda:self._run_match_preview_async() if ticket==self._revision else None)
        self._render_plan()

    def _run_match_preview_async(self):
        if self.lite or not self._source or not self.final_root_var.get().strip():return
        self._revision+=1
        ticket=self._revision
        base=self.final_root_var.get().strip()
        title=self.final_title_var.get().strip()
        names=self._get_names()
        self._reason='正在查找匹配项目…'
        self._render_plan()
        def work():
            project,reason=self.match(base,title,names)
            try:self.root.after(0,self._offer,ticket,project,reason)
            except (RuntimeError,tk.TclError):pass
        threading.Thread(target=work,daemon=True).start()

    def _offer(self,ticket,project,reason):
        if self._revision!=ticket or self._running or self._active_project:return
        self._candidate=project or ''
        self._reason=reason
        self._render_plan()

    def choose_route(self,archive):
        if self._running:return
        if not archive:
            self._active_project=self._approved_text=''
            self._render_plan()
        elif not self.lite:self.project_dialog()

    def preview_final_match(self,auto=False):
        if auto:self._run_match_preview_async()
        else:self.project_dialog()

    def _approve(self,project):
        if self.lite or not project or self._running:raise ValueError('请先选择项目。')
        plan=self._plan(project)
        plan.validate()
        self._revision+=1
        self._candidate=project
        self._reason='本次手动选择'
        self._active_project=project
        self._approved_text=self._text()
        self._render_plan()
        self._log('本次已选择项目：'+plan.destination)

    def project_dialog(self):
        if self._running or self.lite:return
        if not self._indices:
            messagebox.showinfo('选择项目','请先导入或输入本次名单。',parent=self.root)
            return
        base=self.final_root_var.get().strip()
        if not base:
            self.pick_final_root()
            base=self.final_root_var.get().strip()
        if not base:return
        top=tk.Toplevel(self.root)
        top.title('选择本次归档项目')
        top.configure(bg=PAPER)
        top.transient(self.root)
        top.geometry('620x490+%d+%d'%(max(0,self.root.winfo_rootx()+100),max(0,self.root.winfo_rooty()+28)))
        top.grab_set()
        label(top,'选择本次归档项目',size=18,bold=True).pack(anchor='w',padx=22,pady=(18,4))
        label(top,base,MUTED,12).pack(anchor='w',padx=22)
        query=tk.StringVar()
        entry=ttk.Entry(top,textvariable=query)
        entry.pack(fill='x',padx=22,pady=(14,4))
        label(top,'输入关键词筛选，点击列表中的项目查看完整路径。',MUTED,12).pack(anchor='w',padx=22)
        tail=tk.Frame(top,bg=PAPER)
        area=tk.Frame(top,bg=PAPER)
        area.pack(side='bottom',fill='x',padx=22,pady=(4,16))
        path=label(area,'正在读取项目…',MUTED,12,justify='left',wraplength=566,anchor='w')
        path.pack(fill='x',pady=(2,9))
        actions=row(area)
        tail.pack(fill='both',expand=True,padx=22)
        box=tk.Listbox(tail,bg=SOFT,fg=INK,selectbackground=LIGHT,selectforeground=ACCENT,
                       relief='flat',bd=0,highlightthickness=0,activestyle='none',exportselection=False,font=face(15))
        bar=ttk.Scrollbar(tail,command=box.yview)
        bar.pack(side='right',fill='y')
        box.configure(yscrollcommand=bar.set)
        box.pack(fill='both',expand=True,pady=8)
        choices=[]
        def preview(*_):
            selected=box.curselection()
            ok.configure(state='normal' if selected else 'disabled')
            if not selected:
                path.configure(text='未选中项目，取消后保留当前设置。')
                return
            try:
                plan=self._plan(box.get(selected[0]))
                path.configure(text=('移入  ' if plan.move else '复制到  ')+plan.destination+'    ·    同名'+self.conflict_var.get())
            except ValueError as ex:
                path.configure(text=str(ex))
                ok.configure(state='disabled')
        def fill(*_):
            box.delete(0,'end')
            chosen=self._active_project or self._candidate
            hits=[p for p in choices if query.get().strip().casefold() in p.casefold()]
            for i,p in enumerate(hits):
                box.insert('end',p)
                if p==chosen:
                    box.selection_set(i)
                    box.see(i)
            preview()
        def confirm(*_):
            if not box.curselection():return
            try:self._approve(box.get(box.curselection()[0]))
            except ValueError as ex:
                messagebox.showwarning('无法归档',str(ex),parent=top)
                return
            top.destroy()
        ok=button(actions,'确认归档',confirm,'main')
        ok.pack(side='right')
        ok.configure(state='disabled')
        button(actions,'取消',top.destroy,'plain').pack(side='right',padx=10)
        button(actions,'归档设置',lambda:(top.destroy(),self.options(2)),'link').pack(side='left')
        box.bind('<<ListboxSelect>>',preview)
        box.bind('<Double-Button-1>',confirm)
        query.trace_add('write',fill)
        top.bind('<Escape>',lambda e:top.destroy())
        def loaded(items,error):
            if not top.winfo_exists():return
            choices.extend(items)
            fill()
            if error or not choices:path.configure(text=error or '此目录下没有可选项目。')
        def worker():
            try:
                with os.scandir(base) as it:items=sorted(e.name for e in it if e.is_dir())
                error=''
            except OSError as ex:items,error=[],str(ex)
            try:self.root.after(0,loaded,items,error)
            except (RuntimeError,tk.TclError):pass
        threading.Thread(target=worker,daemon=True).start()
        entry.focus_set()

    def _plan(self,project=None):
        if project is None:
            project=self._active_project if self._approved_text==self._text() else ''
        return plan_for(self.outdir_var.get().strip() or self.default_output,
                        '' if self.lite else self.project_var.get(),
                        self.final_root_var.get().strip(),'' if self.lite else project,
                        self.final_subdir_var.get().strip() or '人名条',self.final_move_var.get(),self._conflict_policy())

    def _render_plan(self):
        if not hasattr(self,'route_note'):return
        try:
            plan=self._plan()
        except ValueError as ex:
            self.footer_title.configure(text='请检查输出设置',fg='#BE3452')
            self.footer_path.configure(text=str(ex))
            return
        active=bool(plan.project)
        for i,(card,head,badge,lb,dot,desc) in enumerate(self.routes):
            on=i==int(active)
            bg='#F5F4FF' if on else PAPER
            card.configure(highlightbackground=ACCENT if on else BORDER,highlightcolor=ACCENT if on else BORDER)
            for w in (card,head,badge,lb,dot,desc):w.configure(bg=bg)
            lb.configure(fg=ACCENT if on else INK)
            dot.delete('all')
            dot.create_oval(2,2,16,16,outline=ACCENT if on else '#B9C2D4',width=2)
            if on:dot.create_oval(6,6,12,12,fill=ACCENT,outline=ACCENT)
            if not i:
                text=plan.output
            elif active:text=plan.project
            elif self._candidate:text='建议 · '+self._candidate
            else:text='选择项目后，整批完成再归档'
            desc.configure(text=text if len(text)<39 else text[:17]+'…'+text[-19:])
        if active:
            policy='移入项目' if plan.move else '复制到项目，保留原件'
            note=policy+'  ·  同名'+self.conflict_var.get()
        elif self.lite:note='仅保存到上方输出目录。'
        elif self._candidate:note=self._reason+'，尚未启用归档。'
        elif self._reason:note=self._reason+'，当前仅输出。'
        else:note='当前仅输出，不会写入项目目录。'
        self.route_note.configure(text=note,fg=ACCENT if active else MUTED)
        self.format_label.configure(text='MP4 + MOV' if self.transparent_var.get() else 'MP4')
        n=len(self._selected or self._indices)
        scope=f'已选 {n} 人' if self._selected else f'全部 {n} 人' if n else '等待输入名单'
        title=('移入项目' if plan.move else '复制到项目') if active else '仅输出'
        self.footer_title.configure(text=f'{scope}   ·   {title}'+('   ·   同名'+self.conflict_var.get() if active else ''),fg=INK)
        self.footer_path.configure(text=plan.destination)
        self.start_btn.configure(text='  '+('生成并归档' if active else '开始批量')+(f'  {n}' if n else ''))

    def copy_destination(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.footer_path.cget('text'))
        self._log('已复制本次成片路径')

    def _finish_scope(self):
        self._active_project=self._approved_text=''
        self._reason=self._candidate=''
        self._controls(False)
        self._render_plan()
        if self._current_plan and self._current_plan.project:
            self._log('本批结束，下一批默认仅输出。')
        self._current_plan=None

    def show_help(self):
        messagebox.showinfo('工作台使用说明',
            '1. 输入姓名或导入名单。双文本可从 Excel 粘贴姓名、身份两列。\n\n'
            '2. 默认做全部，勾选左侧方框可只做几个人。名单或选择变化时切回仅输出。\n\n'
            '3. 导入文件只会建议项目。需要归档时，点项目归档，选定项目并确认。仅本次有效。\n\n'
            '4. 单文本请先在剪映中选中文字条。双文本在截图中先标记姓名，再标记身份。'
            '请避开白色播放头，运行期间不要操作剪映或剪贴板。\n\n'
            '5. 开启断点续跑会跳过已有成片。补做旧角色时请关闭。',parent=self.root)
