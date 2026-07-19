example = [
    [0, 0, 6, 0, 0, 0, 5, 0, 8],
    [1, 0, 2, 3, 8, 0, 0, 0, 4],
    [0, 0, 0, 2, 0, 0, 1, 9, 0],
    [0, 0, 0, 0, 6, 3, 0, 4, 5],
    [0, 6, 3, 4, 0, 5, 8, 7, 0],
    [5, 4, 0, 9, 2, 0, 0, 0, 0],
    [0, 8, 7, 0, 0, 4, 0, 0, 0],
    [2, 0, 0, 0, 9, 8, 4, 0, 7],
    [4, 0, 9, 0, 0, 0, 3, 0, 0]
]

example2 = [
    [0, 8, 0, 6, 0, 0, 0, 1, 0],
    [0, 0, 0, 0, 0, 8, 2, 5, 6],
    [0, 0, 1, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 9, 0, 4, 6, 0, 3],
    [0, 0, 9, 0, 7, 0, 5, 0, 0],
    [4, 0, 7, 5, 0, 2, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 8, 0, 0],
    [7, 1, 3, 4, 0, 0, 0, 0, 0],
    [0, 5, 0, 0, 0, 9, 0, 3, 0]
]

class game:
    def __init__(self, grid):
        self.valueGrid = grid
        self.openValues = sum(1 for row in self.valueGrid for value in row if value == 0)
        # get grid shape
        self.infoGrid = [[{} for _ in range(9)] for _ in range(9)]
        
        print(f"There are {self.openValues} empty cells to be solved")

        for i in range(len(self.infoGrid)):
            for j in range(len(self.infoGrid[i])):
                self.infoGrid[i][j] = {
                    "row": i+1,
                    "col": j+1,
                    "box": (i // 3) * 3 + (j // 3) + 1,
                    "value": self.valueGrid[i][j],
                    "possible_values": []
                }

    def updatePossibleValues(self):
        for i in range(9):
            for j in range(9):
                if self.infoGrid[i][j]["value"] == 0:
                    row_values = {self.infoGrid[i][k]["value"] for k in range(9) if self.infoGrid[i][k]["value"] != 0}
                    col_values = {self.infoGrid[k][j]["value"] for k in range(9) if self.infoGrid[k][j]["value"] != 0}
                    box_values = {self.infoGrid[(i // 3) * 3 + k // 3][(j // 3) * 3 + k % 3]["value"] for k in range(9) if self.infoGrid[(i // 3) * 3 + k // 3][(j // 3) * 3 + k % 3]["value"] != 0}
                    possible_values = {1, 2, 3, 4, 5, 6, 7, 8, 9} - row_values - col_values - box_values
                    self.infoGrid[i][j]["possible_values"] = list(possible_values)
                else:
                    self.infoGrid[i][j]["possible_values"] = []

    def enterValue(self, value, row, col):
        # enters value to grid and cell to put it
        self.valueGrid[row-1][col-1] = value
        self.infoGrid[row-1][col-1]["value"] = value
        self.infoGrid[row-1][col-1]["possible_values"] = []
        self.openValues = sum(1 for row in self.valueGrid for value in row if value == 0)

    def printValueGrid(self):
        # Print the grid in a readable 9x9 format
        for i, row in enumerate(self.valueGrid):
            if i % 3 == 0 and i != 0:
                print('-' * 21)
            row_str = []
            for j, val in enumerate(row):
                display = str(val) if val != 0 else '.'
                row_str.append(display)
                if j % 3 == 2 and j != 8:
                    row_str.append('|')
            print(' '.join(row_str))

    def runSolver(self):
        while self.openValues > 0:
            loopUpdates = 0
            nakedSinglesUpdates = 1
            while nakedSinglesUpdates > 0:
                nakedSinglesUpdates = self.search_nakedSingles()
                loopUpdates += nakedSinglesUpdates
            hiddenSinglesUpdates = 1
            while hiddenSinglesUpdates > 0:
                hiddenSinglesUpdates = self.search_hiddenSingles()
                loopUpdates += hiddenSinglesUpdates
            print(loopUpdates, "updates made in this loop iteration")
            self.printValueGrid()
            if loopUpdates == 0:
                print("No further progress can be made with current strategies.")
                break
        print("Solver finished. Remaining empty cells:", self.openValues)
        self.printValueGrid()

    def search_nakedSingles(self):
        #check for any empty cells that have only one possible value, and fill them in
        singlesFound = []
        for i in range(len(self.infoGrid)):
            for j in range(len(self.infoGrid[i])):
                if self.infoGrid[i][j]["value"] == 0:
                    # Determine possible values for this cell
                    # get list of unique values in row
                    row_values = {self.infoGrid[i][k]["value"] for k in range(9) if self.infoGrid[i][k]["value"] != 0}
                    # get list of unique values in column
                    col_values = {self.infoGrid[k][j]["value"] for k in range(9) if self.infoGrid[k][j]["value"] != 0}
                    # get list of unique values in box
                    box_values = {self.infoGrid[(i // 3) * 3 + k // 3][(j // 3) * 3 + k % 3]["value"] for k in range(9) if self.infoGrid[(i // 3) * 3 + k // 3][(j // 3) * 3 + k % 3]["value"] != 0}
                    # determine possible values
                    possible_values = {1, 2, 3, 4, 5, 6, 7, 8, 9} - row_values - col_values - box_values
                    self.infoGrid[i][j]["possible_values"] = list(possible_values)
                    if len(possible_values) == 1:
                        print(f"Naked single found at row {i+1}, col {j+1}: {list(possible_values)[0]}")
                        self.enterValue(list(possible_values)[0], i+1, j+1)
                        singlesFound.append((list(possible_values)[0], i+1, j+1))
                else:
                    continue
        # print(len(singlesFound), "naked singles found and filled in")
        return(len(singlesFound))
    
    def search_hiddenSingles(self):
        # update possible values for all empty cells first
        self.updatePossibleValues()
        hidden_singles_found = []

        # check rows
        for i in range(9):
            candidates = []
            for digit in range(1, 10):
                candidates = [j for j in range(9) if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]]
            if len(candidates) == 1:
                print(f"Row {i+1}, Digit {digit}: {candidates}")
                self.enterValue(digit, i+1, candidates[0]+1)
                hidden_singles_found.append((digit, i+1, candidates[0]+1))

        # check columns
        for j in range(9):
            candidates = []
            for digit in range(1, 10):
                candidates = [i for i in range(9) if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]]
            if len(candidates) == 1:
                print(f"Column {j+1}, Digit {digit}: {candidates}")
                self.enterValue(digit, candidates[0]+1, j+1)
                hidden_singles_found.append((digit, candidates[0]+1, j+1))

        # check boxes
        for box_row in range(3):
            for box_col in range(3):
                start_i = box_row * 3
                start_j = box_col * 3
                for digit in range(1, 10):
                    candidates = []
                    for di in range(3):
                        for dj in range(3):
                            i = start_i + di
                            j = start_j + dj
                            if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]:
                                candidates.append((i, j))
                    if len(candidates) == 1:
                        print(f"Box {box_row*3 + box_col + 1}, Digit {digit}: {candidates[0]}")
                        self.enterValue(digit, candidates[0][0]+1, candidates[0][1]+1)
                        hidden_singles_found.append((digit, candidates[0][0]+1, candidates[0][1]+1))
                        

        # print(len(hidden_singles_found), "hidden singles found and filled in")
        return len(hidden_singles_found)

    def search_nakedPairs(self):
        # check for any pairs of empty cells in a row that each have only two possible values, and that match
        # and eliminate those values from each other cell in that row's possible values cells in that area
        pass

    def search_hiddenPairs(self):
        #check for any pairs of empty cells in a row, column, or box that have the same two possible values, and eliminate those values from other cells in that area
        pass



# game1 = game(grid=example)
game2 = game(grid=example2)

    
# game1.printValueGrid()
game2.runSolver()



#get waveform functions, list of numbers that empty cells can take
#for each empty cell, look at the row, column, and 3x3 box to determine which numbers are already present
#then create a list of numbers from 1-9 that are not present in those areas, which will be the possible values for that empty cell
#this informs the first check of the algorithm, which is to see if any empty cells have only one possible value
#and if so, fill that cell with that value and reassess until this offers no further progress

