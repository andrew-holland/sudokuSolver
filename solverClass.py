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
                        base_possible = {1, 2, 3, 4, 5, 6, 7, 8, 9} - row_values - col_values - box_values
                        # Preserve any earlier eliminations (e.g. from XY-chains) by
                        # intersecting existing possibles with the freshly computed
                        # base set. If existing is empty, treat it as unset and use
                        # the base_possible.
                        existing = set(self.infoGrid[i][j]["possible_values"])
                        if existing:
                            new_possible = existing & base_possible
                        else:
                            new_possible = base_possible
                        self.infoGrid[i][j]["possible_values"] = list(new_possible)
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

            # XY-chains are intentionally not run here; they are expensive and
            # should only be attempted when higher-priority techniques produce
            # no obvious next move (handled in `solverStep`).

            #get the new sum of totalValues
            totalPossiblesNew = sum(len(self.infoGrid[i][j]["possible_values"]) for i in range(9) for j in range(9))
            if totalPossiblesNew == totalPossibles:
                repeatLoop = False
            else:
                totalPossibles = totalPossiblesNew
        # After updating possibles, ensure no empty-cell has zero possibles (contradiction)
        for i in range(9):
            for j in range(9):
                if self.infoGrid[i][j]["value"] == 0 and len(self.infoGrid[i][j]["possible_values"]) == 0:
                    raise ValueError(f"Contradiction: cell ({i+1},{j+1}) has no possible values")
            
    def enterValue(self, value, row, col):
        # enters value to grid and cell to put it
        # Defensive check: ensure placing this value does not conflict with existing assignments
        conflicts = self._conflicts_for(value, row, col)
        if conflicts:
            raise ValueError(f"Attempt to place {value} at ({row},{col}) conflicts with existing values: {conflicts}")

        self.valueGrid[row-1][col-1] = value
        self.infoGrid[row-1][col-1]["value"] = value
        self.infoGrid[row-1][col-1]["possible_values"] = []
        self.openValues = sum(1 for row in self.valueGrid for value in row if value == 0)
        self.enteredValues += 1
        self.updatePossibleValues()
        # Sanity: ensure overall grid remains consistent after update
        if not self._is_consistent():
            raise ValueError(f"Inconsistent state after placing {value} at ({row},{col})")

    def _conflicts_for(self, value, row, col):
        """Return list of conflicting cell coordinates if placing value at (row,col) would violate row/col/box constraints."""
        conflicts = []
        r0 = row - 1
        c0 = col - 1
        # Row
        for j in range(9):
            if j != c0 and self.infoGrid[r0][j]["value"] == value:
                conflicts.append((r0+1, j+1))
        # Column
        for i in range(9):
            if i != r0 and self.infoGrid[i][c0]["value"] == value:
                conflicts.append((i+1, c0+1))
        # Box
        bi = (r0 // 3) * 3
        bj = (c0 // 3) * 3
        for di in range(3):
            for dj in range(3):
                i = bi + di
                j = bj + dj
                if (i != r0 or j != c0) and self.infoGrid[i][j]["value"] == value:
                    conflicts.append((i+1, j+1))
        return conflicts

    def _is_consistent(self):
        """Simple consistency check: no duplicate non-zero values in any row/col/box and grids match."""
        # Rows
        for i in range(9):
            seen = set()
            for j in range(9):
                v = self.infoGrid[i][j]["value"]
                if v != 0:
                    if v in seen:
                        return False
                    seen.add(v)
        # Columns
        for j in range(9):
            seen = set()
            for i in range(9):
                v = self.infoGrid[i][j]["value"]
                if v != 0:
                    if v in seen:
                        return False
                    seen.add(v)
        # Boxes
        for br in range(3):
            for bc in range(3):
                seen = set()
                for di in range(3):
                    for dj in range(3):
                        i = br*3 + di
                        j = bc*3 + dj
                        v = self.infoGrid[i][j]["value"]
                        if v != 0:
                            if v in seen:
                                return False
                            seen.add(v)
        # Cross-check with valueGrid
        for i in range(9):
            for j in range(9):
                if self.valueGrid[i][j] != self.infoGrid[i][j]["value"]:
                    return False
        return True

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

    def getStr(self):
        return ''.join(str(val) if val != 0 else '.' for row in self.valueGrid for val in row)

    def runSolverAuto(self):
        currentOpen = self.openValues
        while self.openValues > 0:
            # print(f"Loop iteration {loopNo+1}, {self.openValues} empty cells remaining")
            self.solverStep()
            if self.openValues == currentOpen:
                print("No further progress being made")
                break
            else:
                currentOpen = self.openValues

    def solverStep(self):
        #function to run searches, and identify a value to enter and enter
        #like runsolver auto but without while loops etc
        #first check for naked singles in your area
        # First try simple, obvious techniques: naked singles and hidden singles
        allSingles = []
        allSingles.extend(self.search_nakedSingles())
        allSingles.extend(self.search_hiddenSingles())
        if len(allSingles) > 0:
            self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
            return

        # If no singles, try pair-based reductions (naked/hidden pairs) by
        # recomputing possible values once — this can produce new singles.
        try:
            self.updatePossibleValues()
        except Exception:
            # propagate contradiction upwards
            raise

        # After applying pair reductions, check singles again
        allSingles = []
        allSingles.extend(self.search_nakedSingles())
        allSingles.extend(self.search_hiddenSingles())
        if len(allSingles) > 0:
            self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
            return

        try:
            while True:
                # First try simple techniques before advanced ones.
                allSingles = []
                allSingles.extend(self.search_nakedSingles())
                allSingles.extend(self.search_hiddenSingles())
                if len(allSingles) > 0:
                    self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
                    return

                try:
                    self.updatePossibleValues()
                except Exception:
                    raise

                allSingles = []
                allSingles.extend(self.search_nakedSingles())
                allSingles.extend(self.search_hiddenSingles())
                if len(allSingles) > 0:
                    self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
                    return

                # Colour traps are the first advanced reduction.
                try:
                    print('trying colour traps')
                    color_updates = self.search_colorTraps(debug=True)
                    print(color_updates)
                except Exception:
                    color_updates = 0

                if color_updates > 0:
                    try:
                        self.updatePossibleValues()
                    except Exception:
                        raise

                    allSingles = []
                    allSingles.extend(self.search_nakedSingles())
                    allSingles.extend(self.search_hiddenSingles())
                    if len(allSingles) > 0:
                        self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
                        return

                    continue

                # Locked candidates are the second advanced reduction.
                try:
                    print('trying locked candidates')
                    locked_updates = self.search_lockedCandidates(debug=True)
                    print(locked_updates)
                except Exception:
                    locked_updates = 0

                if locked_updates > 0:
                    try:
                        self.updatePossibleValues()
                    except Exception:
                        raise

                    allSingles = []
                    allSingles.extend(self.search_nakedSingles())
                    allSingles.extend(self.search_hiddenSingles())
                    if len(allSingles) > 0:
                        self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
                        return

                    continue

                # XY chains are the final advanced reduction.
                try:
                    print('trying xy chains')
                    xy_updates = self.search_xy_chains(debug=True, stop_on_first_elim=True)
                    print(xy_updates)
                except Exception:
                    xy_updates = 0

                if xy_updates > 0:
                    try:
                        self.updatePossibleValues()
                    except Exception:
                        raise

                    allSingles = []
                    allSingles.extend(self.search_nakedSingles())
                    allSingles.extend(self.search_hiddenSingles())
                    if len(allSingles) > 0:
                        self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
                        return

                    continue

                break
        except Exception:
            # be defensive: don't let unexpected errors stop the solver
            return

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

    def _get_peers(self, row, col):
        peers = {(row, j) for j in range(9) if j != col}
        peers |= {(i, col) for i in range(9) if i != row}
        start_row = (row // 3) * 3
        start_col = (col // 3) * 3
        peers |= {
            (start_row + dr, start_col + dc)
            for dr in range(3)
            for dc in range(3)
            if not (dr == 0 and dc == 0)
        }
        peers.discard((row, col))
        return peers

    def _eliminate_xy_chain_candidate(self, start, end, digit, debug=False):
        eliminated_cells = []
        start_values = set(self.infoGrid[start[0]][start[1]]["possible_values"])
        end_values = set(self.infoGrid[end[0]][end[1]]["possible_values"])
        # Both endpoints must contain the target digit for a valid XY-chain elimination.
        if digit not in start_values or digit not in end_values:
            if debug:
                print(f"skip elimination for target {digit} because endpoint does not contain {digit}")
            return []

        peers_start = self._get_peers(*start)
        peers_end = self._get_peers(*end)
        common_peers = peers_start & peers_end
        for (i, j) in common_peers:
            # Defensive check: ensure this cell is indeed a peer of both endpoints
            if (i, j) not in peers_start or (i, j) not in peers_end:
                if debug:
                    print(f"skip non-common cell r{i+1}c{j+1} for elimination of {digit}")
                continue
            if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]:
                if len(self.infoGrid[i][j]["possible_values"]) == 1:
                    raise ValueError(f"XY-chain elimination would empty cell ({i+1},{j+1})")
                # Extra sanity: ensure the cell actually shares a row/col/box with both endpoints
                def shares_house(a, b):
                    (ra, ca) = a
                    (rb, cb) = b
                    if ra == rb or ca == cb:
                        return True
                    if self.infoGrid[ra][ca]["box"] == self.infoGrid[rb][cb]["box"]:
                        return True
                    return False

                if not (shares_house(start, (i, j)) and shares_house(end, (i, j))):
                    if debug:
                        print(f"sanity-skip r{i+1}c{j+1}: not in same house with endpoints")
                    continue

                self._remove_candidate(i, j, digit, source=f"xy_chain {start}->{end}", debug=debug)
                eliminated_cells.append((i, j))
                if debug:
                    print(f"found a common cell r{i+1}c{j+1} eliminating {digit}")
        return eliminated_cells

    def search_xy_chains(self, max_chain_length=10, debug=False, stop_on_first_elim=False):
        updates = 0
        bivalue_cells = [
            (i, j)
            for i in range(9)
            for j in range(9)
            if self.infoGrid[i][j]["value"] == 0 and len(self.infoGrid[i][j]["possible_values"]) == 2
        ]

        possible_snapshot = {
            (i, j): tuple(sorted(self.infoGrid[i][j]["possible_values"]))
            for (i, j) in bivalue_cells
        }

        def fmt_path(path):
            return ' -> '.join(
                f"r{r+1}c{c+1}{list(possible_snapshot[(r, c)])}"
                for (r, c) in path
            )

        def is_strong_link(a, b, digit):
            shared_houses = []
            if a[0] == b[0]:
                shared_houses.append(('row', a[0]))
            if a[1] == b[1]:
                shared_houses.append(('col', a[1]))
            if self.infoGrid[a[0]][a[1]]['box'] == self.infoGrid[b[0]][b[1]]['box']:
                shared_houses.append(('box', self.infoGrid[a[0]][a[1]]['box']))

            for house_type, house_id in shared_houses:
                if house_type == 'row':
                    cells = [(house_id, j) for j in range(9)]
                elif house_type == 'col':
                    cells = [(i, house_id) for i in range(9)]
                else:
                    br = ((house_id - 1) // 3) * 3
                    bc = ((house_id - 1) % 3) * 3
                    cells = [(br + dr, bc + dc) for dr in range(3) for dc in range(3)]

                occurrences = 0
                for (ci, cj) in cells:
                    if self.infoGrid[ci][cj]['value'] == 0 and digit in self.infoGrid[ci][cj]['possible_values']:
                        occurrences += 1
                if occurrences == 2:
                    return True
            return False

        for start in bivalue_cells:
            start_row, start_col = start
            start_values = set(possible_snapshot[start])
            if len(start_values) != 2:
                continue

            for target_digit in start_values:
                link_digit = next(iter(start_values - {target_digit}))

                if debug:
                    print(
                        f"XY start r{start_row+1}c{start_col+1} values={sorted(start_values)} "
                        f"target={target_digit} link={link_digit}"
                    )

                # Explore alternating chains from the start cell. Each edge must
                # connect two bivalue cells that share exactly one candidate.
                stack = []
                for neighbor in self._get_peers(start_row, start_col):
                    if neighbor == start or neighbor not in possible_snapshot:
                        continue
                    neighbor_values = set(possible_snapshot[neighbor])
                    shared = start_values & neighbor_values
                    if shared != {link_digit}:
                        continue
                    if not is_strong_link(start, neighbor, link_digit):
                        continue
                    stack.append((neighbor, link_digit, [start, neighbor]))

                def path_all_in_same_house(path):
                    rows = {cell[0] for cell in path}
                    cols = {cell[1] for cell in path}
                    boxes = {self.infoGrid[cell[0]][cell[1]]['box'] for cell in path}
                    return len(rows) == 1 or len(cols) == 1 or len(boxes) == 1

                def chain_forces_target_if_start_not_target(path, target_digit):
                    # With start forced to the non-target candidate, propagate each
                    # strong-link assignment along the chain and verify that the
                    # endpoint is forced to the target digit.
                    start_cell = path[0]
                    start_values = tuple(possible_snapshot[start_cell])
                    if target_digit not in start_values:
                        return False
                    current_value = start_values[1] if start_values[0] == target_digit else start_values[0]

                    for idx in range(len(path) - 1):
                        a = path[idx]
                        b = path[idx + 1]
                        shared_digits = set(possible_snapshot[a]) & set(possible_snapshot[b])
                        if len(shared_digits) != 1:
                            return False
                        shared_digit = next(iter(shared_digits))
                        if current_value == shared_digit:
                            next_values = set(possible_snapshot[b]) - {shared_digit}
                            if len(next_values) != 1:
                                return False
                            current_value = next_values.pop()
                        else:
                            current_value = shared_digit

                    return current_value == target_digit

                while stack:
                    current, incoming_digit, path = stack.pop()
                    ci, cj = current
                    current_values = set(possible_snapshot[current])

                    if current != start and target_digit in current_values:
                        if path_all_in_same_house(path):
                            if debug:
                                print(f"skip XY chain on same house: {fmt_path(path)}")
                        elif not chain_forces_target_if_start_not_target(path, target_digit):
                            if debug:
                                print(f"skip XY chain that does not force target {target_digit}: {fmt_path(path)}")
                        else:
                            eliminated_cells = self._eliminate_xy_chain_candidate(start, current, target_digit, debug=debug)
                            eliminated_count = len(eliminated_cells)
                            updates += eliminated_count
                            if debug:
                                elimination_text = ', '.join(
                                    f"r{i+1}c{j+1}" for (i, j) in eliminated_cells
                                ) if eliminated_cells else 'none'
                                print(
                                    f"XY chain found: {fmt_path(path)} -> target={target_digit}; "
                                    f"remove {target_digit} from {elimination_text}"
                                )
                            if stop_on_first_elim and eliminated_count > 0:
                                return updates

                    if len(path) >= max_chain_length:
                        continue

                    outgoing_candidates = current_values - {incoming_digit}
                    if len(outgoing_candidates) != 1:
                        continue
                    outgoing_digit = next(iter(outgoing_candidates))

                    for next_cell in self._get_peers(ci, cj):
                        if next_cell in path or next_cell not in possible_snapshot:
                            continue
                        next_values = set(possible_snapshot[next_cell])
                        shared = current_values & next_values
                        if shared != {outgoing_digit}:
                            continue
                        if not is_strong_link(current, next_cell, outgoing_digit):
                            continue
                        stack.append((next_cell, outgoing_digit, path + [next_cell]))

        return updates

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
                        # remove any candidates not in the pair using helper
                        for val in list(current_candidates):
                            if val not in reduced_candidates:
                                self._remove_candidate(r, c, val, source=f"hidden_pair {pair_cells}")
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

    def _remove_candidate(self, i, j, value, source=None, debug=False):
        """Centralized candidate removal with extra debug and safety checks.

        If the removal targets r1c8 (0,7) and value==2, raise an exception so
        we can trace where it came from.
        """
        # ensure candidate exists
        cell = self.infoGrid[i][j]
        if value not in cell["possible_values"]:
            return

        # special-case detection
        if (i, j) == (0, 7) and value == 2:
            import traceback
            print(f"ERROR: attempt to remove 2 from r1c8 by {source}")
            traceback.print_stack()
            raise ValueError("Attempted removal of 2 from r1c8")

        # normal removal
        cell["possible_values"].remove(value)
        if debug:
            print(f"removed {value} from r{i+1}c{j+1} (source={source})")

    def search_lockedCandidates(self, debug=False):
        """Apply locked candidates (pointing & claiming) reductions.

        Returns the number of eliminated candidates.
        """
        updates = 0

        # Pointing: within each box, if all candidate positions for a digit lie
        # in a single row (or column), then that digit can be removed from the
        # rest of that row (or column) outside the box.
        for box_row in range(3):
            for box_col in range(3):
                br = box_row * 3
                bc = box_col * 3
                box_cells = [(br + dr, bc + dc) for dr in range(3) for dc in range(3)]
                for digit in range(1, 10):
                    candidate_cells = [cell for cell in box_cells if self.infoGrid[cell[0]][cell[1]]["value"] == 0 and digit in self.infoGrid[cell[0]][cell[1]]["possible_values"]]
                    if not candidate_cells:
                        continue

                    rows = {r for (r, c) in candidate_cells}
                    cols = {c for (r, c) in candidate_cells}

                    # Pointing - all candidates in box confined to one row
                    if len(rows) == 1:
                        row = next(iter(rows))
                        for j in range(9):
                            # skip cells inside the box
                            if (row, j) in candidate_cells:
                                continue
                            # skip cells inside this box
                            if br <= row < br + 3 and bc <= j < bc + 3:
                                continue
                            if self.infoGrid[row][j]["value"] == 0 and digit in self.infoGrid[row][j]["possible_values"]:
                                if len(self.infoGrid[row][j]["possible_values"]) == 1:
                                    raise ValueError(f"Locked-candidate elimination would empty cell ({row+1},{j+1})")
                                self._remove_candidate(row, j, digit, source=f"locked_pointing box{box_row*3+box_col+1}", debug=debug)
                                updates += 1
                                if debug:
                                    print(f"locked: remove {digit} from r{row+1}c{j+1} (pointing from box {box_row*3+box_col+1})")

                    # Pointing - all candidates in box confined to one column
                    if len(cols) == 1:
                        col = next(iter(cols))
                        for i in range(9):
                            if (i, col) in candidate_cells:
                                continue
                            if br <= i < br + 3 and bc <= col < bc + 3:
                                continue
                            if self.infoGrid[i][col]["value"] == 0 and digit in self.infoGrid[i][col]["possible_values"]:
                                if len(self.infoGrid[i][col]["possible_values"]) == 1:
                                    raise ValueError(f"Locked-candidate elimination would empty cell ({i+1},{col+1})")
                                self._remove_candidate(i, col, digit, source=f"locked_pointing box{box_row*3+box_col+1}", debug=debug)
                                updates += 1
                                if debug:
                                    print(f"locked: remove {digit} from r{i+1}c{col+1} (pointing from box {box_row*3+box_col+1})")

        # Claiming: if in a row (or column) all candidate positions for a digit
        # lie within a single box, then that digit can be removed from other
        # cells in that box outside the row (or column).
        # Rows -> boxes
        for i in range(9):
            for digit in range(1, 10):
                candidate_cells = [(i, j) for j in range(9) if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]]
                if not candidate_cells:
                    continue
                boxes = {self.infoGrid[r][c]["box"] for (r, c) in candidate_cells}
                if len(boxes) == 1:
                    box = next(iter(boxes)) - 1
                    br = (box // 3) * 3
                    bc = (box % 3) * 3
                    for dr in range(3):
                        for dc in range(3):
                            r = br + dr
                            c = bc + dc
                            if r == i:
                                continue
                            if self.infoGrid[r][c]["value"] == 0 and digit in self.infoGrid[r][c]["possible_values"]:
                                if len(self.infoGrid[r][c]["possible_values"]) == 1:
                                    raise ValueError(f"Locked-candidate elimination would empty cell ({r+1},{c+1})")
                                self._remove_candidate(r, c, digit, source=f"locked_claim_row {i+1}->box{box+1}", debug=debug)
                                updates += 1
                                if debug:
                                    print(f"locked: remove {digit} from r{r+1}c{c+1} (claiming from row {i+1} into box {box+1})")

        # Columns -> boxes (claiming)
        for j in range(9):
            for digit in range(1, 10):
                candidate_cells = [(i, j) for i in range(9) if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]]
                if not candidate_cells:
                    continue
                boxes = {self.infoGrid[r][c]["box"] for (r, c) in candidate_cells}
                if len(boxes) == 1:
                    box = next(iter(boxes)) - 1
                    br = (box // 3) * 3
                    bc = (box % 3) * 3
                    for dr in range(3):
                        for dc in range(3):
                            r = br + dr
                            c = bc + dc
                            if c == j:
                                continue
                            if self.infoGrid[r][c]["value"] == 0 and digit in self.infoGrid[r][c]["possible_values"]:
                                if len(self.infoGrid[r][c]["possible_values"]) == 1:
                                    raise ValueError(f"Locked-candidate elimination would empty cell ({r+1},{c+1})")
                                self._remove_candidate(r, c, digit, source=f"locked_claim_col {j+1}->box{box+1}", debug=debug)
                                updates += 1
                                if debug:
                                    print(f"locked: remove {digit} from r{r+1}c{c+1} (claiming from col {j+1} into box {box+1})")

        return updates

    def search_colorTraps(self, debug=False):
        """Apply colour trap eliminations based on strong links for each digit."""
        updates = 0
        if debug:
            print('executing colour trap search')

        def shares_house(a, b):
            (ra, ca) = a
            (rb, cb) = b
            if ra == rb or ca == cb:
                return True
            return self.infoGrid[ra][ca]["box"] == self.infoGrid[rb][cb]["box"]

        for digit in range(1, 10):
            candidate_cells = [
                (i, j)
                for i in range(9)
                for j in range(9)
                if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]
            ]
            if len(candidate_cells) < 3:
                continue

            strong_links = []
            # Rows
            for i in range(9):
                cells = [
                    (i, j)
                    for j in range(9)
                    if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]
                ]
                if len(cells) == 2:
                    strong_links.append(tuple(cells))
            # Columns
            for j in range(9):
                cells = [
                    (i, j)
                    for i in range(9)
                    if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]
                ]
                if len(cells) == 2:
                    strong_links.append(tuple(cells))
            # Boxes
            for br in range(0, 9, 3):
                for bc in range(0, 9, 3):
                    cells = [
                        (i, j)
                        for i in range(br, br + 3)
                        for j in range(bc, bc + 3)
                        if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]
                    ]
                    if len(cells) == 2:
                        strong_links.append(tuple(cells))

            if not strong_links:
                continue

            neighbors = {cell: set() for cell in candidate_cells}
            for a, b in strong_links:
                neighbors[a].add(b)
                neighbors[b].add(a)

            visited = set()
            for seed in candidate_cells:
                if seed in visited or not neighbors[seed]:
                    visited.add(seed)
                    continue

                queue = [seed]
                color = {seed: 0}
                visited.add(seed)
                component = [seed]
                valid_component = True

                while queue and valid_component:
                    current = queue.pop(0)
                    for next_cell in neighbors[current]:
                        if next_cell not in color:
                            color[next_cell] = 1 - color[current]
                            visited.add(next_cell)
                            queue.append(next_cell)
                            component.append(next_cell)
                        elif color[next_cell] == color[current]:
                            valid_component = False
                            break

                if not valid_component:
                    continue

                red_cells = [cell for cell, value in color.items() if value == 0]
                blue_cells = [cell for cell, value in color.items() if value == 1]
                if not red_cells or not blue_cells:
                    continue

                if debug:
                    path_str = ', '.join(f"r{r+1}c{c+1}" for (r, c) in component)
                    print(f"colour trap digit {digit} component {path_str}")

                for (i, j) in candidate_cells:
                    if (i, j) in color:
                        continue
                    sees_red = any(shares_house((i, j), red) for red in red_cells)
                    sees_blue = any(shares_house((i, j), blue) for blue in blue_cells)
                    if sees_red and sees_blue:
                        if len(self.infoGrid[i][j]["possible_values"]) == 1:
                            raise ValueError(f"Colour-trap elimination would empty cell ({i+1},{j+1})")
                        if debug:
                            print(f"colour trap eliminating {digit} from r{i+1}c{j+1} because it sees both colours")
                        self._remove_candidate(i, j, digit, source=f"colour_trap digit{digit}", debug=debug)
                        updates += 1

        return updates


if __name__ == '__main__':
    import pandas as pd
    # df = pd.read_csv('sudoku-3m.csv')
    # row = df.iloc[123]
    # puzzleStr = str(row['puzzle']).strip()
    puzzleStr = '471...8............2.1.9.4....5..698....8..7......2...7...9....6.8.7..51..4...3..'
    print(puzzleStr)
    # game1 = game(grid=example)
 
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


