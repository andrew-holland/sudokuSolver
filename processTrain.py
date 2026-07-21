import pandas as pd
from solverClass import game

df = pd.read_csv('sudoku-3m.csv')

toAttempt = 100
solvedTotal = 0

print(df.shape)
for i in range(toAttempt):
    row = df.iloc[i]
    puzzle_str = str(row['puzzle']).strip()
    puzzle_object = [
        [0 if char == '.' else int(char) for char in puzzle_str[row_index:row_index + 9]]
        for row_index in range(0, len(puzzle_str), 9)
    ]
    
    solver = game(grid=puzzle_object)
    #solver.printValueGrid()
    solver.runSolver()
    puzzle_object_str = ''.join('.' if cell == 0 else str(cell) for row in solver.valueGrid for cell in row)
    actSolution = str(row['solution']).strip()
    print(puzzle_str)
    print(puzzle_object_str)
    print(actSolution)
    if puzzle_object_str == actSolution:
        print(f"{i} - SOLVED!")
        solvedTotal += 1
    else:
        print(f"{i} - failed to solve")
    del solver


print(f"Solved {solvedTotal} puzzles out of {toAttempt}")


