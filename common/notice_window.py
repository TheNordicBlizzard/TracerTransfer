"""Corner window for the startup notice; never takes keyboard focus."""
from contextlib import contextmanager
import os
import time
import tkinter as tk

from common.notice import Probe, SUCCESS_CLOSE_SECONDS, view

BACKGROUND, TEXT, MUTED = '#101416', '#edf2f1', '#a5b5b0'
TONES = {'connected': '#58d6aa', 'connecting': '#a5b5b0', 'paused': '#f2cc8f',
         'inactive': '#f2cc8f', 'failed': '#e5737a'}
WIDTH, MARGIN = 360, 16


def _window_pid(handle):
    import ctypes
    from ctypes import wintypes
    pid = wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
    return pid.value


@contextmanager
def keep_foreground(user32=None, owner=_window_pid):
    """Give the keyboard back if creating windows brought this process forward.

    Windows activates the first window a new process creates, even a hidden Tk one,
    so window styles alone cannot prevent it.
    """
    if user32 is None:
        if os.name != 'nt':
            yield
            return
        import ctypes
        user32 = ctypes.windll.user32
    previous = user32.GetForegroundWindow()
    try:
        yield
    finally:
        current = user32.GetForegroundWindow()
        if previous and current != previous and owner(current) == os.getpid():
            user32.SetForegroundWindow(previous)


def _work_area(window):
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        rect = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rect), 0):  # SPI_GETWORKAREA
            return rect.right, rect.bottom
    return window.winfo_screenwidth(), window.winfo_screenheight()


def _no_activate(window):
    if os.name != 'nt':
        return
    import ctypes
    user32 = ctypes.windll.user32
    handle = user32.GetParent(window.winfo_id()) or window.winfo_id()
    style = user32.GetWindowLongW(handle, -20)  # GWL_EXSTYLE
    user32.SetWindowLongW(handle, -20, style | 0x08000000 | 0x00000080)  # NOACTIVATE | TOOLWINDOW


class Notice:
    def __init__(self, root, probe_fn, *, audience, contact_fn, on_close, clock, uptime_fn):
        self.probe_fn, self.contact_fn, self.on_close = probe_fn, contact_fn, on_close
        self.audience, self.clock, self.uptime_fn = audience, clock, uptime_fn
        self.started = clock()
        self.current = self.close_at = self.timer = None
        self.closed = False
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.title('TracerTransfer')
        self.window.overrideredirect(True)
        self.window.configure(background=BACKGROUND, highlightthickness=1)
        self.bar = tk.Frame(self.window, width=5)
        self.bar.pack(side='left', fill='y')
        body = tk.Frame(self.window, background=BACKGROUND, padx=14, pady=12)
        body.pack(side='left', fill='both', expand=True)
        body.columnconfigure(0, weight=1)
        self.close_button = tk.Button(body, text='✕', command=self.close, relief='flat', borderwidth=0,
                                      background=BACKGROUND, foreground=MUTED, activebackground=BACKGROUND,
                                      activeforeground=TEXT, cursor='hand2', takefocus=False)
        self.close_button.grid(row=0, column=1, sticky='ne')
        self.title = tk.Label(body, background=BACKGROUND, foreground=TEXT, justify='left', anchor='w',
                              font=('Segoe UI', 11, 'bold'), wraplength=WIDTH - 80)
        self.title.grid(row=0, column=0, sticky='w')
        self.detail = tk.Label(body, background=BACKGROUND, foreground=MUTED, justify='left', anchor='w',
                               font=('Segoe UI', 10), wraplength=WIDTH - 50)
        self.detail.grid(row=1, column=0, columnspan=2, sticky='w', pady=(6, 0))
        self.tick()
        if not self.closed:
            self.window.update_idletasks()
            _no_activate(self.window)
            self.window.attributes('-topmost', True)
            self.window.deiconify()
            self._schedule()

    def _schedule(self):
        if not self.closed:
            self.timer = self.window.after(1000, self._poll)

    def _poll(self):
        self.tick()
        self._schedule()

    def tick(self):
        if self.closed:
            return
        now = self.clock()
        if self.close_at is not None:  # Success is latched: show it, then leave.
            if now >= self.close_at:
                self.close()
            return
        try:
            probe = self.probe_fn()
        except Exception:
            probe = Probe(connected=False)
        try:
            contact = self.contact_fn()
        except Exception:
            contact = ''
        current = view(probe, now - self.started, audience=self.audience, contact=contact,
                       uptime=self.uptime_fn() if self.uptime_fn else None)
        if current.auto_close:
            self.close_at = now + SUCCESS_CLOSE_SECONDS
        if current != self.current:
            self.current = current
            self.title.configure(text=current.title)
            self.detail.configure(text=current.detail)
            self.bar.configure(background=TONES[current.kind])
            self.window.configure(highlightbackground=TONES[current.kind], highlightcolor=TONES[current.kind])
            self._place()

    def _place(self):
        self.window.update_idletasks()
        height = self.window.winfo_reqheight()
        right, bottom = _work_area(self.window)
        self.window.geometry(f'{WIDTH}x{height}+{right - WIDTH - MARGIN}+{bottom - height - MARGIN}')

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            if self.timer is not None:
                self.window.after_cancel(self.timer)
            self.window.destroy()
        except tk.TclError:
            pass  # The application is already shutting down.
        if self.on_close:
            self.on_close()


def show_notice(root, probe_fn, *, audience, contact_fn=lambda: '', on_close=None,
                clock=time.monotonic, uptime_fn=None):
    with keep_foreground():
        return Notice(root, probe_fn, audience=audience, contact_fn=contact_fn, on_close=on_close,
                      clock=clock, uptime_fn=uptime_fn)
