import threading
import sys
import queue
import tkinter as tk
from tkinter import scrolledtext
import pandas as pd

try:
    from solverClass import game
except Exception:
    game = None


class StdoutRedirector:
    def __init__(self, q):
        self.q = q

    def write(self, msg):
        if msg and not msg.isspace():
            self.q.put(msg)

    def flush(self):
        pass


class Visualiser(tk.Tk):
    def __init__(self, gridStr):
        super().__init__()
        self.title('Sudoku Solver Visualiser')
        self.geometry('900x600')

        self.gridStr = gridStr

        self.game = None
        self.stdout_q = queue.Queue()
        self.default_bg = 'white'
        self.green_bg = '#c8ffc8'
        self.amber_bg = '#ffe8b3'
        self.blue_bg = '#d9f0ff'
        self.last_grid = None
        self.last_possibles = None
        self.last_value_changed_cells = []
        self.last_candidate_changed_cells = []
        self.show_possibles = False
        self._solver_thread_running = False
        self._busy_working = False
        self._main_thread = threading.current_thread()

        # Frames
        left = tk.Frame(self)
        right = tk.Frame(self)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        right.pack(side=tk.RIGHT, fill=tk.BOTH)

        # Grid canvas
        self.grid_frame = tk.Frame(left, bg='black', bd=3, relief='solid')
        self.grid_frame.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)
        self.grid_frame.pack_propagate(False)

        self.cells = [[None for _ in range(9)] for _ in range(9)]
        for r in range(9):
            for c in range(9):
                lbl = tk.Label(
                    self.grid_frame,
                    text='',
                    borderwidth=0,
                    relief='flat',
                    font=('Helvetica', 16),
                    bg=self.default_bg,
                    justify='center',
                    anchor='center',
                )
                lbl.grid(row=2 * r, column=2 * c, sticky='nsew')
                self.cells[r][c] = lbl

        # Make all cell rows and columns equal-sized so boxes remain square
        for grid_index in range(17):
            if grid_index % 2 == 0:
                self.grid_frame.rowconfigure(grid_index, weight=1)
                self.grid_frame.columnconfigure(grid_index, weight=1)
            else:
                self.grid_frame.rowconfigure(grid_index, weight=0, minsize=2)
                self.grid_frame.columnconfigure(grid_index, weight=0, minsize=2)

        # Add thin 9x9 grid separators
        for sep_col in range(1, 17, 2):
            separator = tk.Frame(self.grid_frame, bg='#999999', width=1)
            separator.grid(row=0, column=sep_col, rowspan=17, sticky='ns')

        for sep_row in range(1, 17, 2):
            separator = tk.Frame(self.grid_frame, bg='#999999', height=1)
            separator.grid(row=sep_row, column=0, columnspan=17, sticky='ew')

        # Add thicker 3x3 box separators
        for sep_col in (5, 11):
            separator = tk.Frame(self.grid_frame, bg='black', width=3)
            separator.grid(row=0, column=sep_col, rowspan=17, sticky='ns')

        for sep_row in (5, 11):
            separator = tk.Frame(self.grid_frame, bg='black', height=3)
            separator.grid(row=sep_row, column=0, columnspan=17, sticky='ew')

        # Controls
        ctrl = tk.Frame(left)
        ctrl.pack(fill=tk.X, padx=10)
        tk.Button(ctrl, text='New Game', command=self.new_game).pack(side=tk.LEFT)
        # tk.Button(ctrl, text='Run Solver', command=self.run_solver).pack(side=tk.LEFT)
        tk.Button(ctrl, text='Step Update', command=self.update_grid).pack(side=tk.LEFT)
        tk.Button(ctrl, text='Toggle Possibles', command=self.toggle_possibles).pack(side=tk.LEFT)
        tk.Button(ctrl, text='Print Str', command=self.printStr).pack(side=tk.LEFT)

        legend = tk.Frame(left)
        legend.pack(fill=tk.X, padx=10, pady=(4, 8))

        self._add_legend_item(legend, self.green_bg, 'New value this step')
        self._add_legend_item(legend, self.amber_bg, 'Previous value change')
        self._add_legend_item(legend, self.blue_bg, 'Candidate change this step')

        # Log
        tk.Label(right, text='Solver Log').pack()
        self.log = scrolledtext.ScrolledText(right, width=50, height=35, state='disabled')
        self.log.pack(padx=10, pady=10)

        # Polling
        self.after(100, self.poll_stdout)

    def _reset_board_display(self):
        self.last_grid = None
        self.last_possibles = None
        self.last_value_changed_cells = []
        self.last_candidate_changed_cells = []
        self.show_possibles = False
        self._reset_cell_backgrounds()
        for r in range(9):
            for c in range(9):
                self.cells[r][c]['text'] = ''
                self.cells[r][c]['font'] = ('Helvetica', 16)
                self.cells[r][c]['bg'] = self.default_bg

    def new_game(self):
        if game is None:
            self.log_write('solverClass.Game not available')
            return
        if self._busy_working:
            return

        self._busy_working = True
        self._reset_board_display()
        self.game = None
        self.log_write('Creating new game...')

        self._set_placeholder_board()

        def worker():
            try:
                created_game = game(gridStr=self.gridStr, aligned_pair_mode='auto')
            except Exception as e:
                self.after(0, lambda: self._finish_new_game_error(e))
            else:
                self.after(0, lambda: self._finish_new_game(created_game))

        threading.Thread(target=worker, daemon=True).start()

    def _set_placeholder_board(self):
        self.game = type('PlaceholderGame', (), {
            'valueGrid': [[0 for _ in range(9)] for _ in range(9)],
            'infoGrid': None,
            'openValues': 81,
        })()
        self.refresh_grid()

    def _finish_new_game(self, created_game):
        self._busy_working = False
        self.game = created_game
        self.refresh_grid()
        self.log_write('New game created')

    def _finish_new_game_error(self, exc):
        self._busy_working = False
        self.game = None
        self.log_write(f'Error creating game: {exc}')

    def run_solver(self):
        if self.game is None:
            self.log_write('No game loaded')
            return

        def target():
            old_stdout = sys.stdout
            sys.stdout = StdoutRedirector(self.stdout_q)
            try:
                # Prefer runSolver name; try lower/upper variations
                if hasattr(self.game, 'solverStep'):
                    self.game.solverStep()
                else:
                    self.log_write('No solverStep method on Game')
            except Exception as e:
                self.stdout_q.put(f'Exception in solver thread: {e}\n')
            finally:
                sys.stdout = old_stdout

        t = threading.Thread(target=target, daemon=True)
        t.start()

    def toggle_possibles(self):
        self.show_possibles = not self.show_possibles
        self.refresh_grid()


    def printStr(self):
        msg = self.game.getStr(with_dots=False) if self.game else 'No game loaded'
        self.log_write(msg)

    def poll_stdout(self):
        try:
            while True:
                msg = self.stdout_q.get_nowait()
                self.log_write(msg)
        except queue.Empty:
            pass
        self.after(100, self.poll_stdout)

    def log_write(self, msg):
        if threading.current_thread() is not self._main_thread:
            self.after(0, lambda: self.log_write(msg))
            return

        self.log.configure(state='normal')
        self.log.insert(tk.END, str(msg))
        if not str(msg).endswith('\n'):
            self.log.insert(tk.END, '\n')
        self.log.see(tk.END)
        self.log.configure(state='disabled')

    def _clear_old_highlights(self):
        for r, c in self.last_value_changed_cells:
            cell = self.cells[r][c]
            if cell['bg'] == self.green_bg:
                cell['bg'] = self.amber_bg
        for r, c in self.last_candidate_changed_cells:
            cell = self.cells[r][c]
            if cell['bg'] == self.blue_bg:
                cell['bg'] = self.default_bg

    def _reset_cell_backgrounds(self):
        for r in range(9):
            for c in range(9):
                self.cells[r][c]['bg'] = self.default_bg

    def _format_possible_text(self, possibles):
        if not possibles:
            return ''
        text = ''
        for n in range(1, 10):
            text += str(n) if n in possibles else ' '
            if n % 3 == 0 and n != 9:
                text += '\n'
        return text

    def _add_legend_item(self, parent, color, label):
        item = tk.Frame(parent)
        item.pack(side=tk.LEFT, padx=(0, 12))

        swatch = tk.Label(item, bg=color, width=2, height=1, relief='solid', bd=1)
        swatch.pack(side=tk.LEFT, padx=(0, 4))

        tk.Label(item, text=label, font=('Helvetica', 9)).pack(side=tk.LEFT)

    def _render_cell(self, r, c, txt, possibles=None):
        cell = self.cells[r][c]
        if txt:
            cell['text'] = txt
            cell['font'] = ('Helvetica', 16)
        else:
            cell['text'] = self._format_possible_text(possibles or set())
            cell['font'] = ('Helvetica', 9)

    def refresh_grid(self):
        if not self.game:
            return
        grid = None
        for name in ('valueGrid', 'board', 'cells'):
            if hasattr(self.game, name):
                grid = getattr(self.game, name)
                break
        if grid is None:
            return

        try:
            self._clear_old_highlights()
            new_value_changed = []
            new_candidate_changed = []
            info_grid = getattr(self.game, 'infoGrid', None)
            current_possibles = [[tuple() for _ in range(9)] for _ in range(9)]
            for r in range(9):
                for c in range(9):
                    val = grid[r][c]
                    txt = str(val) if val not in (0, None, '') else ''
                    possibles = None
                    if info_grid is not None and not txt:
                        try:
                            possibles = info_grid[r][c].get('possible_values', [])
                        except Exception:
                            possibles = []
                    current_possibles[r][c] = tuple(sorted(possibles or []))

                    value_changed = self.last_grid is not None and txt != self.last_grid[r][c]
                    possibles_changed = (
                        self.show_possibles
                        and self.last_possibles is not None
                        and not txt
                        and current_possibles[r][c] != self.last_possibles[r][c]
                    )

                    if value_changed:
                        self._render_cell(r, c, txt)
                        self.cells[r][c]['bg'] = self.green_bg
                        new_value_changed.append((r, c))
                    elif possibles_changed:
                        self._render_cell(r, c, txt)
                        if self.show_possibles and not txt:
                            self._render_cell(r, c, txt, possibles)
                        self.cells[r][c]['bg'] = self.blue_bg
                        new_candidate_changed.append((r, c))
                    else:
                        if not self.show_possibles:
                            possibles = None
                        self._render_cell(r, c, txt, possibles)
                        if self.cells[r][c]['bg'] not in (self.green_bg, self.amber_bg, self.blue_bg):
                            self.cells[r][c]['bg'] = self.default_bg

            self.last_grid = [[str(grid[r][c]) if grid[r][c] not in (0, None, '') else '' for c in range(9)] for r in range(9)]
            self.last_possibles = current_possibles
            self.last_value_changed_cells = new_value_changed
            self.last_candidate_changed_cells = new_candidate_changed
        except Exception:
            pass

    def _step_solver(self):
        if self.game is None:
            return
        old_stdout = sys.stdout
        sys.stdout = StdoutRedirector(self.stdout_q)
        try:
            if hasattr(self.game, 'solverStep'):
                self.game.solverStep()
            else:
                self.log_write('No solverStep method on Game')
        except Exception as e:
            try:
                self.stdout_q.put(f'Exception in solver step: {e}\n')
            except Exception:
                pass
        finally:
            try:
                sys.stdout = old_stdout
            except Exception:
                pass

    def update_grid(self):
        if not self.game:
            return
        if self._solver_thread_running:
            return

        self._solver_thread_running = True

        def worker():
            try:
                self._step_solver()
            finally:
                self._solver_thread_running = False
                self.after(0, self.refresh_grid)

        threading.Thread(target=worker, daemon=True).start()


if __name__ == '__main__':
    puzzleStr = '..7.....34...6..12.....37..1.8.57.......8..6......21...........6...459....9....87'
    app = Visualiser(gridStr=puzzleStr)
    app.mainloop()
