import pandas as pd
from solverClass import game

df = pd.read_csv('sudoku-3m.csv')

toAttempt = 100
solvedTotal = 0

print(df.shape)
solver = None
for i in range(toAttempt):
    row = df.iloc[i]
    puzzle_str = str(row['puzzle']).strip()

    try:
        solver = game(gridStr=puzzle_str, verbose_steps=False)
        solved = solver.runSolverAuto(max_steps=10)
        puzzle_object_str = ''.join('.' if cell == 0 else str(cell) for row in solver.valueGrid for cell in row)
        actSolution = str(row['solution']).strip()

        if solved and puzzle_object_str == actSolution:
            print(f"{i} - SOLVED!")
            solvedTotal += 1
        else:
            print(f"{i} - failed to solve")
    except Exception as exc:
        print(f"{i} - failed to solve ({exc})")
    finally:
        if 'solver' in locals() and solver is not None:
            del solver


print(f"Solved {solvedTotal} puzzles out of {toAttempt}")


