import pandas as pd
from solverClass import game

df = pd.read_csv('sudoku-3m.csv')

toAttempt = 200
solvedTotal = 0

print(df.shape)
for i in range(toAttempt):
    row = df.iloc[i]
    puzzle_str = str(row['puzzle']).strip()
    
    solver = game(gridStr=puzzle_str)
    #solver.printValueGrid()
    solver.runSolverAuto()
    puzzle_object_str = ''.join('.' if cell == 0 else str(cell) for row in solver.valueGrid for cell in row)
    actSolution = str(row['solution']).strip()
    print(puzzle_object_str)
    if puzzle_object_str == actSolution:
        print(f"{i} - SOLVED!")
        solvedTotal += 1
    else:
        print(f"{i} - failed to solve")
    del solver


print(f"Solved {solvedTotal} puzzles out of {toAttempt}")


