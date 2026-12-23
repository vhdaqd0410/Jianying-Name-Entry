"""人名条工作台：任务编辑、去向确认、运行状态分离。"""
import csv
import io
import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageDraw, ImageTk
import dual_text
from ui_fonts import face, init_fonts, latin
from output_plan import plan_for, media_stem, title_key, title_matches
import time
import re

BG = '#111418'
PAPER = '#1C2026'
INK = '#F0F3F6'
MUTED = '#A2ADBC'
BORDER = '#323842'
ACCENT = '#59E1BD'
LIGHT = '#193F39'
SOFT = '#272D36'
ROW_COLORS = {'ok':'#193532','fail':'#432730','running':'#23364B'}
ERROR = '#FF8597'


def label(parent, text='', color=INK, size=13, bold=False, **kw):
    return tk.Label(parent, text=text, font=kw.pop('font', face(size, bold)), fg=color,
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
        with Image.open(os.path.join(os.path.dirname(__file__),'icon.ico')) as asset:
            if (size,size) in asset.ico.sizes():
                return ImageTk.PhotoImage(asset.ico.getimage((size,size)), master=widget)
            im=asset.convert('RGBA')
    elif kind == 'edit':
        stroke(4,16,16,4,20,8,8,20,3,21,4,16)
        stroke(13,7,17,11)
    elif kind == 'remove':
        stroke(3,6,21,6)
        stroke(6,6,7,21,17,21,18,6)
        stroke(9,6,9,3,15,3,15,6)
        stroke(10,10,10,17)
        stroke(14,10,14,17)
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
    elif kind == 'sound':
        stroke(3,9,7,9,12,5,12,19,7,15,3,15,3,9)
        d.arc(coords(9,7,18,17),-52,52,fill=color,width=7)
        d.arc(coords(7,3,22,21),-52,52,fill=color,width=7)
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
                            outline=ACCENT if on else '#65707D',width=6)
        if on:
            d.line([(21,39),(34,52),(59,26)],fill=PAPER,width=9,joint='curve')
        pics.append(ImageTk.PhotoImage(im.resize((18,18), Image.Resampling.LANCZOS),master=w))
    w.images = pics
    w.configure(image=pics[0],selectimage=pics[1])
    return w


def dark_title(window):
    if os.name!='nt':return
    import ctypes
    def apply():
        try:
            handle=ctypes.c_void_p(window.winfo_id())
            api=ctypes.windll.user32
            api.GetParent.restype=ctypes.c_void_p
            hwnd=ctypes.c_void_p(api.GetParent(handle))
            value=ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd,20,ctypes.byref(value),4)
        except (AttributeError, OSError, tk.TclError):pass
    window.after_idle(apply)


class BatchMeter(tk.Canvas):
    """Use a real pixel track, independent of native ttk theme and thumb padding."""
    def __init__(self,parent):
        super().__init__(parent,width=1,height=12,bg=PAPER,highlightthickness=0,bd=0)
        self.fraction=self.goal=0
        self._job=None
        self.bind('<Configure>',lambda e:self.paint())

    def set(self,done,total,animate=True):
        goal=max(0,min(1,done/max(1,total)))
        if animate and goal==self.goal:return
        if self._job:
            self.after_cancel(self._job)
            self._job=None
        self.goal=goal
        start=self.fraction
        stamp=time.monotonic()
        def frame():
            t=min(1,(time.monotonic()-stamp)/.32) if animate else 1
            self.fraction=start+(goal-start)*(1-(1-t)**3)
            self.paint()
            self._job=self.after(16,frame) if t<1 else None
        frame()

    def paint(self):
        w=self.winfo_width()
        if w<12:return
        self.delete('all')
        self.create_line(5,6,w-5,6,width=10,fill='#394554',capstyle='round')
        if self.fraction>0:
            x=5+max(1,(w-10)*self.fraction)
            self.create_line(5,6,x,6,width=10,fill=ACCENT,capstyle='round',tags='fill')
            if self.fraction<1:self.create_oval(x-3,3,x+3,9,fill='#DAFFF5',outline='')


class Studio:
    def _setup_theme(self, root):
        root.configure(bg=BG)
        dark_title(root)
        init_fonts(root)
        for pattern in ('*TEntry.font', '*TCombobox.font', '*TSpinbox.font', '*TCombobox*Listbox.font'):
            root.option_add(pattern, face())
        root.option_add('*TCombobox*Listbox.background',SOFT)
        root.option_add('*TCombobox*Listbox.foreground',INK)
        root.option_add('*TCombobox*Listbox.selectBackground',LIGHT)
        root.option_add('*TCombobox*Listbox.selectForeground',ACCENT)
        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('.', font=face(), foreground=INK, background=PAPER)
        style.configure('TEntry', fieldbackground=BG, padding=9, bordercolor=BORDER,insertcolor=ACCENT,
                        lightcolor=BG, darkcolor=BG)
        style.map('TEntry',bordercolor=[('focus',ACCENT)])
        style.layout('Treeview',[('Treeview.treearea',{'sticky':'nswe'})])
        style.configure('Treeview',background=BG,fieldbackground=BG,rowheight=32,relief='flat',borderwidth=0)
        style.configure('Treeview.Heading',background=SOFT,foreground=MUTED,padding=7,relief='flat')
        style.map('Treeview',background=[('selected',LIGHT)],foreground=[('selected',ACCENT)])
        style.configure('TButton',padding=(14,8),background=SOFT,borderwidth=0)
        style.map('TButton',background=[('active',LIGHT)])
        style.configure('TCombobox',fieldbackground=BG,background=SOFT,arrowcolor=MUTED,
                        insertcolor=ACCENT,lightcolor=BORDER,darkcolor=BORDER)
        style.configure('TCombobox', padding=5, arrowsize=12, bordercolor=BORDER)
        style.map('TCombobox', fieldbackground=[('readonly', BG)], foreground=[('readonly',INK)])
        style.configure('Horizontal.TProgressbar', troughcolor='#333D46', background=ACCENT,
                        borderwidth=0, lightcolor=ACCENT, darkcolor=ACCENT, thickness=6)
        style.layout('Horizontal.TProgressbar',[('Horizontal.Progressbar.trough',{'sticky':'nswe','children':[
            ('Horizontal.Progressbar.pbar',{'side':'left','sticky':'ns'})]})])
        style.configure('Horizontal.TProgressbar',bordercolor='#333D46',troughrelief='flat',relief='flat',arrowsize=6)
        style.configure('Vertical.TScrollbar', width=8, arrowsize=8, troughcolor=PAPER, background=BORDER,
                        borderwidth=0,arrowcolor=MUTED,lightcolor=BORDER,darkcolor=BORDER,bordercolor=PAPER,relief='flat')
        style.layout('Vertical.TScrollbar',[('Vertical.Scrollbar.trough',{'sticky':'ns','children':[
            ('Vertical.Scrollbar.thumb',{'sticky':'nswe','expand':True})]})])
        style.map('Vertical.TScrollbar',background=[('active','#50606B')])
        self._tiles=[]
        for key, bg, fg, hover, bold in (
                ('Flat', PAPER, INK, SOFT, False), ('Primary', ACCENT, '#0E2722', '#86F0CF', True),
                ('Soft', LIGHT, ACCENT, '#23574D', True), ('Link', PAPER, ACCENT, LIGHT, True),
                ('Plain', SOFT, MUTED, '#373E48', False), ('Danger', '#4B2631','#FF97A6','#633340',True)):
            name = key+'.TButton'
            def tile(fill):
                image=Image.new('RGBA',(64,64))
                ImageDraw.Draw(image).rounded_rectangle((0,0,63,63),radius=22,fill=fill)
                pic=ImageTk.PhotoImage(image.resize((16,16), Image.Resampling.LANCZOS),master=root)
                self._tiles.append(pic)
                return pic
            element=key+'.surface'
            if element not in style.element_names():
                style.element_create(element,'image',tile(bg),('disabled',tile(SOFT)),('active',tile(hover)),
                                     border=7,padding=0,sticky='nsew')
            style.layout(name,[(element,{'sticky':'nswe','children':[
                ('Button.padding',{'sticky':'nswe','children':[('Button.label',{'sticky':'nswe'})]})]})])
            style.configure(name, background=PAPER, foreground=fg, font=face(14 if key=='Primary' else 13,bold),
                            anchor='center',borderwidth=0)
            style.map(name,foreground=[('disabled','#8290A3')])
        style.configure('TNotebook',background=BG, borderwidth=0)
        style.configure('TNotebook.Tab',padding=(18,10),font=face(13,True))
        style.map('TNotebook.Tab',background=[('selected',PAPER)],foreground=[('selected',ACCENT)])
        self._init_state()
        self._header()
        self._footer()
        body = tk.Frame(root,bg=BG)
        body.pack(fill='both',expand=True,padx=16,pady=12)
        self._monitor(body)
        body.grid_columnconfigure(0,weight=1)
        body.grid_columnconfigure(1,minsize=338)
        body.grid_rowconfigure(0,weight=1)
        left = self.card(body)
        left.grid(row=0,column=0,sticky='nsew',padx=(0,12))
        side = tk.Frame(body,bg=BG,width=338)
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
        self._notice=None
        self._notice_timer=None
        self._failure_notified=False
        self._cancel_requested=False
        self._sound_events={'match':'匹配成功','start':'任务开始','fail':'任务失败','ok':'任务完成'}
        self.cue_vars={key:tk.BooleanVar(self.root,value=True) for key in self._sound_events}
        self._pending_archive = False
        self._indices = set()
        self._scenes = set()
        self._episodes={}
        self._selected = set()
        self._row_status = {}
        self._undo_queue=None
        self._hover_action=None
        self._last_tick=None
        self._line_fx=None
        self._mutable = []
        self._snapshot = ''
        self._current_plan = None
        self._auto_title = None
        self._last_title = ''
        for attr, value in dict(jy_path='',outdir=self.default_output,export_dir='',final_root='',
             final_title='',final_subdir='人名条',conflict='询问',project='',draft='',ffmpeg=self.ffmpeg_default,
             mode='单文本',link_status='检测中',res='不修改',fps='不修改',progress_text='就绪',
             prog='',time='').items():
            setattr(self,attr+'_var',tk.StringVar(self.root,value=value))
        for attr,value in dict(auto_run=False,final_move=True,transparent=False,open_dir=True,resume=False,sound=True).items():
            setattr(self,attr+'_var',tk.BooleanVar(self.root,value=value))
        self.draft_history = self._load_history()
        self.final_title_entry = None

    def _header(self):
        head = tk.Frame(self.root,bg=PAPER)
        head.pack(fill='x')
        inner = row(head,18,10)
        glyph(inner,'logo',size=32).pack(side='left')
        label(inner,'人名条工作台',size=18,bold=True).pack(side='left',padx=(11,9))
        label(inner,'  LITE  ' if self.lite else '  3.2.0  ',MUTED,11,True,bg=SOFT,font=latin(12,True)).pack(side='left',ipady=2)
        for text, symbol, command in [('设置','tune',self.options),('全部日志','log',self.logs),
                                       ('剪映连接','video',lambda:self.options(0))]:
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
        top = row(parent,15,(10,7))
        label(top,'制作队列',size=16,bold=True).pack(side='left')
        self.counter = label(top,'0 人',MUTED,12)
        self.counter.pack(side='left',padx=9)
        self.undo_btn=button(top,'撤销删除',self.undo_delete,'link',pad=8)
        self._mutable.append(self.undo_btn)
        self.mode_box=tk.Frame(top,bg=SOFT,padx=3,pady=3)
        self.mode_box.pack(side='right')
        self.mode_buttons=[]
        for text in ('单文本','双文本'):
            b=button(self.mode_box,text,lambda m=text:self.set_mode(m),'plain',pad=14)
            b.configure(padding=(13,5))
            b.pack(side='left')
            self.mode_buttons.append(b)
            self._mutable.append(b)
        tools=row(parent,15,(0,8))
        for text,command,style,symbol in [('导入名单',self.import_file,'soft','load'),
                                          ('粘贴',self.paste_names,'plain','paste'),
                                          ('清空',self.clear_names,'flat',None)]:
            b=button(tools,text,command,style,symbol)
            b.pack(side='left',padx=(0,6))
            self._mutable.append(b)
        self.kind_bar=tk.Frame(tools,bg=PAPER)
        self.kinds=[]
        for scene in (False,True):
            b=button(self.kind_bar,'',lambda flag=scene:self.select_kind(flag),'plain',pad=7)
            b.pack(side='left',padx=(0,5))
            self._mutable.append(b)
            self.kinds.append(b)
        self.select_all=button(tools,'全选',self._toggle_all,'link',pad=5)
        self.select_all.pack(side='right')
        self._mutable.append(self.select_all)
        self.remove_many=button(tools,'删除勾选',lambda:self.remove_rows(self._selected),'danger',pad=6)
        self._mutable.append(self.remove_many)
        box=tk.Frame(parent,bg=PAPER)
        box.pack(fill='both',expand=True,padx=6)
        columns=tk.Frame(box,bg=SOFT,height=34)
        columns.pack(fill='x')
        columns.pack_propagate(False)
        label(columns,'选择',MUTED,12).place(x=7,y=8)
        self.col_title=label(columns,'姓名',MUTED,12,True)
        self.col_title.place(x=70,y=8)
        self.second=label(columns,'身份（选填）',MUTED,12,True)
        label(columns,'操作',MUTED,12).place(relx=1,x=-52,y=8)
        self.single_hint=label(columns,'状态',MUTED,12)
        self.kind_title=label(columns,'类型',MUTED,12)
        self.episode_title=label(columns,'对应集数',MUTED,12)
        line(box)
        self.gutter=tk.Canvas(box,bg=PAPER,width=69,highlightthickness=0,cursor='hand2')
        self.gutter.pack(side='left',fill='y')
        self.gutter.bind('<Button-1>',self._check_line)
        bar=ttk.Scrollbar(box,orient='vertical')
        bar.pack(side='right',fill='y')
        def scroll(a,b):
            bar.set(a,b)
            self._paint_gutter()
        self.actions=tk.Canvas(box,bg=PAPER,width=62,highlightthickness=0)
        self.actions.pack(side='right',fill='y')
        self._icons={(key,on):icon(self.actions,key,(ACCENT if key=='edit' else '#FC8A98') if on else '#8795A7',16)
                     for key in ('edit','remove') for on in (False,True)}
        self.actions.bind('<Motion>',self._action_hover)
        self.actions.bind('<Leave>',lambda e:self._action_hover(None))
        self.actions.bind('<Button-1>',self._row_click)
        self.statuses=tk.Canvas(box,bg=PAPER,width=86,highlightthickness=0)
        self.statuses.pack(side='right',fill='y')
        self.meta=tk.Canvas(box,bg=PAPER,width=152,highlightthickness=0,cursor='hand2')
        self.meta.bind('<Button-1>',self._check_line)
        self.statuses.bind('<Button-1>',self._check_line)
        self.statuses.configure(cursor='hand2')
        for part in (self.gutter,self.statuses,self.meta,self.actions):
            part.bind('<MouseWheel>',lambda e:self.name_box.yview_scroll(-int(e.delta/120),'units'))
        self.name_box=tk.Text(box,width=1,height=1,wrap='none',bg=PAPER,fg=INK,insertbackground=ACCENT,
                              font=latin(16),padx=0,pady=7,spacing1=5,spacing3=5,undo=True,
                              relief='flat',bd=0,highlightthickness=0,yscrollcommand=scroll,
                              selectbackground='#26544F',selectforeground=INK,tabstyle='tabular')
        self.name_box.pack(fill='both',expand=True)
        self.name_box.bind('<Shift-MouseWheel>',lambda e:(self.name_box.xview_scroll(-int(e.delta/120)*4,'units'),'break')[1])
        bar.config(command=self.name_box.yview)
        self.name_box.bind('<Double-Button-1>',self._double_edit)
        self.name_box.bind('<F2>',lambda e:self.edit_row(int(self.name_box.index('insert').split('.')[0])))
        self.name_box.bind('<<Modified>>',self._modified)
        self.name_box.bind('<<Paste>>',self._paste_event)
        self.name_box.bind('<Configure>',self._resize_columns)
        self.name_box.bind('<FocusIn>',lambda e:self.empty.place_forget())
        self.name_box.bind('<FocusOut>',lambda e:self.root.after_idle(self._empty_hint))
        for name,color in (('run',ROW_COLORS['running']),('fail',ROW_COLORS['fail']),('pick','#23323C')):
            self.name_box.tag_configure('hl_'+name,background=color)
        self.name_box.tag_configure('hl_ok',background=ROW_COLORS['ok'],foreground='#D9EEE9')
        self.name_box.tag_configure('hl_fail',foreground='#FFD9DF')
        self.name_box.tag_raise('sel')
        self.empty=tk.Frame(box,bg=PAPER,cursor='xterm')
        glyph(self.empty,'list',size=54).pack(pady=(0,9))
        label(self.empty,'导入表格，或点这里直接输入',INK,14,True).pack()
        self.empty_tip=label(self.empty,'',MUTED,12)
        self.empty_tip.pack(pady=(6,0))
        for w in [self.empty]+self.empty.winfo_children():
            w.bind('<Button-1>',lambda e:self.name_box.focus_set())
        strip=row(parent,15,8)
        strip.pack_configure(side='bottom',before=box)
        self.source_label=label(strip,'',MUTED,12,anchor='w',width=1)
        self.source_label.pack(side='left',fill='x',expand=True)
        self.scope_label=label(strip,'',ACCENT,12,True)
        self.scope_label.pack(side='right')
        self._resize_columns()

    def _destinations(self,side):
        dest=self.card(side)
        dest.grid(row=0,column=0,sticky='nsew')
        h=row(dest,15,(10,9))
        label(h,'输出位置',size=16,bold=True).pack(side='left')
        self.match_badge=label(h,'',ACCENT,12,True)
        self.match_badge.pack(side='right')
        self.routes=[]
        for i,(title,sym) in enumerate([('仅输出','folder'),('项目归档','layers')]):
            if self.lite and i: break
            card=tk.Frame(dest,bg=PAPER,highlightthickness=1,cursor='hand2')
            card.pack(fill='x',padx=14,pady=(0,7))
            head=row(card,10,(6,2))
            badge=glyph(head,sym,ACCENT)
            badge.pack(side='left')
            lb=label(head,title,size=14,bold=True)
            lb.pack(side='left',padx=7)
            dot=tk.Canvas(head,width=18,height=18,bg=PAPER,highlightthickness=0)
            dot.pack(side='right')
            desc=label(card,color=MUTED,size=13,anchor='w',justify='left',wraplength=286)
            desc.pack(fill='x',padx=11,pady=(0,7))
            for w in (card,head,badge,lb,dot,desc):
                w.bind('<Button-1>',lambda e,n=i: self.choose_route(n))
            self.routes.append((card,head,badge,lb,dot,desc))
        info=row(dest,13)
        self.path_btn=button(info,'更改输出目录',self.pick_dir,'link',pad=3)
        self.path_btn.pack(side='left')
        self._mutable.append(self.path_btn)
        if not self.lite:
            self.project_btn=button(info,'更换项目',self.project_dialog,'link',pad=3)
            self.project_btn.pack(side='right')
            self._mutable.append(self.project_btn)
        self.route_note=label(dest,color=MUTED,size=12,justify='left',anchor='nw',wraplength=278)
        self.route_note.pack(fill='x',padx=16,pady=(2,4))
        self.library=tk.Frame(dest,bg=SOFT)
        self.library_path=label(self.library,'',MUTED,12,anchor='w',width=1)
        self.library_path.pack(side='left',fill='x',expand=True,padx=(10,0))
        if not self.lite:
            locate=button(self.library,'设置',lambda:self.options(2),'plain',pad=8)
            locate.pack(side='right')
            self._mutable.append(locate)
            def reflow(event):
                spacious=event.height>=276
                if spacious and not self.library.winfo_manager():
                    self.library.pack(side='bottom',fill='x',padx=14,pady=(1,12))
                elif not spacious:self.library.pack_forget()
                inset=11 if event.height>=300 else 8 if event.height>=246 else 5
                for card,h,_,_,_,d in self.routes:
                    h.pack_configure(pady=(inset,3))
                    d.pack_configure(pady=(0,inset))
            dest.bind('<Configure>',reflow)
        opts=self.card(side)
        opts.grid(row=1,column=0,sticky='ew',pady=(10,0))
        header=row(opts,15,(10,3))
        label(header,'导出选项',size=15,bold=True).pack(side='left')
        self.format_label=label(header,'MP4',ACCENT,12,True)
        self.format_label.pack(side='right')
        for text,var in [('导出后转透明通道 MOV',self.transparent_var),('断点续跑，跳过已有成片',self.resume_var),
                         ('完成后打开目录并复制路径',self.open_dir_var)]:
            c=check(opts,text,var)
            c.pack(anchor='w',padx=15,pady=2)
            self._mutable.append(c)
        tk.Frame(opts,height=8,bg=PAPER).pack()

    def _footer(self):
        base=tk.Frame(self.root,bg=PAPER)
        base.pack(side='bottom',fill='x')
        line(base)
        strip=row(base,18,(10,11))
        actions=tk.Frame(strip,bg=PAPER)
        actions.pack(side='right',padx=(15,0))
        self.start_btn=button(actions,'开始批量',self.start,'main','play',24)
        self.preview_btn=button(actions,'输出预览',self.preview,'plain',pad=15)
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
        self._paint_gutter()
        if running:
            self.undo_btn.pack_forget()
            self._undo_queue=None
            for tag in ('hl_run','hl_ok','hl_fail'):
                self.name_box.tag_remove(tag,'1.0','end')
            self._paint_gutter()


    def _monitor(self,body):
        self._records=[]
        self._completed=0
        self._clock_job=None
        self._work_done=0
        console=self.card(body)
        console.grid(row=1,column=0,sticky='nsew',padx=(0,12),pady=(10,0))
        bar=row(console,14,(5,2))
        label(bar,'运行日志',size=14,bold=True).pack(side='left')
        self.log_count=label(bar,'',MUTED,12)
        self.log_count.pack(side='left',padx=8)
        button(bar,'展开',self.logs,'link',pad=5).pack(side='right')
        self.brief=self._log_area(console,4)
        panel=self.card(body)
        panel.grid(row=1,column=1,sticky='nsew',pady=(10,0))
        h=row(panel,15,(8,0))
        label(h,'批次进度',size=14,bold=True).pack(side='left')
        self.count_label=label(h,'0 / 0',MUTED,font=latin(14))
        self.count_label.pack(side='left',padx=10)
        self.percent=label(h,'0%',ACCENT,font=latin(21,True))
        self.percent.pack(side='right')
        self.pbar=BatchMeter(panel)
        self.pbar.pack(fill='x',padx=15,pady=(7,8))
        self.current=label(panel,'等待开始',INK,13,True,anchor='w',width=1)
        self.current.pack(fill='x',padx=15)
        counts=row(panel,15,(3,0))
        self.stats=label(counts,'',MUTED,12,anchor='w')
        self.stats.pack(side='left')
        self.failed_stat=label(counts,'失败 0',MUTED,12,True)
        self.failed_stat.pack(side='left',padx=(18,0))
        self.timing=label(panel,'',MUTED,12,anchor='w',width=1)
        self.timing.pack(fill='x',padx=15,pady=(2,9))
        self._reset_progress()

    def _reset_progress(self):
        self._completed=self._work_done=0
        self.percent.configure(text='0%',fg=ACCENT)
        self.current.configure(text='等待开始')
        self.pbar.set(0,1,False)
        self._last_tick=None
        self.stats.configure(text='生成 0      跳过 0')
        self.failed_stat.configure(text='失败 0',fg=MUTED)
        self.timing.configure(text='已用 00:00      预计剩余 --:--')

    def _clock(self):
        self._clock_job=None
        if not self._running:return
        elapsed=max(0,time.time()-self._start_time)
        todo=max(0,self._total-self._completed)
        eta=self._fmt_time(elapsed/self._work_done*todo) if self._work_done else '--:--'
        state='正在停止' if self._cancel_requested else '已请求暂停' if self._runner.is_paused else '预计剩余 '+eta
        self.timing.configure(text='已用 '+self._fmt_time(elapsed)+'      '+state)
        self._clock_job=self.root.after(500,self._clock)

    def _mark_row(self,index,status):
        self._row_status[index]=status
        start,end=f'{index}.0',f'{index}.end+1c'
        for tag in ('hl_run','hl_ok','hl_fail'):
            self.name_box.tag_remove(tag,start,end)
        if status in ROW_COLORS:
            tag='hl_run' if status=='running' else 'hl_'+status
            self.name_box.tag_add(tag,start,end)

    def progress_view(self,name='',status='',results=None,names=None,batch_size=None):
        skipped=set(getattr(self._runner,'_skipped',()))
        total=len(names) if names is not None else (batch_size if batch_size is not None else self._total)
        if skipped or names is not None:
            for i,txt in enumerate(self._text().splitlines(),1):
                key=txt.split('\t')[0].strip()
                if self._selected and i not in self._selected:continue
                if key in skipped:self._mark_row(i,'skip')
                elif results and key in results:self._mark_row(i,'ok' if results[key] else 'fail')
                elif names is not None and self._row_status.get(i)=='running':self._mark_row(i,'fail')
            self._paint_gutter()
        if names is not None:
            if self._clock_job:self.root.after_cancel(self._clock_job)
            self._clock_job=None
            ok=sum(bool(v) for v in (results or {}).values())-len(skipped)
            failed=sum(not v for v in (results or {}).values())
            used=self._fmt_time(time.time()-getattr(self,'_start_time',time.time()))
            self.timing.configure(text='总用时 '+used)
            title='未启动，请查看日志' if not results else '有未完成项' if failed else '批次完成'
            if getattr(self._runner,'pinned_project',''):
                title+=f"   ·   已归档 {getattr(self._runner,'_final_delivered',0)} 个文件"
            if getattr(self._runner,'_transparent_fails',0):title+='   ·   透明转换失败'
        else:
            ok=sum(s=='ok' for s in self._row_status.values())
            failed=sum(s=='fail' for s in self._row_status.values())
            title={'running':'处理中','ok':'已生成','fail':'失败'}.get(status,'准备中')+'   '+name
        self._animate_status()
        self._work_done=max(0,ok+failed)
        self._completed=self._work_done+len(skipped)
        self.current.configure(text=title)
        self.stats.configure(text=f'生成 {max(0,ok)}      跳过 {len(skipped)}')
        self.failed_stat.configure(text=f'失败 {failed}',fg=ERROR if failed else MUTED)
        self.pbar.set(self._completed,total)
        self.count_label.configure(text=f'{self._completed} / {total}')
        self.percent.configure(text=f'{int(self._completed*100/max(total,1))}%',fg='#FF909F' if failed else ACCENT)

    def _result_window(self,results,names,folder='',other='',copied=False,opened=False,preview=False):
        previous=getattr(self,'result_win',None)
        if previous and previous.winfo_exists():previous.destroy()
        runner=self._runner
        results=results or {}
        skipped=len(getattr(runner,'_skipped',()))
        done=max(0,sum(bool(v) for v in results.values())-skipped)
        missing=[n for n in names if not results.get(n)]
        delivered=getattr(runner,'_final_delivered',0)
        extra=getattr(runner,'_transparent_fails',0)
        unfiled=max(0,len(getattr(runner,'_produced',()))-delivered) if getattr(runner,'pinned_project','') else 0
        warning=bool(missing or extra or unfiled)
        tint='#FFC783' if warning else ACCENT
        top=self.result_win=tk.Toplevel(self.root)
        top.withdraw()
        top.title('模拟结果' if preview else '本批生成结果')
        top.configure(bg=PAPER)
        dark_title(top)
        top.transient(self.root)
        top.resizable(False,False)
        head=row(top,24,(21,17))
        badge=tk.Canvas(head,width=44,height=44,bg=PAPER,highlightthickness=0)
        badge.pack(side='left')
        badge.create_oval(1,1,43,43,fill='#473726' if warning else LIGHT,outline='')
        if warning:badge.create_text(22,22,text='!',fill=tint,font=face(22,True))
        else:badge.create_line(12,22,19,29,32,15,width=3,fill=tint,joinstyle='round',capstyle='round')
        title='批次已结束' if warning else '生成完成' if done else '全部已跳过'
        if preview:title='模拟已停止' if missing else '模拟完成'
        label(head,title,INK,20,True).pack(side='left',padx=12)
        elapsed=self._fmt_time(time.time()-getattr(self,'_start_time',time.time()))
        label(head,'耗时  '+elapsed,MUTED,13).pack(side='right')
        metrics=tk.Frame(top,bg=BG)
        metrics.pack(fill='x',padx=24)
        for i,(title,n,color) in enumerate([('总计',len(names),INK),('模拟生成' if preview else '已生成',done,ACCENT),
                                            ('已跳过',skipped,'#99BCEB'),('未完成',len(missing),'#FC939B' if missing else INK)]):
            metrics.grid_columnconfigure(i,weight=1,uniform='m')
            label(metrics,str(n),color,font=latin(23,True)).grid(row=0,column=i,pady=(9,1))
            label(metrics,title,MUTED,12).grid(row=1,column=i,pady=(0,11))
        notes=[]
        if missing:notes.append('未完成    '+'、'.join(missing[:3])+(' 等' if len(missing)>3 else ''))
        if extra:notes.append(f'透明转换失败 {extra} 条，请查看日志。')
        if delivered:notes.append(f'已归档 {delivered} 个文件')
        if unfiled:notes.append(f'{unfiled} 个文件未归档，保留在输出目录。')
        if preview:notes.append('仅演示界面，未生成文件，也没有打开目录或更改剪贴板。')
        if not folder and not preview:notes.append('本批没有新成片，已保留剪贴板内容。')
        if notes:label(top,'\n'.join(notes),tint if warning else MUTED,13,justify='left',wraplength=488).pack(anchor='w',padx=24,pady=(14,0))
        feedback=tk.StringVar(top,value='  ·  '.join(t for t,flag in [('目录已打开',opened),('路径已复制',copied)] if flag))
        def copy(path):
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(path)
                feedback.set('路径已复制')
            except tk.TclError:feedback.set('复制失败，请重试')
        def reveal(path):
            try:os.startfile(path)
            except OSError as ex:messagebox.showerror('无法打开目录',str(ex),parent=top)
        for caption,path in [('预计成片目录' if preview else '成片目录',folder),('其他成片',other)]:
            if not path:continue
            bar=row(top,24,(14,5))
            label(bar,caption,INK,13,True).pack(side='left')
            if not preview:
                button(bar,'打开目录',lambda p=path:reveal(p),'link',pad=6).pack(side='right')
                button(bar,'复制路径',lambda p=path:copy(p),'link',pad=6).pack(side='right')
            path_view=label(top,path,'#C4D1E0',13,bg=SOFT,wraplength=462,anchor='w',justify='left')
            path_view.pack(fill='x',padx=24,ipadx=11,ipady=9)
        line(top,24,(20,0))
        tail=row(top,24,(14,18))
        label(tail,textvariable=feedback,color=ACCENT,size=12).pack(side='left')
        button(tail,'完成',top.destroy,'main',pad=25).pack(side='right')
        button(tail,'查看日志',lambda:(top.destroy(),self.logs()),'plain').pack(side='right',padx=10)
        top.bind('<Return>',lambda e:top.destroy())
        top.bind('<Escape>',lambda e:top.destroy())
        if self.root.state()=='iconic':self.root.deiconify()
        top.update_idletasks()
        self._center(top,540,top.winfo_reqheight())
        top.deiconify()
        top.lift()
        top.grab_set()
        top.focus_set()
        top.attributes('-topmost',True)
        top.after(680,lambda:top.attributes('-topmost',False))

    def _log_area(self,parent,height):
        layer=tk.Frame(parent,bg=PAPER)
        layer.pack(fill='both',expand=True,padx=(14,8),pady=(1,8))
        area=tk.Text(layer,bg=PAPER,fg='#CCD3DD',height=height,width=1,relief='flat',
                     font=face(12 if height==4 else 13),highlightthickness=0,wrap='char',
                     spacing1=2,spacing3=2,bd=0,state='disabled',selectbackground=LIGHT,selectforeground=INK)
        scroll=ttk.Scrollbar(layer,command=area.yview)
        scroll.pack(side='right',fill='y')
        area.configure(yscrollcommand=scroll.set)
        area.pack(fill='both',expand=True)
        area.tag_config('time',foreground='#8D99AC',font=latin(12))
        for key,color in [('异常','#FF8A96'),('完成',ACCENT),('提示','#F5C672'),('记录','#85B6FA')]:
            area.tag_config(key,foreground=color)
        return area

    def _write_event(self,area,record):
        stamp,kind,text=record
        follow=area.yview()[1]>.995
        area.configure(state='normal')
        if area.index('end-1c')!='1.0':area.insert('end','\n')
        area.insert('end',stamp+'  ','time')
        area.insert('end',kind+'   ',kind)
        area.insert('end',text)
        if area==self.brief and int(area.index('end').split('.')[0])>101:area.delete('1.0','2.0')
        if follow or area==self.brief:area.see('end')
        area.configure(state='disabled')

    def _accept_event(self,r):
        return (self.level.get()=='全部' or self.level.get()==r[1]) and self.search.get().strip().casefold() in r[2].casefold()

    def _filter_events(self,*args):
        self.log_box.configure(state='normal')
        self.log_box.delete('1.0','end')
        for event in self._records:
            if self._accept_event(event):self._write_event(self.log_box,event)
        self.log_box.configure(state='disabled')
        self.log_box.see('end')

    def add_event(self,msg):
        for part in msg.splitlines():
            text=part.strip()
            if not text:continue
            kind='记录'
            if re.search('失败[1-9]|异常|中断|!!|无法|未确认|超时|未连接|错误|失败(?!0)',text):kind='异常'
            elif re.search('跳过|提醒|未匹配|请先|暂停|仅文件名',text):kind='提示'
            elif re.search('已匹配|成功|完成|已归档|已导出|已生成|复核通过',text):kind='完成'
            event=(time.strftime('%H:%M:%S'),kind,text)
            self._records.append(event)
            self._write_event(self.brief,event)
            if self._accept_event(event):self._write_event(self.log_box,event)
        self.log_count.configure(text=str(len(self._records)) if self._records else '')

    def _tools(self):
        self.log_win=tk.Toplevel(self.root)
        self.log_win.withdraw()
        self.log_win.title('运行日志')
        self.log_win.transient(self.root)
        self.log_win.geometry('800x525')
        self.log_win.minsize(640,360)
        dark_title(self.log_win)
        self.log_win.bind('<Escape>',lambda e:self.log_win.withdraw())
        self.log_win.protocol('WM_DELETE_WINDOW',self.log_win.withdraw)
        self.log_win.configure(bg=PAPER)
        head=row(self.log_win,16,12)
        label(head,'运行日志',size=17,bold=True).pack(side='left')
        for name,fn in [('清空',self.clear_log),('导出',self.export_log),('复制',self.copy_log)]:
            button(head,name,fn,'plain').pack(side='right',padx=4)
        filters=row(self.log_win,16,(0,12))
        self.search=tk.StringVar(self.root)
        self.level=tk.StringVar(self.root,'全部')
        label(filters,'搜索',MUTED).pack(side='left',padx=(0,10))
        ttk.Entry(filters,textvariable=self.search).pack(side='left',expand=True,fill='x')
        ttk.Combobox(filters,state='readonly',width=10,textvariable=self.level,
                     values=('全部','异常','提示','完成','记录')).pack(side='left',padx=(12,0))
        self.search.trace_add('write',self._filter_events)
        self.level.trace_add('write',self._filter_events)
        line(self.log_win,gap=(0,8))
        self.log_box=self._log_area(self.log_win,12)
        label(self.log_win,'复制与导出包含全部记录',MUTED,12).pack(anchor='w',padx=16,pady=(0,12))
        top=self.settings=tk.Toplevel(self.root)
        top.withdraw()
        top.title('工作台设置')
        dark_title(top)
        top.configure(bg=PAPER)
        top.protocol('WM_DELETE_WINDOW',self._close_options)
        top.bind('<Escape>',lambda e:self._close_options())
        tkstyle=ttk.Style(self.root)
        tkstyle.layout('Pages.TNotebook.Tab',[])
        tkstyle.layout('Pages.TNotebook',[('Notebook.padding',{'sticky':'nswe'})])
        tkstyle.configure('Pages.TNotebook',background=PAPER,borderwidth=0,tabmargins=0,lightcolor=PAPER,darkcolor=PAPER,bordercolor=PAPER)
        rail=tk.Frame(top,bg=BG,width=172)
        rail.pack(side='left',fill='y')
        rail.pack_propagate(False)
        brand=row(rail,18,(22,23))
        glyph(brand,'tune',size=22).pack(side='left')
        label(brand,'工作台设置',INK,16,True).pack(side='left',padx=8)
        self.nav=[]
        button(rail,'使用帮助',self.show_help,'plain',pad=20).pack(side='bottom',pady=20)
        self.tabs=ttk.Notebook(top,style='Pages.TNotebook')
        self.tabs.pack(fill='both',expand=True,padx=12,pady=(8,0))

        def page(title):
            index=len(self.nav)
            nav_title,symbol,description={
                '剪映':('剪映连接','video','选择剪映程序，或打开最近使用的草稿。'),
                '输出':('本地输出','folder','设置成片目录与透明通道转换工具。'),
                '项目归档':('项目归档','layers','导入 CSV 后自动匹配剧名。'),
                '提示音':('提示音','sound','只在工作台播放，不会写入成片。'),
                '模板与备份':('预设与备份','paste','保存常用输出方案，或把配置迁移到其他电脑。')
            }[title]
            item=button(rail,nav_title,lambda idx=index:self._switch_page(idx),'plain',symbol)
            item.configure(padding=(13,11))
            item.pack(fill='x',padx=12,pady=4)
            self.nav.append(item)
            frame=tk.Frame(self.tabs,bg=PAPER,padx=15,pady=14)
            self.tabs.add(frame,text=title)
            h=row(frame)
            label(h,nav_title,INK,19,True).pack(side='left')
            if not index:label(h,textvariable=self.link_status_var,color=ACCENT).pack(side='right')
            label(frame,description,MUTED,12).pack(anchor='w',pady=(5,12))
            line(frame,gap=(0,6))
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
            label(archive,'CSV 匹配成功后自动归档。手动输入或粘贴名单默认仅输出。',MUTED,12).pack(anchor='w',pady=12)
        templates=page('模板与备份')
        label(templates,'输出预设',bold=True).pack(anchor='w',pady=(10,0))
        self.tpl_combo=ttk.Combobox(templates,state='readonly')
        self.tpl_combo.pack(fill='x',pady=10)
        self.tpl_combo.bind('<<ComboboxSelected>>',self._tpl_selected)
        actions(templates,[('另存为模板',self.save_template),('删除模板',self.delete_template)])
        line(templates,gap=14)
        label(templates,'本机配置',bold=True).pack(anchor='w',pady=(9,0))
        actions(templates,[('备份配置',self.backup_config),('恢复配置',self.restore_config)])
        label(templates,'应用模板或恢复配置后，本次任务会回到仅输出。',MUTED,12).pack(anchor='w',pady=8)
        sounds=page('提示音')
        check(sounds,'启用工作台提示音',self.sound_var).pack(anchor='w',pady=(6,12))
        descriptions={'match':'确认项目归档位置后轻响一次','start':'开始生成时响两声',
                      'fail':'同一批次只在首次失败时提醒','ok':'整批任务顺利完成后提醒'}
        for key,title in self._sound_events.items():
            if self.lite and key=='match':continue
            line(sounds)
            item=row(sounds,2,(12,13))
            button(item,'试听',lambda k=key:self._play_beep(k,preview=True),'soft','play',12).pack(side='right')
            check(item,title,self.cue_vars[key]).pack(side='left')
            label(item,descriptions[key],MUTED,12).pack(side='left',padx=12)
        line(sounds)
        label(sounds,'关闭提示音后仍可试听。手动停止任务时不播放结束音。',MUTED,12).pack(anchor='w',pady=14)
        tail=row(top,20,(0,14))
        label(tail,'关闭窗口后自动保存设置',MUTED,12).pack(side='left')
        button(tail,'完成',self._close_options,'main',pad=23).pack(side='right')
        tail.pack_configure(side='bottom',before=self.tabs,padx=26)

    def logs(self):
        if not self.log_win.winfo_ismapped():
            self._center(self.log_win,800,525)
        self.log_win.deiconify()
        self.log_win.lift()
        self.log_box.see('end')

    def _center(self,top,w,h):
        x=max(0,self.root.winfo_rootx()+(self.root.winfo_width()-w)//2)
        y=max(0,self.root.winfo_rooty()+(self.root.winfo_height()-h)//2-16)
        top.geometry(f'{w}x{h}+{x}+{y}')

    def _switch_page(self,index):
        self.tabs.select(index)
        for i,b in enumerate(self.nav):
            b.configure(style='Soft.TButton' if index==i else 'Plain.TButton')

    def options(self,index=1):
        if self._running: return
        self._switch_page(index)
        top=self.settings
        top.transient(self.root)
        top.minsize(716,550)
        self._center(top,744,562)
        top.deiconify()
        top.lift()
        top.grab_set()

    def _close_options(self):
        self.settings.grab_release()
        self.settings.withdraw()
        self._save_all_settings()
        self._render_plan()

    def _resize_columns(self,e=None):
        self.col_title.configure(text='姓名' if self._dual else '上屏文字')
        self._tab=max(125,int((e.width if e else max(415,self.name_box.winfo_width()))*.42))
        self.name_box.configure(tabs=(self._tab,))
        if self._dual:
            self.second.place(x=70+self._tab,y=8)
            self.single_hint.place(relx=1,x=-103,y=8,anchor='ne')
        else:
            self.second.place_forget()
            self.single_hint.place(relx=1,x=-103,y=8,anchor='ne')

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

    def _row_at(self,y):
        i=int(self.name_box.index(f'@0,{y}').split('.')[0])
        info=self.name_box.dlineinfo(f'{i}.0')
        if info and i in self._indices and info[1]<=y<info[1]+info[3]:return i

    def _action_hover(self,e):
        index=self._row_at(e.y) if e and not self._running else None
        value=(index, int(e.x>=31)) if index else None
        if value!=self._hover_action:
            self._hover_action=value
            self.actions.configure(cursor='hand2' if value else '')
            self._paint_gutter()

    def _row_click(self,e):
        i=self._row_at(e.y)
        if self._running or not i:return
        if e.x<31:self.edit_row(i)
        else:self.remove_rows({i})

    def _double_edit(self,e):
        i=self._row_at(e.y)
        if i:self.edit_row(i)
        return 'break'

    def edit_row(self,i):
        if self._running or i not in self._indices:return
        old=self.name_box.get(f'{i}.0',f'{i}.end')
        name,_,role=old.partition('\t') if self._dual else (old,'','')
        top=tk.Toplevel(self.root)
        top.title('编辑人名条')
        top.configure(bg=PAPER)
        dark_title(top)
        top.transient(self.root)
        self._center(top,504,300 if self._dual else 230)
        top.resizable(False,False)
        top.grab_set()
        header=row(top,21,(17,10))
        glyph(header,'edit',size=19).pack(side='left')
        label(header,f'编辑第 {i} 条',INK,16,True).pack(side='left',padx=10)
        label(header,self.mode_var.get(),MUTED,12).pack(side='right')
        fields=[]
        for title,value in ([('姓名',name),('身份（选填）',role)] if self._dual else [('上屏文字',name)]):
            label(top,title,MUTED).pack(anchor='w',padx=22,pady=(6,4))
            entry=ttk.Entry(top,font=latin(16))
            entry.pack(fill='x',padx=22)
            entry.insert(0,value)
            fields.append(entry)
        hint=label(top,'仅修改本次名单，原表格保持不变。',MUTED,12)
        hint.pack(anchor='w',padx=22,pady=(8,0))
        def save(*_):
            values=[w.get().strip() for w in fields]
            if not values[0] or any(re.search(r'[\r\n\t]',v) for v in values):
                hint.configure(text='请填写单行文字，不要使用换行或制表符。',fg='#FF8E98')
                return
            new='\t'.join(values)
            if new!=old:
                self.name_box.edit_separator()
                self.name_box.replace(f'{i}.0',f'{i}.end',new)
                self.name_box.edit_separator()
                self._modified()
                self._log(f'已更新第 {i} 条   {values[0]}')
            top.destroy()
            self.name_box.see(f'{i}.0')
        buttons=row(top,22,(12,12))
        button(buttons,'保存',save,'main',pad=24).pack(side='right')
        button(buttons,'取消',top.destroy,'plain',pad=17).pack(side='right',padx=8)
        top.bind('<Return>',save)
        top.bind('<Escape>',lambda e:top.destroy())
        fields[0].selection_range(0,'end')
        fields[0].focus_set()

    def _queue_state(self):
        return (self._text(),self._selected.copy(),self._scenes.copy(),self._episodes.copy(),
                self._source,self._candidate,self._reason,getattr(self,'_last_title',''),self.name_box.yview()[0],
                self._active_project,self._pending_archive)

    def _restore_rows(self,state,keep):
        _,selected,scenes,episodes,source,candidate,reason,title,y,active,pending=state
        if not self._indices:return
        self._selected={j for j,i in enumerate(keep,1) if i in selected and j in self._indices}
        self._scenes={j for j,i in enumerate(keep,1) if i in scenes and j in self._indices}
        self._episodes={j:episodes[i] for j,i in enumerate(keep,1) if i in episodes}
        self._source=source
        self._last_title=title
        self.final_title_var.set(title)
        if self._csv_source():
            self._candidate,self._reason=candidate,reason
            self._active_project=active
            self._approved_text=self._text() if active else ''
            self._pending_archive=pending
            if pending:self._run_match_preview_async()
        elif candidate and reason!='手动选择':
            self._candidate,self._reason=candidate,reason
        elif source and not candidate:self._run_match_preview_async()
        self._refresh_editor()
        self._render_plan()
        self.name_box.yview_moveto(y)

    def remove_rows(self,indices):
        if self._running:return
        removed=self._indices.intersection(indices)
        if not removed:return
        state=self._queue_state()
        rows=state[0].split('\n')
        keep=[i for i in range(1,len(rows)+1) if i not in removed]
        self._replace_text('\n'.join(rows[i-1] for i in keep))
        self._restore_rows(state,keep)
        self._undo_queue=state
        self.undo_btn.pack(side='left',padx=5)
        self._log(f'已从本次名单移除 {len(removed)} 条，可撤销。')

    def undo_delete(self):
        if self._running or not self._undo_queue:return
        state=self._undo_queue
        # 撤销只恢复名单，保留删除之后用户选定的去向。
        if self._indices:
            current=self._queue_state()
            state=state[:5]+current[5:8]+state[8:9]+current[9:]
        else:
            state=state[:5]+('','',state[7],state[8],'',False)
        self._replace_text(state[0])
        self._restore_rows(state,range(1,state[0].count('\n')+2))
        self._log('已撤销上一次删除。')

    def _modified(self,event=None):
        if not self.name_box.edit_modified(): return
        self.name_box.edit_modified(False)
        if self._text()!=self._snapshot:
            state=self._queue_state()
            same=self._snapshot.count('\n')==state[0].count('\n')
            self._reset_batch()
            if same and (state[1] or state[4]):
                self._restore_rows(state,range(1,state[0].count('\n')+2))

    def _reset_batch(self):
        self._hide_notice()
        self._snapshot=self._text()
        self._undo_queue=None
        self.undo_btn.pack_forget()
        self._scenes.clear()
        self._episodes.clear()
        self._source=''
        self._pending_archive=False
        self._selected.clear()
        self._row_status.clear()
        self._last_fail_names=[]
        self._last_pairs={}
        self._active_project=self._candidate=self._approved_text=self._reason=''
        self.final_title_var.set('')
        self._revision+=1
        self._auto_title=None
        self._last_title=''
        self.rerun_btn.pack_forget()
        self._reset_progress()
        for tag in ('hl_run','hl_ok','hl_fail','hl_pick'):
            self.name_box.tag_remove(tag,'1.0','end')
        self._refresh_editor()
        self._render_plan()

    def _refresh_editor(self):
        for i,b in enumerate(self.mode_buttons):
            b.configure(style='Soft.TButton' if i==int(self._dual) else 'Plain.TButton')
        self._indices={i for i,s in enumerate(self._text().split('\n'),1) if s.strip()}
        self.counter.configure(text=f'{len(self._indices)} 人' if self._dual else f'{len(self._indices)} 条')
        self.empty_tip.configure(text='姓名和身份用 Tab 分隔，身份可以留空' if self._dual else '支持 Excel、CSV、TXT 和直接粘贴')
        self.source_label.configure(text=self._source or ('开始后依次标记姓名、身份两条轨道' if self._dual else '请先在剪映中选中姓名文字条'))
        if self._scenes and self._indices-self._scenes:
            self.meta.pack(side='right',fill='y',before=self.name_box)
            self.kind_title.place(relx=1,x=-303,y=8)
            self.episode_title.place(relx=1,x=-248,y=8)
            self.kinds[0].configure(text='角色 '+str(len(self._indices-self._scenes)))
            self.kinds[1].configure(text='场景 '+str(len(self._scenes)))
            self.kind_bar.pack(side='left')
        else:
            self.kind_bar.pack_forget()
            self.meta.pack_forget()
            self.episode_title.place_forget()
            self.kind_title.place_forget()
        self._empty_hint()
        self._scope()
        self.root.after_idle(self._paint_gutter)

    def _empty_hint(self):
        if not self._text() and self.root.focus_get()!=self.name_box:
            self.empty.place(relx=.5,rely=.56,anchor='center')
        else:
            self.empty.place_forget()

    def _animate_status(self):
        if self._line_fx:return
        def frame():
            self._line_fx=None
            live=False
            if self._running and not getattr(self._runner,'is_paused',False):
                if self.statuses.find_withtag('busy'):
                    self.statuses.itemconfigure('busy',start=-int(time.monotonic()*300)%360)
                live=True
            if self._last_tick:
                line_no,started=self._last_tick
                t=min(1,(time.monotonic()-started)/.24)
                tag=f'ok{line_no}'
                info=self.name_box.dlineinfo(f'{line_no}.0')
                if info and self.gutter.find_withtag(tag):
                    y=info[1]+info[3]//2
                    k=1-(1-t)**2
                    if k<.4:self.gutter.coords(tag,12,y,12+10*k,y+10*k)
                    else:self.gutter.coords(tag,12,y,16,y+4,16+10*(k-.4),y+4-13*(k-.4))
                if t==1:self._last_tick=None
                else:live=True
            if live:self._line_fx=self.root.after(32,frame)
        frame()

    def _paint_gutter(self,*args):
        if not hasattr(self,'name_box') or not hasattr(self,'_indices'): return
        g=self.gutter
        g.delete('all')
        self.statuses.delete('all')
        self.meta.delete('all')
        self.actions.delete('all')
        i=int(self.name_box.index('@0,0').split('.')[0])
        while True:
            info=self.name_box.dlineinfo(f'{i}.0')
            if not info: break
            if i in self._indices:
                y=info[1]+info[3]//2
                on=i in self._selected
                status=self._row_status.get(i)
                bg=ROW_COLORS.get(status)
                if bg:
                    # The text tag covers the full line. Align the adjoining canvases with the same bounds.
                    top=max(7,info[1])
                    bottom=min(self.name_box.winfo_height()-7,info[1]+info[3])
                    if bottom>top:
                        for part in (g,self.meta,self.statuses,self.actions):
                            part.create_rectangle(0,top,part.winfo_width(),bottom,fill=bg,outline='',tags=f'band{i}')
                if not self._running:
                    for j,action in enumerate(('edit','remove')):
                        hover=self._hover_action==(i,j)
                        x=15+j*31
                        if hover:self.actions.create_oval(x-13,y-13,x+13,y+13,fill=LIGHT if not j else '#492D39',outline='')
                        self.actions.create_image(x,y,image=self._icons[action,hover])
                # A result mark is not a selection for the next export.
                if status in ('ok','fail'):
                    tint=ACCENT if status=='ok' else ERROR
                    g.create_oval(8,y-9,26,y+9,fill=tint,outline='')
                    if status=='ok':
                        g.create_line(12,y,16,y+4,22,y-4,width=2,capstyle='round',joinstyle='round',
                                      fill='#10332C',tags=f'ok{i}')
                    else:
                        for sign in (1,-1):
                            g.create_line(17-sign*4,y-4,17+sign*4,y+4,width=2,capstyle='round',fill='#511427')
                else:
                    g.create_rectangle(10,y-7,24,y+7,outline=ACCENT if on else '#606D7C',fill=ACCENT if on else PAPER)
                    if on:g.create_line(13,y,16,y+3,22,y-4,width=2,fill=PAPER)
                color={'ok':'#8795A7','fail':'#FF889C','running':'#95C8FF'}.get(self._row_status.get(i),MUTED)
                g.create_text(51,y,anchor='e',text=f'{i:02}',fill=color,font=latin(13))
                title,fg={'ok':('已完成',ACCENT),'fail':('失败',ERROR),'running':('处理中','#FFBF62'),
                          'skip':('已跳过','#8EB6E5')}.get(status,('待处理',MUTED) if not self._selected or on else ('未选中','#78808D'))
                if self._scenes:
                    scene=i in self._scenes
                    color='#E3B573' if scene else '#A2BDE1'
                    self.meta.create_text(7,y,text='场景' if scene else '角色',fill=color,font=face(12),anchor='w')
                    ep=self._episodes.get(i,'')
                    self.meta.create_text(62,y,text=ep[:7]+('…' if len(ep)>7 else '') if ep else '—',
                                          fill=MUTED if ep else '#647081',font=face(12),anchor='w')
                if status=='running':
                    fg='#95C8FF'
                    self.statuses.create_arc(6,y-6,18,y+6,start=0,extent=268,width=2,style='arc',outline=fg,tags='busy')
                    g.create_line(2,y-9,2,y+9,width=3,capstyle='round',fill=fg)
                else:self.statuses.create_oval(10,y-3,16,y+3,fill=fg,outline='')
                self.statuses.create_text(24,y,anchor='w',text=title,font=face(12),fill=fg)
            i+=1
            if i>int(self.name_box.index('end-1c').split('.')[0]): break

    def _scope(self):
        n=len(self._selected)
        self.scope_label.configure(text=f'只做勾选的 {n} 条' if n else ('未勾选时处理全部' if self._indices else ''))
        self.select_all.configure(text='取消勾选' if n else '全选')
        if n:self.remove_many.pack(side='right',padx=(0,3))
        else:self.remove_many.pack_forget()
        self.name_box.tag_remove('hl_pick','1.0','end')
        self.name_box.tag_lower('hl_pick')
        for i in self._selected:
            self.name_box.tag_add('hl_pick',f'{i}.0',f'{i}.end+1c')
        for i,b in enumerate(self.kinds):
            scope=self._scenes if i else self._indices-self._scenes
            b.configure(style='Soft.TButton' if scope and scope==self._selected else 'Plain.TButton')
        self._paint_gutter()

    def _check_line(self,e):
        i=int(self.name_box.index('@0,%d'%e.y).split('.')[0])
        info=self.name_box.dlineinfo(f'{i}.0')
        if not self._running and i in self._indices and info and info[1]<=e.y<info[1]+info[3]:
            self._selected.symmetric_difference_update([i])
            self._selection_changed()

    def select_kind(self,scenes):
        if self._running:return
        self._selected=self._scenes.copy() if scenes else self._indices-self._scenes
        self._selection_changed()
        if self._selected:self.name_box.yview(f'{min(self._selected)}.0')

    def _toggle_all(self):
        if self._running: return
        self._selected=set() if self._selected else self._indices.copy()
        self._selection_changed()

    def _selection_changed(self):
        if not self._csv_source():
            self._active_project=self._approved_text=''
        self._last_fail_names=[]
        self._row_status.clear()
        for tag in ('hl_run','hl_ok','hl_fail'): self.name_box.tag_remove(tag,'1.0','end')
        self._reset_progress()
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
            stems={}
            for i,row_text in enumerate(lines,1):
                if not row_text.strip() or (self._selected and i not in self._selected):continue
                if '\t' in row_text:
                    raise ValueError('检测到多列。请切换双文本，或只粘贴姓名一列。')
                name=row_text.strip()
                try: key=media_stem(name).casefold()
                except ValueError as ex: raise ValueError(f'第 {i} 行「{name}」{ex}') from ex
                if key in stems and stems[key]!=name:
                    raise ValueError(f'第 {i} 行「{name}」与「{stems[key]}」导出文件同名，请调整其中一条。')
                stems[key]=name
                names.append(name)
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
                    sep='\x1f' if ext=='.txt' and '\t' not in text and ',' not in text.partition('\n')[0] else '\t' if ext=='.tsv' or (ext=='.txt' and '\t' in text) else ','
                    rows=list(csv.reader(io.StringIO(text),delimiter=sep))
                if not rows:raise ValueError('文件为空。')
                header=[str(x or '').strip().lower() for x in rows[0]]
                col=next((header.index(k) for k in dual_text.NAME if k in header),None)
                if col is None:col=self._detect_english_col(header)
                names=[]
                scenes=set()
                episodes={}
                serial=header.index('序号') if '序号' in header else None
                episode=header.index('对应集数') if '对应集数' in header else None
                for cells in rows[int(col is not None):]:
                    pool=cells if col is None else cells[col:col+1]
                    value=next((str(c).strip() for c in pool if c is not None and str(c).strip()
                                and (col is not None or len(cells)==1 or self._is_english_name(str(c)))),None)
                    if not value or value in names: continue
                    if re.search(r'[\r\n\t]',value):
                        raise ValueError(f'「{value[:24]}」含换行或制表符，请将每条文字写在一行内。')
                    names.append(value)
                    if episode is not None and len(cells)>episode:
                        episodes[len(names)]=str(cells[episode] or '').strip()
                    if (serial is not None and episode is not None and len(cells)>max(serial,episode)
                            and not cells[serial] and cells[episode]):
                        scenes.add(len(names))
                if not names:raise ValueError('没有找到可导出的文字，请检查英文名列。')
                self._set_names(names)
                self._scenes=scenes
                self._episodes=episodes
                if scenes:self._log(f'识别到 {len(names)-len(scenes)} 个角色、{len(scenes)} 条场景文字。')
                for name in names:
                    if media_stem(name)!=name:self._log(f'仅文件名调整  {name}  →  {media_stem(name)}.mp4')
            self._source=os.path.basename(path)
            self._fill_title_from_path(path)
            self._last_title=self.final_title_var.get()
            self._refresh_editor()
            self._log(f'导入 {self._source}，共 {len(self._indices)} 条。')
            if auto_preview:
                self._pending_archive=self._csv_source()
                self._run_match_preview_async()
        except Exception as ex:
            messagebox.showerror('导入失败',str(ex),parent=self.root)

    def load_csv(self,auto_preview=True):
        self.import_file(auto_preview=auto_preview)

    def load_txt(self,auto_preview=True):
        self.import_file(auto_preview=auto_preview)


    def _csv_source(self):
        return not self.lite and self._source.lower().endswith('.csv')

    def _paths_changed(self,*args):
        self._hide_notice()
        if args and self._csv_source() and self._active_project:
            if args[0]!=str(self.final_root_var):
                self._render_plan()
                return
            self._pending_archive=True
        self._revision+=1
        self._active_project=self._approved_text=self._candidate=self._reason=''
        if self._source and not self._running and (self.final_root_var.get().strip() or self._pending_archive):
            ticket=self._revision
            self.root.after(350,lambda:self._run_match_preview_async() if ticket==self._revision else None)
        self._render_plan()

    def _run_match_preview_async(self):
        if self.lite or not self._source:return
        if not self.final_root_var.get().strip():
            if self._pending_archive:
                self._offer(self._revision,None,'尚未设置项目根目录')
            return
        self._revision+=1
        ticket=self._revision
        base=self.final_root_var.get().strip()
        title=getattr(self,'_last_title','') or self.final_title_var.get().strip()
        # 按整份名单匹配，勾选只决定本次生成哪些条目。
        names=[s.split('\t',1)[0].strip() for s in self._text().splitlines() if s.strip()]
        self._reason='正在匹配项目…'
        self._render_plan()
        def work():
            try:project,reason=self.match(base,title,names)
            except OSError:project,reason=None,'项目目录不可用，检查网络或根目录'
            try:self.root.after(0,self._offer,ticket,project,reason)
            except (RuntimeError,tk.TclError):pass
        threading.Thread(target=work,daemon=True).start()

    def _offer(self,ticket,project,reason):
        if self._revision!=ticket or self._running or self._active_project:return
        self._candidate=project or ''
        self._reason=reason
        if self._pending_archive:
            if project and reason=='剧名匹配':
                try:
                    self._approve(project,matched=True)
                    return
                except (ValueError,OSError) as ex:
                    self._reason=str(ex)
            elif project:
                self._reason='有多个相似项目，请选择' if '多命中' in reason else '仅人名相似，请核对项目'
            self._log('需要确认归档项目  '+self._reason)
            self._render_plan()
            if not self.root.grab_current():
                self.project_dialog()
            return
        self._log(('已匹配项目  '+project) if project else '未匹配  '+reason)
        self._render_plan()

    def choose_route(self,archive):
        if self._running:return
        if not archive:
            self._hide_notice()
            self._revision+=1
            self._pending_archive=False
            self._active_project=self._approved_text=''
            if not self._candidate:self._reason=''
            self._render_plan()
            self._log('本次仅输出，不归档到项目。')
        elif self._pending_archive:self.project_dialog()
        elif self._candidate and not self._active_project and not self.lite:
            try:self._approve(self._candidate)
            except (ValueError,OSError) as ex:messagebox.showwarning('项目不可用',str(ex),parent=self.root)
        elif not self.lite:self.project_dialog()

    def preview_final_match(self,auto=False):
        if auto:self._run_match_preview_async()
        else:self.project_dialog()

    def _approve(self,project,*,matched=False):
        if self.lite or not project or self._running:raise ValueError('请先选择项目。')
        plan=self._plan(project)
        plan.validate()
        self._revision+=1
        self._reason='剧名匹配' if matched else '手动选择'
        self._candidate=project
        self._pending_archive=False
        self._active_project=project
        self._approved_text=self._text()
        self._render_plan()
        self._log(('已自动匹配并启用归档  ' if self._reason=='剧名匹配' else '本次已选择项目  ')+plan.destination)

        self._show_match_notice(plan)
        self._play_beep('match')

    def _hide_notice(self):
        if self._notice_timer:
            self.root.after_cancel(self._notice_timer)
            self._notice_timer=None
        if self._notice:
            self._notice.destroy()
            self._notice=None

    def _show_match_notice(self,plan):
        self._hide_notice()
        notice=self._notice=tk.Frame(self.root,bg='#17332F',highlightbackground='#378872',
                                     highlightthickness=1,padx=14,pady=10)
        dot=tk.Canvas(notice,width=28,height=28,bg=notice['bg'],bd=0,highlightthickness=0)
        dot.pack(side='left',padx=(0,12))
        dot.create_oval(1,1,27,27,fill=ACCENT,outline='')
        dot.create_line(7,14,12,19,21,9,fill=BG,width=2,capstyle='round',joinstyle='round')
        content=tk.Frame(notice,bg=notice['bg'])
        content.pack(side='left')
        title='匹配成功' if self._reason=='剧名匹配' else '归档项目已选定'
        caption=label(content,title+'   ·   已启用项目归档',ACCENT,14,True)
        caption.pack(anchor='w')
        path=label(content,os.path.normpath(plan.destination),INK,12,wraplength=460,justify='left')
        path.pack(anchor='w',pady=(3,0))
        for w in (notice,dot,content,caption,path):
            w.bind('<Button-1>',lambda e:self._hide_notice())
        def slide(i):
            if notice!=self._notice:return
            notice.place(relx=.5,rely=1,y=-84+round(12*(1-i/8)**2),anchor='s')
            notice.lift()
            self._notice_timer=(self.root.after(16,slide,i+1) if i<8
                                else self.root.after(2600,self._hide_notice))
        slide(0)

    def project_dialog(self):
        if self._running or self.lite:return
        if not self._indices:
            messagebox.showinfo('选择项目','请先导入或输入本次名单。',parent=self.root)
            return
        base=self.final_root_var.get().strip()
        self._hide_notice()
        pending=self._pending_archive
        if not base and not pending:
            self.pick_final_root()
            base=self.final_root_var.get().strip()
            if not base:return
        self._revision+=1
        ticket=self._revision
        if '正在匹配' in self._reason:
            self._reason='请选择归档项目' if pending else ''
            self._render_plan()
        top=tk.Toplevel(self.root)
        top.title('选择本次归档项目')
        dark_title(top)
        top.configure(bg=PAPER)
        top.transient(self.root)
        self._center(top,640,512)
        top.minsize(596,420)
        top.grab_set()
        header=row(top,22,(18,6))
        glyph(header,'layers',ACCENT).pack(side='left')
        label(header,'确认归档项目' if pending else '选择归档项目',size=18,bold=True).pack(side='left',padx=8)
        label(header,'项目库   '+(base or '未设置'),MUTED,12,anchor='e',width=1).pack(side='right',fill='x',expand=True)
        hint=label(top,self._reason if pending else '输入剧名或项目编号，也可以直接选择下方的项目。',
                   '#FFCB83' if pending else MUTED,13,anchor='w',wraplength=552)
        hint.pack(fill='x',padx=22)
        search=row(top,22,(14,6))
        query=tk.StringVar(value=self._last_title if pending else '')
        retry=button(search,'重新匹配',lambda:rematch(),'soft',pad=14)
        retry.pack(side='right',padx=(10,0))
        retry.configure(state='disabled')
        entry=ttk.Entry(search,textvariable=query,font=face(14))
        entry.pack(fill='x',expand=True,side='left')
        summary=label(top,'项目列表',MUTED,12)
        summary.pack(anchor='w',padx=22)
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
                path.configure(text='选择项目可查看最终目录。也可以点击「仅输出」跳过归档。')
                return
            try:
                plan=self._plan(box.get(selected[0]))
                path.configure(text=('移入  ' if plan.move else '复制到  ')+plan.destination+'    ·    同名'+self.conflict_var.get())
            except ValueError as ex:
                path.configure(text=str(ex))
                ok.configure(state='disabled')
        def fill(*_):
            box.delete(0,'end')
            key=title_key(query.get().strip())
            hits=[p for p in choices if key in title_key(p)]
            chosen=self._active_project or self._candidate
            if key and len(hits)==1:
                chosen=hits[0]
            if key and not hits and choices:
                summary.configure(text='没找到同名项目，以下为全部项目')
                hits=choices
            else:
                summary.configure(text=f'可选项目   {len(hits)}')
            if pending and (not key or len(hits)>1):
                chosen=''
            for i,p in enumerate(hits):
                box.insert('end',p)
                if p==chosen:
                    box.selection_set(i)
                    box.see(i)
            preview()
        def rematch(*_):
            if not choices:return
            title=query.get().strip()
            matches=title_matches(choices,title)
            if len(matches)!=1:
                hint.configure(text=('找到多个相似项目，请从下方选择。' if matches else
                                     '没有匹配到项目，请修改剧名或直接选择下方项目。'),fg='#FFCB83')
                return
            index=box.get(0,'end').index(matches[0])
            box.selection_clear(0,'end')
            box.selection_set(index)
            confirm(title=title)
        def confirm(*_,title=None):
            if not box.curselection() or ticket!=self._revision:return
            selected=box.get(box.curselection()[0])
            try:self._approve(selected,matched=bool(title))
            except (ValueError,OSError) as ex:
                messagebox.showwarning('无法归档',str(ex),parent=top)
                return
            self._last_title=self._auto_title=title or selected
            self.final_title_var.set(self._last_title)
            top.destroy()
        def output_only():
            top.destroy()
            self.choose_route(0)
        ok=button(actions,'确认归档',confirm,'main')
        ok.pack(side='right')
        ok.configure(state='disabled')
        button(actions,'仅输出',output_only,'plain',pad=16).pack(side='right',padx=10)
        if not pending:button(actions,'取消',top.destroy,'link').pack(side='right')
        button(actions,'归档设置',lambda:(top.destroy(),self.options(2)),'link').pack(side='left')
        box.bind('<<ListboxSelect>>',preview)
        box.bind('<Double-Button-1>',confirm)
        query.trace_add('write',fill)
        entry.bind('<Return>',rematch)
        box.bind('<Return>',confirm)
        top.bind('<Escape>',lambda e:top.destroy())
        def loaded(items,error):
            if not top.winfo_exists() or ticket!=self._revision:return
            choices.extend(items)
            fill()
            if choices:
                retry.configure(state='normal')
            else:
                path.configure(text=error or '此目录下没有可选项目。')
                entry.configure(state='disabled')
        def worker():
            try:
                with os.scandir(base) as it:items=sorted(e.name for e in it if e.is_dir())
                error=''
            except OSError as ex:items,error=[],str(ex)
            try:self.root.after(0,loaded,items,error)
            except (RuntimeError,tk.TclError):pass
        if base:
            threading.Thread(target=worker,daemon=True).start()
        else:
            loaded([],'请在归档设置中选择项目根目录，或点击「仅输出」。')
        entry.selection_range(0,'end')
        entry.focus_set()

    def _execution_plan(self):
        if self._pending_archive:
            raise ValueError('请先确认归档项目，或点击「仅输出」。')
        plan=self._plan()
        plan.validate()
        return plan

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
            self.footer_title.configure(text='请检查输出设置',fg='#FF8B9E')
            self.footer_path.configure(text=str(ex))
            return
        active=bool(plan.project)
        pending=self._pending_archive
        matching='正在匹配' in self._reason
        if not self._running:
            for widget in (self.start_btn,self.preview_btn):
                widget.configure(state='disabled' if pending else 'normal')
            self.rerun_btn.configure(state='normal' if self._last_fail_names and not pending else 'disabled')
        if not self.lite:
            self.project_btn.configure(text='重新匹配' if pending else '更换项目')
        self.library_path.configure(text='项目库    '+(self.final_root_var.get() or '未设置'))
        self.match_badge.configure(text=('正在匹配…' if pending and matching else '待选择项目' if pending else '已启用归档' if active else
            '仅输出' if self._candidate else
            ('正在匹配…' if '正在匹配' in self._reason else '未匹配' if self._reason else '')),
            fg=ACCENT if self._candidate or active else MUTED)
        for i,(card,head,badge,lb,dot,desc) in enumerate(self.routes):
            on=i==int(active or pending)
            bg='#16342F' if on else PAPER
            card.configure(highlightbackground=ACCENT if on else BORDER,highlightcolor=ACCENT if on else BORDER)
            for w in (card,head,badge,lb,dot,desc):w.configure(bg=bg)
            lb.configure(fg=ACCENT if on else INK)
            dot.delete('all')
            dot.create_oval(2,2,16,16,outline=ACCENT if on else '#536170',width=2)
            if on:dot.create_oval(6,6,12,12,fill=ACCENT,outline=ACCENT)
            if not i:
                text=plan.output
            elif pending:text=self._last_title or '等待选择项目'
            elif active:text=plan.project
            elif self._candidate:text=self._candidate
            else:text='导入 CSV 自动归档，也可手动选择'
            if i:
                lb.configure(text='本批归档到项目' if active else '项目归档')
                desc.configure(fg=ACCENT if active else MUTED)
            desc.configure(text=text if len(text)<37 else text[:12]+'…'+text[-20:],height=1)
        if active:
            policy='移入项目' if plan.move else '复制到项目，保留原件'
            note=policy+'  ·  同名'+self.conflict_var.get()
        elif pending:note='正在查找项目，可随时切回仅输出。' if matching else '请重新匹配或选择仅输出。'
        elif self.lite:note='仅保存到上方输出目录。'
        elif self._candidate:note='当前仅输出，点击项目可启用归档。'
        elif self._reason:note=self._reason
        else:note='手动输入或粘贴名单时默认仅输出。'
        self.route_note.configure(text=note,fg=ACCENT if active else MUTED)
        self.format_label.configure(text='MP4 + MOV' if self.transparent_var.get() else 'MP4')
        n=len(self._selected or self._indices)
        scope=f'已选 {n} 条' if self._selected else f'全部 {n} 条' if n else '等待导入'
        if not self._running and not self._row_status:
            self.count_label.configure(text=f'0 / {n}')
        if self._selected and self.resume_var.get():
            scope+='   ·   跳过已有成片'
        if pending:
            self.footer_title.configure(text=f'{scope}   ·   项目归档',fg=INK)
            self.footer_path.configure(text='正在查找项目…' if matching else '请重新匹配项目，或切换为仅输出')
            self.start_btn.configure(text='  匹配中…' if matching else '  待选择项目')
            return
        title=('移入项目' if plan.move else '复制到项目') if active else '仅输出'
        self.footer_title.configure(text=f'{scope}   ·   {title}'+('   ·   同名'+self.conflict_var.get() if active else ''),fg=INK)
        self.footer_path.configure(text=plan.destination)
        self.start_btn.configure(text='  '+('生成并归档' if active else '开始批量')+(f'  {n}' if n else ''))

    def copy_destination(self):
        if self._pending_archive:return
        self.root.clipboard_clear()
        self.root.clipboard_append(self.footer_path.cget('text'))
        self._log('已复制本次成片路径')

    def _finish_scope(self):
        if not self._csv_source():
            self._active_project=self._approved_text=''
        self._controls(False)
        self._render_plan()
        if self._current_plan and self._current_plan.project:
            self._log('本名单保留归档项目。' if self._csv_source() else '本批结束，下一批默认仅输出。')
        self._current_plan=None

    def show_help(self):
        messagebox.showinfo('工作台使用说明',
            '1. 输入姓名或导入名单。双文本可从 Excel 粘贴姓名、身份两列。\n\n'
            '2. 默认生成全部。导入 CSV 自动查找项目，手输或粘贴默认仅输出。\n\n'
            '3. 匹配成功自动归档。未匹配时可修改剧名重试、直接选项目或切换为仅输出。\n\n'
            '4. 单文本请先在剪映中选中文字条。双文本在截图中先标记姓名，再标记身份。'
            '请避开白色播放头，运行期间不要操作剪映或剪贴板。\n\n'
            '5. 开启断点续跑会跳过已有成片。补做旧角色时请关闭。',parent=self.root)
