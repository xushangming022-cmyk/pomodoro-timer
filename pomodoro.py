#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pomodoro Timer - Desktop番茄钟应用"""

import tkinter as tk
from tkinter import messagebox, ttk
import json
import os
import math
from datetime import date

try:
    import winsound
    HAS_SOUND = True
except ImportError:
    HAS_SOUND = False


class PomodoroApp:
    """番茄时钟主应用"""

    COLORS = {
        'bg': '#F0F2F5',
        'card': '#FFFFFF',
        'text': '#2C3E50',
        'text_light': '#95A5A6',
        'focus': '#E74C3C',
        'focus_dim': '#C0392B',
        'focus_bg': '#FFEBEE',
        'break': '#27AE60',
        'break_dim': '#1E8449',
        'break_bg': '#E8F5E9',
        'progress_bg': '#E8E8E8',
        'btn_disabled': '#BDC3C7',
    }

    DEFAULTS = {
        'focus': 25,
        'short_break': 5,
        'long_break': 15,
        'long_break_interval': 4,
    }

    def __init__(self):
        self.root = tk.Tk()
        self.root.title('番茄时钟')
        self.root.geometry('420x580')
        self.root.resizable(False, False)

        self.state = 'idle'   # idle | running | paused
        self.mode = 'focus'   # focus | short_break | long_break
        self.pomodoro_count = 0
        self.today_count = 0
        self.remaining = self.DEFAULTS['focus'] * 60
        self.total = self.DEFAULTS['focus'] * 60
        self._timer_id = None

        settings_dir = os.path.dirname(os.path.abspath(__file__))
        self._settings_path = os.path.join(settings_dir, 'settings.json')
        self._load_settings()

        self._build_ui()
        self._update_all()

        self.root.protocol('WM_DELETE_WINDOW', self._on_close)
        self._center_window()

    # ── helpers ──────────────────────────────────────────────

    def _center_window(self):
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        w, h = 420, 580
        self.root.geometry(f'+{(sw - w) // 2}+{(sh - h) // 2}')

    def _color(self):
        return self.COLORS['focus'] if self.mode == 'focus' else self.COLORS['break']

    def _color_dim(self):
        return self.COLORS['focus_dim'] if self.mode == 'focus' else self.COLORS['break_dim']

    def _color_bg(self):
        return self.COLORS['focus_bg'] if self.mode == 'focus' else self.COLORS['break_bg']

    def _mode_text(self):
        return {'focus': '专注', 'short_break': '短休息', 'long_break': '长休息'}[self.mode]

    # ── UI 构建 ─────────────────────────────────────────────

    def _build_ui(self):
        root = self.root
        root.configure(bg=self.COLORS['bg'])

        # 主容器
        self._main = tk.Frame(root, bg=self.COLORS['bg'])
        main = self._main
        main.pack(fill='both', expand=True, padx=30, pady=20)

        # 标题
        tk.Label(main, text='🍅  番茄时钟', font=('Microsoft YaHei', 20, 'bold'),
                 bg=self.COLORS['bg'], fg=self.COLORS['text']).pack(pady=(5, 0))
        tk.Label(main, text='Pomodoro Timer', font=('Segoe UI', 9),
                 bg=self.COLORS['bg'], fg=self.COLORS['text_light']).pack()

        # 阶段标签
        self._phase_lbl = tk.Label(main, text='准备开始', font=('Microsoft YaHei', 12),
                                   bg=self.COLORS['bg'], fg=self._color())
        self._phase_lbl.pack(pady=(10, 0))

        # 画布 — 圆形进度
        self._canvas = tk.Canvas(main, width=230, height=230,
                                 bg=self.COLORS['bg'], highlightthickness=0)
        self._canvas.pack(pady=(5, 0))

        # 轮次信息
        self._session_lbl = tk.Label(main, text='', font=('Microsoft YaHei', 10),
                                     bg=self.COLORS['bg'], fg=self.COLORS['text_light'])
        self._session_lbl.pack()

        # 控制按钮
        btn_f = tk.Frame(main, bg=self.COLORS['bg'])
        btn_f.pack(pady=8)
        self._start_btn = self._mkbutton(btn_f, '开始', self._start, 0)
        self._pause_btn = self._mkbutton(btn_f, '暂停', self._pause, 1)
        self._skip_btn = self._mkbutton(btn_f, '跳过', self._skip, 2)
        self._reset_btn = self._mkbutton(btn_f, '重置', self._reset, 3)
        self._pause_btn.config(state='disabled')
        self._skip_btn.config(state='disabled')
        self._reset_btn.config(state='disabled')

        # 任务输入
        self._task_f = tk.Frame(main, bg=self.COLORS['bg'])
        task_f = self._task_f
        task_f.pack(fill='x', pady=(10, 0))
        tk.Label(task_f, text='📋 当前任务', font=('Microsoft YaHei', 10),
                 bg=self.COLORS['bg'], fg=self.COLORS['text']).pack(anchor='w')
        self._task_entry = tk.Entry(task_f, font=('Microsoft YaHei', 10),
                                    relief='solid', bd=1, bg=self.COLORS['card'],
                                    fg=self.COLORS['text'])
        self._task_entry.pack(fill='x', pady=(3, 0), ipady=4)
        if self._task_text:
            self._task_entry.insert(0, self._task_text)
        self._task_entry.bind('<Return>', lambda e: self._save_settings())

        # 底部栏
        self._bottom = tk.Frame(main, bg=self.COLORS['bg'])
        bottom = self._bottom
        bottom.pack(fill='x', side='bottom', pady=(10, 0))
        self._stats_lbl = tk.Label(bottom, text='', font=('Microsoft YaHei', 9),
                                   bg=self.COLORS['bg'], fg=self.COLORS['text_light'])
        self._stats_lbl.pack(side='left')
        self._settings_btn = tk.Label(bottom, text='⚙️ 设置', font=('Microsoft YaHei', 9),
                                      bg=self.COLORS['bg'], fg=self._color(), cursor='hand2')
        self._settings_btn.pack(side='right')
        self._settings_btn.bind('<Button-1>', lambda e: self._open_settings())

    def _mkbutton(self, parent, text, cmd, col):
        btn = tk.Button(parent, text=text, command=cmd,
                        font=('Microsoft YaHei', 10, 'bold'),
                        bg=self._color(), fg='white', relief='flat', bd=0,
                        padx=14, pady=5, cursor='hand2',
                        activebackground=self._color_dim(),
                        activeforeground='white')
        btn.grid(row=0, column=col, padx=4)
        return btn

    def _refresh_button_colors(self):
        color = self._color()
        dim = self._color_dim()
        for btn in (self._start_btn, self._pause_btn, self._skip_btn, self._reset_btn):
            if btn['state'] != 'disabled':
                btn.configure(bg=color, activebackground=dim)

    # ── 画布绘制 ─────────────────────────────────────────────

    def _draw_circle(self, progress=1.0):
        cv = self._canvas
        cv.delete('all')
        cx = cy = 115
        r, w = 80, 10

        # 背景圆环
        cv.create_oval(cx - r, cy - r, cx + r, cy + r,
                       outline=self.COLORS['progress_bg'], width=w)

        # 进度弧
        color = self._color()
        cv.create_arc(cx - r, cy - r, cx + r, cy + r,
                      start=90, extent=-360 * progress,
                      outline=color, width=w, style='arc')

        # 中间时间
        m, s = divmod(self.remaining, 60)
        cv.create_text(cx, cy - 8, text=f'{m:02d}:{s:02d}',
                       font=('Microsoft YaHei', 36, 'bold'),
                       fill=self.COLORS['text'])

        # 底部小字：当前模式
        cv.create_text(cx, cy + 28, text=self._mode_text(),
                       font=('Microsoft YaHei', 11), fill=color)

    # ── 状态更新 ─────────────────────────────────────────────

    def _update_all(self):
        progress = self.remaining / self.total if self.total > 0 else 0
        self._draw_circle(progress)

        if self.state == 'idle':
            if self.mode == 'focus':
                self._phase_lbl.config(text='准备开始专注', fg=self._color())
            else:
                self._phase_lbl.config(text='休息一下吧', fg=self._color())
        elif self.state == 'running':
            if self.mode == 'focus':
                self._phase_lbl.config(text='专注工作中 💪', fg=self._color())
            else:
                self._phase_lbl.config(text='休息中 😊', fg=self._color())
        else:  # paused
            self._phase_lbl.config(text='已暂停 ⏸️', fg=self.COLORS['text_light'])

        nth = (self.pomodoro_count % self.DEFAULTS['long_break_interval']) + 1
        self._session_lbl.config(
            text=f'第 {nth} 轮  ·  今日完成 {self.today_count} 个番茄')
        self._stats_lbl.config(
            text=f'今日进度: {self.today_count}/8 个番茄')

        bg = self._color_bg()
        self.root.configure(bg=bg)
        self._main.configure(bg=bg)
        self._task_f.configure(bg=bg)
        self._bottom.configure(bg=bg)
        self._settings_btn.configure(bg=bg)

    # ── 计时器核心 ────────────────────────────────────────────

    def _start(self):
        if self.state == 'idle':
            self.total = self.remaining
        self.state = 'running'
        self._start_btn.config(state='disabled')
        self._pause_btn.config(state='normal', bg=self._color(), text='暂停')
        self._skip_btn.config(state='normal', bg=self._color())
        self._reset_btn.config(state='normal', bg=self._color())
        self._tick()

    def _tick(self):
        if self.state != 'running':
            return
        if self.remaining > 0:
            self.remaining -= 1
            self._update_all()
            self._timer_id = self.root.after(1000, self._tick)
        else:
            self._on_complete()

    def _pause(self):
        if self.state == 'running':
            self.state = 'paused'
            if self._timer_id:
                self.root.after_cancel(self._timer_id)
                self._timer_id = None
            self._start_btn.config(state='normal', bg=self._color(), text='继续')
            self._pause_btn.config(bg=self.COLORS['btn_disabled'])
            self._skip_btn.config(bg=self.COLORS['btn_disabled'])
            self._reset_btn.config(bg=self.COLORS['btn_disabled'])
            self._update_all()

    def _reset(self):
        self.state = 'idle'
        if self._timer_id:
            self.root.after_cancel(self._timer_id)
            self._timer_id = None
        self._load_mode_time()
        self._reset_buttons()
        self._update_all()

    def _skip(self):
        self.state = 'idle'
        if self._timer_id:
            self.root.after_cancel(self._timer_id)
            self._timer_id = None
        self._advance_phase()
        self._reset_buttons()
        self._update_all()

    def _reset_buttons(self):
        self._start_btn.config(state='normal', bg=self._color(), text='开始')
        self._pause_btn.config(state='disabled', bg=self.COLORS['btn_disabled'])
        self._skip_btn.config(state='disabled', bg=self.COLORS['btn_disabled'])
        self._reset_btn.config(state='disabled', bg=self.COLORS['btn_disabled'])

    def _on_complete(self):
        self.state = 'idle'
        self._play_sound()
        self._flash_window()

        if self.mode == 'focus':
            self.pomodoro_count += 1
            self.today_count += 1
            msg = f'专注完成！已完成 {self.today_count} 个番茄 🎉'
            messagebox.showinfo('时间到！', msg)
        else:
            messagebox.showinfo('休息结束', '休息时间到，开始新的专注吧 💪')

        self._advance_phase()
        self._reset_buttons()
        self._save_settings()
        self._update_all()

    def _advance_phase(self):
        if self.mode == 'focus':
            if self.pomodoro_count % self.DEFAULTS['long_break_interval'] == 0:
                self.mode = 'long_break'
            else:
                self.mode = 'short_break'
        else:
            self.mode = 'focus'
        self._load_mode_time()
        self._refresh_button_colors()

    def _load_mode_time(self):
        mins = {
            'focus': self.DEFAULTS['focus'],
            'short_break': self.DEFAULTS['short_break'],
            'long_break': self.DEFAULTS['long_break'],
        }[self.mode]
        self.remaining = mins * 60
        self.total = mins * 60

    # ── 声音 / 闪烁 ──────────────────────────────────────────

    def _play_sound(self):
        if HAS_SOUND:
            for freq, dur in [(800, 200), (1000, 200), (1200, 300)]:
                winsound.Beep(freq, dur)

    def _flash_window(self):
        try:
            self.root.lift()
            self.root.attributes('-topmost', True)
            self.root.after(500, lambda: self.root.attributes('-topmost', False))
        except Exception:
            pass

    # ── 设置对话框 ────────────────────────────────────────────

    def _open_settings(self):
        d = tk.Toplevel(self.root)
        d.title('设置')
        d.geometry('350x300')
        d.resizable(False, False)
        d.configure(bg=self.COLORS['bg'])
        d.transient(self.root)
        d.grab_set()
        d.focus_set()
        d.bind('<Escape>', lambda e: d.destroy())

        cx = self.root.winfo_x() + (self.root.winfo_width() - 350) // 2
        cy = self.root.winfo_y() + (self.root.winfo_height() - 300) // 2
        d.geometry(f'+{cx}+{cy}')

        bg = self.COLORS['bg']
        tc = self.COLORS['text']

        tk.Label(d, text='⏱️  时间设置', font=('Microsoft YaHei', 14, 'bold'),
                 bg=bg, fg=tc).pack(pady=(15, 10))

        f = tk.Frame(d, bg=bg)
        f.pack(padx=30)
        fields = [
            ('focus_var',    '专注时间 (分钟)',   str(self.DEFAULTS['focus'])),
            ('short_var',    '短休息 (分钟)',     str(self.DEFAULTS['short_break'])),
            ('long_var',     '长休息 (分钟)',     str(self.DEFAULTS['long_break'])),
            ('interval_var', '长休息间隔 (轮次)', str(self.DEFAULTS['long_break_interval'])),
        ]
        vars_ = {}
        for i, (key, label, val) in enumerate(fields):
            tk.Label(f, text=label, font=('Microsoft YaHei', 10),
                     bg=bg, fg=tc).grid(row=i, column=0, sticky='w', pady=4)
            v = tk.StringVar(value=val)
            vars_[key] = v
            tk.Spinbox(f, from_=1, to=120, textvariable=v,
                       width=10, font=('Microsoft YaHei', 10)).grid(
                row=i, column=1, padx=(10, 0), pady=4)
        # 区间 spinbox 范围不同
        tk.Spinbox(f, from_=2, to=10, textvariable=vars_['interval_var'],
                   width=10, font=('Microsoft YaHei', 10)).grid(
            row=3, column=1, padx=(10, 0), pady=4)

        tk.Label(f, text='每完成 N 个番茄后长休息',
                 font=('Microsoft YaHei', 8), bg=bg,
                 fg=self.COLORS['text_light']).grid(
            row=4, column=0, columnspan=2, pady=(0, 8))

        def save():
            try:
                vals = {k: int(v.get()) for k, v in vars_.items()}
                if any(x <= 0 for x in vals.values()) or vals['interval_var'] < 2:
                    raise ValueError
                self.DEFAULTS['focus'] = vals['focus_var']
                self.DEFAULTS['short_break'] = vals['short_var']
                self.DEFAULTS['long_break'] = vals['long_var']
                self.DEFAULTS['long_break_interval'] = vals['interval_var']
                if self.state == 'idle':
                    self._load_mode_time()
                    self._refresh_button_colors()
                    self._update_all()
                self._save_settings()
                d.destroy()
            except ValueError:
                messagebox.showerror('错误', '请填写有效的正整数')

        bf = tk.Frame(d, bg=bg)
        bf.pack(pady=12)
        tk.Button(bf, text='保存', command=save,
                  font=('Microsoft YaHei', 10, 'bold'),
                  bg=self._color(), fg='white', relief='flat', bd=0,
                  padx=20, pady=4, cursor='hand2').pack(side='left', padx=5)
        tk.Button(bf, text='取消', command=d.destroy,
                  font=('Microsoft YaHei', 10),
                  bg=self.COLORS['btn_disabled'], fg='white',
                  relief='flat', bd=0, padx=20, pady=4,
                  cursor='hand2').pack(side='left', padx=5)

    # ── 持久化 ────────────────────────────────────────────────

    def _load_settings(self):
        self._task_text = ''
        try:
            if not os.path.exists(self._settings_path):
                self._load_mode_time()
                return
            with open(self._settings_path, 'r', encoding='utf-8') as f:
                s = json.load(f)
            self.DEFAULTS['focus'] = s.get('focus_minutes', 25)
            self.DEFAULTS['short_break'] = s.get('short_break_minutes', 5)
            self.DEFAULTS['long_break'] = s.get('long_break_minutes', 15)
            self.DEFAULTS['long_break_interval'] = s.get('long_break_interval', 4)
            today = date.today().isoformat()
            if s.get('saved_date') == today:
                self.today_count = s.get('today_count', 0)
            else:
                self.today_count = 0
            self._task_text = s.get('task', '')
        except Exception:
            pass
        self._load_mode_time()

    def _save_settings(self):
        try:
            with open(self._settings_path, 'w', encoding='utf-8') as f:
                json.dump({
                    'focus_minutes': self.DEFAULTS['focus'],
                    'short_break_minutes': self.DEFAULTS['short_break'],
                    'long_break_minutes': self.DEFAULTS['long_break'],
                    'long_break_interval': self.DEFAULTS['long_break_interval'],
                    'today_count': self.today_count,
                    'task': self._task_entry.get().strip(),
                    'saved_date': date.today().isoformat(),
                }, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _on_close(self):
        self._save_settings()
        self.root.destroy()

    # ── 入口 ─────────────────────────────────────────────────

    def run(self):
        self.root.mainloop()


if __name__ == '__main__':
    PomodoroApp().run()
