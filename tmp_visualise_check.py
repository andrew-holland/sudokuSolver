import tkinter as tk
import visualise

root = tk.Tk()
root.withdraw()
app = visualise.Visualiser(gridStr='..7.....34...6..12.....37..1.8.57.......8..6......21...........6...459....9....87')
app.update_idletasks()
app.new_game()
app.update_idletasks()
print('new_game_ok')
app.after(1000, lambda: (app.destroy(), root.destroy()))
app.mainloop()
