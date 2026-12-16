"""Question shown when a filename that was already sent is read again.

Lives on the Tk thread. It shows above other windows even with the client in the
tray, one file at a time, and never takes the keyboard from the tracer software.
"""
from datetime import datetime
import time
import tkinter as tk

from common.notice_window import BACKGROUND, MUTED, TEXT, keep_foreground

REMIND_SECONDS = 300
ACCENT, WARNING = '#58d6aa', '#f1c774'


def describe(item):
    when = ''
    if item.get('previous_at'):
        when = datetime.fromtimestamp(item['previous_at']).strftime(' em %d/%m/%Y às %H:%M')
    previous = (f'Este arquivo já foi lido{when} e entregue ao laboratório.' if item['delivered']
                else f'Este arquivo já foi lido{when} e está a caminho do laboratório.')
    return {'title': f'Substituir {item["name"]}?',
            'detail': previous + ' Agora há uma leitura nova, diferente da anterior.',
            'warning': 'Se o laboratório já começou a produzir o pedido, avise antes de substituir: '
                       'a leitura nova não interrompe a produção.'}


class ReplaceWindow:
    def __init__(self, root, item, on_answer, on_postpone):
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.title('TracerTransfer: arquivo repetido')
        self.window.configure(background=BACKGROUND, highlightthickness=1, highlightbackground=WARNING)
        self.window.resizable(False, False)
        self.window.protocol('WM_DELETE_WINDOW', on_postpone)
        self.texts = describe(item)
        body = tk.Frame(self.window, background=BACKGROUND, padx=24, pady=20)
        body.pack(fill='both', expand=True)
        for key, color, font, gap in (('title', TEXT, ('Segoe UI', 15, 'bold'), 0),
                                      ('detail', TEXT, ('Segoe UI', 11), 10),
                                      ('warning', WARNING, ('Segoe UI', 10), 10)):
            tk.Label(body, text=self.texts[key], background=BACKGROUND, foreground=color, font=font,
                     justify='left', anchor='w', wraplength=460).pack(fill='x', pady=(gap, 0))
        buttons = tk.Frame(body, background=BACKGROUND)
        buttons.pack(fill='x', pady=(18, 0))
        common = {'relief': 'flat', 'borderwidth': 0, 'padx': 16, 'pady': 8, 'cursor': 'hand2'}
        self.keep_button = tk.Button(buttons, text='Não, manter o já enviado', command=lambda: on_answer(False),
                                     background='#263330', foreground=TEXT, activebackground='#354943',
                                     activeforeground=TEXT, font=('Segoe UI', 10), **common)
        self.keep_button.pack(side='right')
        self.replace_button = tk.Button(buttons, text='Sim, substituir', command=lambda: on_answer(True),
                                        background=ACCENT, foreground='#101b17', activebackground='#85e8c4',
                                        activeforeground='#101b17', font=('Segoe UI', 10, 'bold'), **common)
        self.replace_button.pack(side='right', padx=(0, 10))
        tk.Label(body, text='Nada é enviado até você responder. Fechar esta janela adia a pergunta por 5 minutos.',
                 background=BACKGROUND, foreground=MUTED, font=('Segoe UI', 9), justify='left', anchor='w',
                 wraplength=460).pack(fill='x', pady=(14, 0))
        self.window.update_idletasks()
        width, height = self.window.winfo_reqwidth(), self.window.winfo_reqheight()
        x = (self.window.winfo_screenwidth() - width) // 2
        y = (self.window.winfo_screenheight() - height) // 3
        self.window.geometry(f'+{x}+{y}')
        self.window.attributes('-topmost', True)
        self.window.deiconify()

    def close(self):
        try:
            self.window.destroy()
        except tk.TclError:
            pass  # The application is already shutting down.


class ReplacePrompts:
    """Shows one pending question at a time; called by the UI refresh."""
    def __init__(self, root, agent, *, clock=time.monotonic):
        self.root, self.agent, self.clock = root, agent, clock
        self.current = self.window = None
        self.answered = set()
        self.remind_at = {}

    def update(self):
        items = {(i['path'], i['sha']): i for i in getattr(self.agent, 'confirmations', ())}
        self.answered &= set(items)  # The agent applied them.
        self.remind_at = {k: v for k, v in self.remind_at.items() if k in items}
        if self.current is not None:
            if self.current in items:
                return
            self.close()  # A newer reading replaced the question on screen.
        for key, item in items.items():
            if key not in self.answered and self.clock() >= self.remind_at.get(key, 0):
                self.current = key
                with keep_foreground():
                    self.window = ReplaceWindow(self.root, item, self._answer, self._postpone)
                return

    def _answer(self, replace):
        self.answered.add(self.current)
        self.agent.decide(*self.current, replace)
        self.close()

    def _postpone(self):
        self.remind_at[self.current] = self.clock() + REMIND_SECONDS
        self.close()

    def close(self):
        if self.window is not None:
            self.window.close()
        self.current = self.window = None
