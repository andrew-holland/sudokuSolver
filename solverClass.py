class game:
    def __init__(self, gridStr):
        self.valueGridStr = gridStr
        self.valueGrid = [
            [0 if char == '.' else int(char) for char in self.valueGridStr[row_index:row_index + 9]]
            for row_index in range(0, len(self.valueGridStr), 9)
        ]
        self.openValues = sum(1 for row in self.valueGrid for value in row if value == 0)
        # get grid shape
        self.infoGrid = [[{} for _ in range(9)] for _ in range(9)]
        self.enteredValues = 0
        self.updateCount = 0
        # print(f"There are {self.openValues} empty cells to be solved")

        for i in range(len(self.infoGrid)):
            for j in range(len(self.infoGrid[i])):
                self.infoGrid[i][j] = {
                    "row": i+1,
                    "col": j+1,
                    "box": (i // 3) * 3 + (j // 3) + 1,
                    "value": self.valueGrid[i][j],
                    "possible_values": []
                }
        self.updatePossibleValues()

    def updatePossibleValues(self):
        repeatLoop = True
        totalPossibles = sum(len(self.infoGrid[i][j]["possible_values"]) for i in range(9) for j in range(9))
        self.updateCount += 1
        while repeatLoop:
                
            #first rule out clearly impossible values based on whats already in rows/columns and boxes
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

            #then rule out values using naked pairs method
            #create pairs dictionary, searching cell by cell for value != 0 and len(possible_values) == 2, then add to dictionary with key as tuple of possible values and value as list of cell coordinates
            pairsDict = {}
            for i in range(9):
                for j in range(9):
                    if self.infoGrid[i][j]["value"] == 0 and len(self.infoGrid[i][j]["possible_values"]) == 2:
                        key = tuple(sorted(self.infoGrid[i][j]["possible_values"]))
                        if key not in pairsDict:
                            pairsDict[key] = []
                        pairsDict[key].append((i, j))

            #now for each pair in pairsDict, if the length of the value list is 2, then we have a naked pair, and we can eliminate those values from other cells in that row, column, or box
            for pair, cells in pairsDict.items():
                if len(cells) == 2:
                    (i1, j1), (i2, j2) = cells
                    same_row = i1 == i2
                    same_col = j1 == j2
                    same_box = self.infoGrid[i1][j1]["box"] == self.infoGrid[i2][j2]["box"]
                    if not (same_row or same_col or same_box):
                        continue
                    # print(f"Naked pair found: {pair} in cells {cells}")
                    # eliminate those values only from the shared house
                    for i in range(9):
                        for j in range(9):
                            if (i, j) not in cells and self.infoGrid[i][j]["value"] == 0:
                                in_same_house = False
                                if same_row and i == i1:
                                    in_same_house = True
                                elif same_col and j == j1:
                                    in_same_house = True
                                elif same_box and self.infoGrid[i][j]["box"] == self.infoGrid[i1][j1]["box"]:
                                    in_same_house = True
                                if in_same_house:
                                    for value in pair:
                                        if value in self.infoGrid[i][j]["possible_values"]:
                                            # print(f"Eliminating {value} from cell ({i+1}, {j+1})")
                                            self.infoGrid[i][j]["possible_values"].remove(value)

            #then use hidden pairs method
            hidden_pairs_updates = self.search_hiddenPairs()
            # if hidden_pairs_updates > 0:
                # print(f"Hidden pair reductions applied: {hidden_pairs_updates}")

            #get the new sum of totalValues
            totalPossiblesNew = sum(len(self.infoGrid[i][j]["possible_values"]) for i in range(9) for j in range(9))
            if totalPossiblesNew == totalPossibles:
                repeatLoop = False
            else:
                totalPossibles = totalPossiblesNew
            
    def enterValue(self, value, row, col):
        # enters value to grid and cell to put it
        self.valueGrid[row-1][col-1] = value
        self.infoGrid[row-1][col-1]["value"] = value
        self.infoGrid[row-1][col-1]["possible_values"] = []
        self.openValues = sum(1 for row in self.valueGrid for value in row if value == 0)
        self.enteredValues += 1
        self.updatePossibleValues()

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

    def runSolverAuto(self):
        loopNo = 0
        while self.openValues > 0:
            # print(f"Loop iteration {loopNo+1}, {self.openValues} empty cells remaining")
            loopUpdates = 0
            nakedSinglesUpdates = 1
            while nakedSinglesUpdates > 0:
                nakedSinglesUpdates = self.search_nakedSingles()
                loopUpdates += nakedSinglesUpdates
            hiddenSinglesUpdates = 1
            while hiddenSinglesUpdates > 0:
                hiddenSinglesUpdates = self.search_hiddenSingles()
                loopUpdates += hiddenSinglesUpdates
            if loopUpdates == 0:
                break
            else:

                loopNo += 1

    def solverStep(self):
        #function to run searches, and identify a value to enter and enter
        #like runsolver auto but without while loops etc
        #first check for naked singles in your area
        allSingles = []
        nakedSingles = self.search_nakedSingles()
        hiddenSingles = self.search_hiddenSingles()
        print(nakedSingles)
        print(hiddenSingles)
        allSingles.extend(self.search_nakedSingles())
        allSingles.extend(self.search_hiddenSingles())
        print(allSingles)
        if len(allSingles) > 0:
            self.enterValue(value = allSingles[0][0], row = allSingles[0][1], col = allSingles[0][2])

    def search_nakedSingles(self):
        #check for any empty cells that have only one possible value, and fill them in
        singlesFound = []
        for i in range(len(self.infoGrid)):
            for j in range(len(self.infoGrid[i])):
                if self.infoGrid[i][j]["value"] == 0:
                    if len(self.infoGrid[i][j]["possible_values"]) == 1:
                        # print(f"Naked single found at row {i+1}, col {j+1}: {list(self.infoGrid[i][j]['possible_values'])[0]}")
                        singlesFound.append((list(self.infoGrid[i][j]['possible_values'])[0], i+1, j+1, 'naked single'))
                        #self.enterValue(list(self.infoGrid[i][j]['possible_values'])[0], i+1, j+1)
                else:
                    continue
        # print(len(singlesFound), "naked singles found and filled in")
        return(singlesFound)
    
    def search_hiddenSingles(self):
        hidden_singles_found = []

        # check rows
        for i in range(9):
            candidates = []
            for digit in range(1, 10):
                candidates = [j for j in range(9) if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]]
                if len(candidates) == 1:
                    # print(f"Hidden Single - Row {i+1}, Digit {digit}: {candidates}")
                    # self.enterValue(digit, i+1, candidates[0]+1)
                    hidden_singles_found.append((digit, i+1, candidates[0]+1, 'rows'))
                    break

        # check columns
        for j in range(9):
            candidates = []
            for digit in range(1, 10):
                candidates = [i for i in range(9) if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]]
                if len(candidates) == 1:
                    # print(f"Hidden Single - Column {j+1}, Digit {digit}: {candidates}")
                    # self.enterValue(digit, candidates[0]+1, j+1)
                    hidden_singles_found.append((digit, candidates[0]+1, j+1, 'cols'))
                    break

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
                            if (
                                self.infoGrid[i][j]["value"] == 0
                                and digit in self.infoGrid[i][j]["possible_values"]
                            ):
                                candidates.append((i, j))
                    if len(candidates) == 1:
                        # print(f"Hidden Single - Box {box_row*3 + box_col + 1}, Digit {digit}: {candidates[0]}")
                        # self.enterValue(digit, candidates[0][0]+1, candidates[0][1]+1)
                        hidden_singles_found.append((digit, candidates[0][0]+1, candidates[0][1]+1, 'box'))
                        break
        # print(len(hidden_singles_found), "hidden singles found and filled in")
        return hidden_singles_found

    def _find_hidden_pair_in_unit(self, unit_cells):
        # Look for a hidden pair inside one row/column/box:
        # two empty cells in the same unit that together contain exactly the same
        # two candidate digits, and those digits do not appear anywhere else in
        # that unit. Once found, trim the candidates in those two cells so they
        # only keep the pair digits.
        updates = 0
        for digit_a in range(1, 10):
            for digit_b in range(digit_a + 1, 10):
                # Collect the cells that can still take digit_a in this unit.
                cells_with_digit_a = {
                    (r, c)
                    for (r, c) in unit_cells
                    if self.infoGrid[r][c]["value"] == 0 and digit_a in self.infoGrid[r][c]["possible_values"]
                }
                # Collect the cells that can still take digit_b in this unit.
                cells_with_digit_b = {
                    (r, c)
                    for (r, c) in unit_cells
                    if self.infoGrid[r][c]["value"] == 0 and digit_b in self.infoGrid[r][c]["possible_values"]
                }

                # A hidden pair must appear in exactly two cells for each digit,
                # and both digits must be confined to the same two cells.
                if len(cells_with_digit_a) != 2 or len(cells_with_digit_b) != 2:
                    continue
                if cells_with_digit_a != cells_with_digit_b:
                    continue

                pair_cells = list(cells_with_digit_a)
                pair = (digit_a, digit_b)
                # print(f"Hidden pair found: {pair} in cells {pair_cells}")

                # Remove any extra candidates from the two paired cells so they
                # only keep the hidden pair digits.
                for (r, c) in pair_cells:
                    current_candidates = self.infoGrid[r][c]["possible_values"]
                    reduced_candidates = [value for value in current_candidates if value in pair]
                    if len(reduced_candidates) < len(current_candidates):
                        self.infoGrid[r][c]["possible_values"] = reduced_candidates
                        updates += 1
                        # print(f"Reducing cell ({r+1}, {c+1}) to hidden pair {pair}")

        return updates

    def search_hiddenPairs(self):
        # check for any pairs of empty cells in a row, column, or box that have the same two possible values,
        # and eliminate other candidates from those two cells so they become a naked pair
        total_updates = 0

        # rows
        for i in range(9):
            unit_cells = [(i, j) for j in range(9)]
            total_updates += self._find_hidden_pair_in_unit(unit_cells)

        # columns
        for j in range(9):
            unit_cells = [(i, j) for i in range(9)]
            total_updates += self._find_hidden_pair_in_unit(unit_cells)

        # boxes
        for box in range(9):
            box_row = (box // 3) * 3
            box_col = (box % 3) * 3
            unit_cells = [
                (box_row + r, box_col + c)
                for r in range(3)
                for c in range(3)
            ]
            total_updates += self._find_hidden_pair_in_unit(unit_cells)

        return total_updates


if __name__ == '__main__':
    import pandas as pd
    # df = pd.read_csv('sudoku-3m.csv')
    # row = df.iloc[123]
    # puzzleStr = str(row['puzzle']).strip()
    puzzleStr = '471...8............2.1.9.4....5..698....8..7......2...7...9....6.8.7..51..4...3..'
    print(puzzleStr)
    # game1 = game(grid=example)
    game2 = game(gridStr=puzzleStr)
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()
    game2.solverStep()
    game2.printValueGrid()

    # example2 = [
    #     [0, 8, 0, 6, 0, 0, 0, 1, 0],
    #     [0, 0, 0, 0, 0, 8, 2, 5, 6],
    #     [0, 0, 1, 0, 0, 0, 0, 0, 0],
    #     [0, 0, 0, 9, 0, 4, 6, 0, 3],
    #     [0, 0, 9, 0, 7, 0, 5, 0, 0],
    #     [4, 0, 7, 5, 0, 2, 0, 0, 0],
    #     [0, 0, 0, 0, 0, 0, 8, 0, 0],
    #     [7, 1, 3, 4, 0, 0, 0, 0, 0],
    #     [0, 5, 0, 0, 0, 9, 0, 3, 0]
    # ]


