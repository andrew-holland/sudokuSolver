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

        # Frames
        left = tk.Frame(self)
        right = tk.Frame(self)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        right.pack(side=tk.RIGHT, fill=tk.BOTH)

        # Grid canvas
        self.grid_frame = tk.Frame(left)
        self.grid_frame.pack(padx=10, pady=10)

        self.cells = [[None for _ in range(9)] for _ in range(9)]
        for r in range(9):
            for c in range(9):
                lbl = tk.Label(self.grid_frame, text='', width=4, height=2, borderwidth=1, relief='solid', font=('Helvetica', 16))
                lbl.grid(row=r, column=c, padx=(0 if c % 3 else 2), pady=(0 if r % 3 else 2))
                self.cells[r][c] = lbl

        # Controls
        ctrl = tk.Frame(left)
        ctrl.pack(fill=tk.X, padx=10)
        tk.Button(ctrl, text='New Game', command=self.new_game).pack(side=tk.LEFT)
        tk.Button(ctrl, text='Run Solver', command=self.run_solver).pack(side=tk.LEFT)
        tk.Button(ctrl, text='Step Update', command=self.update_grid).pack(side=tk.LEFT)

        # Log
        tk.Label(right, text='Solver Log').pack()
        self.log = scrolledtext.ScrolledText(right, width=50, height=35, state='disabled')
        self.log.pack(padx=10, pady=10)

        # Polling
        self.after(100, self.poll_stdout)
        self.after(500, self.update_grid)

    def new_game(self):
        if game is None:
            self.log_write('solverClass.Game not available')
            return
        try:
            self.game = game(gridStr=self.gridStr)
            self.update_grid()
            self.log_write('New game created')
            self.log_write(self.cells[0][0])
        except Exception as e:
            self.log_write(f'Error creating game: {e}')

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
        self.log_write('Solver started')

    def poll_stdout(self):
        try:
            while True:
                msg = self.stdout_q.get_nowait()
                self.log_write(msg)
        except queue.Empty:
            pass
        self.after(100, self.poll_stdout)

    def log_write(self, msg):
        self.log.configure(state='normal')
        self.log.insert(tk.END, str(msg))
        if not str(msg).endswith('\n'):
            self.log.insert(tk.END, '\n')
        self.log.see(tk.END)
        self.log.configure(state='disabled')

    def update_grid(self):
        if not self.game:
            return
        # Try to read grid from common attribute names
        grid = None
        for name in ('valueGrid', 'board', 'cells'):
            if hasattr(self.game, name):
                grid = getattr(self.game, name)
                break
        if grid is None:
            return
        # Expect grid to be 9x9-like
        try:
            for r in range(9):
                for c in range(9):
                    val = grid[r][c]
                    txt = str(val) if val not in (0, None, '') else ''
                    self.cells[r][c]['text'] = txt
        except Exception:
            pass


if __name__ == '__main__':
    puzzleStr = '471...8............2.1.9.4....5..698....8..7......2...7...9....6.8.7..51..4...3..'
    app = Visualiser(gridStr=puzzleStr)
    app.mainloop()
