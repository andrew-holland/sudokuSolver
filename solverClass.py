from itertools import combinations
import copy

class game:
    def __init__(self, gridStr, verbose_steps=True, aligned_pair_mode="auto"):
        self.valueGridStr = gridStr
        self.verbose_steps = verbose_steps
        if aligned_pair_mode not in {"local", "trial", "auto"}:
            raise ValueError("aligned_pair_mode must be 'local', 'trial', or 'auto'")
        self.aligned_pair_mode = aligned_pair_mode
        self.valueGrid = [
            [0 if char == '.' else int(char) for char in self.valueGridStr[row_index:row_index + 9]]
            for row_index in range(0, len(self.valueGridStr), 9)
        ]
        self.openValues = sum(1 for row in self.valueGrid for value in row if value == 0)
        # get grid shape
        self.infoGrid = [[{} for _ in range(9)] for _ in range(9)]
        self.enteredValues = 0
        self.updateCount = 0
        self._peer_cache = {}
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

            # then rule out values using naked pairs method.
            # A naked pair must be detected within a single unit (row/column/box),
            # not globally across the full grid.
            def apply_naked_pairs_to_unit(unit_cells):
                pair_to_cells = {}
                for (r, c) in unit_cells:
                    if self.infoGrid[r][c]["value"] != 0:
                        continue
                    possibles = self.infoGrid[r][c]["possible_values"]
                    if len(possibles) != 2:
                        continue
                    key = tuple(sorted(possibles))
                    if key not in pair_to_cells:
                        pair_to_cells[key] = []
                    pair_to_cells[key].append((r, c))

                for pair, cells in pair_to_cells.items():
                    if len(cells) != 2:
                        continue
                    pair_cells = set(cells)
                    for (r, c) in unit_cells:
                        if (r, c) in pair_cells:
                            continue
                        if self.infoGrid[r][c]["value"] != 0:
                            continue
                        for value in pair:
                            if value in self.infoGrid[r][c]["possible_values"]:
                                self.infoGrid[r][c]["possible_values"].remove(value)

            # Rows
            for i in range(9):
                apply_naked_pairs_to_unit([(i, j) for j in range(9)])

            # Columns
            for j in range(9):
                apply_naked_pairs_to_unit([(i, j) for i in range(9)])

            # Boxes
            for box_row in range(3):
                for box_col in range(3):
                    br = box_row * 3
                    bc = box_col * 3
                    apply_naked_pairs_to_unit([(br + dr, bc + dc) for dr in range(3) for dc in range(3)])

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

    def getStr(self, with_dots=True):
        if with_dots:
            return ''.join(str(val) if val != 0 else '.' for row in self.valueGrid for val in row)
        else:
            return ''.join(str(val) if val != 0 else '0' for row in self.valueGrid for val in row)

    def _step_log(self, msg):
        if self.verbose_steps:
            print(msg)

    def runSolverAuto(self):
        currentOpen = self.openValues
        while self.openValues > 0:
            # print(f"Loop iteration {loopNo+1}, {self.openValues} empty cells remaining")
            self.solverStep()
            if self.openValues == currentOpen:
                self._step_log("No further progress being made")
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
            self._step_log(f"step: placing {allSingles[0][0]} at r{allSingles[0][1]}c{allSingles[0][2]} via {allSingles[0][3]}")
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
            self._step_log(f"step: placing {allSingles[0][0]} at r{allSingles[0][1]}c{allSingles[0][2]} via {allSingles[0][3]}")
            self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
            return

        try:
            while True:
                # First try simple techniques before advanced ones.
                allSingles = []
                allSingles.extend(self.search_nakedSingles())
                allSingles.extend(self.search_hiddenSingles())
                if len(allSingles) > 0:
                    self._step_log(f"step: placing {allSingles[0][0]} at r{allSingles[0][1]}c{allSingles[0][2]} via {allSingles[0][3]}")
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
                    self._step_log(f"step: placing {allSingles[0][0]} at r{allSingles[0][1]}c{allSingles[0][2]} via {allSingles[0][3]}")
                    self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
                    return

                # Locked candidates are the first advanced reduction.
                try:
                    locked_updates = self.search_lockedCandidates(debug=False)
                except Exception:
                    locked_updates = 0

                if locked_updates > 0:
                    self._step_log(f"step: locked candidates removed {locked_updates} candidate(s)")
                    try:
                        self.updatePossibleValues()
                    except Exception:
                        raise

                    allSingles = []
                    allSingles.extend(self.search_nakedSingles())
                    allSingles.extend(self.search_hiddenSingles())
                    if len(allSingles) > 0:
                        self._step_log(f"step: placing {allSingles[0][0]} at r{allSingles[0][1]}c{allSingles[0][2]} via {allSingles[0][3]}")
                        self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
                        return

                    continue

                # Fish patterns (X-Wing/Swordfish/Jellyfish) are next.
                try:
                    fish_updates = self.search_fish_patterns(max_size=4, debug=False)
                except Exception:
                    fish_updates = 0

                if fish_updates > 0:
                    self._step_log(f"step: fish patterns removed {fish_updates} candidate(s)")
                    try:
                        self.updatePossibleValues()
                    except Exception:
                        raise

                    allSingles = []
                    allSingles.extend(self.search_nakedSingles())
                    allSingles.extend(self.search_hiddenSingles())
                    if len(allSingles) > 0:
                        self._step_log(f"step: placing {allSingles[0][0]} at r{allSingles[0][1]}c{allSingles[0][2]} via {allSingles[0][3]}")
                        self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
                        return

                    continue

                # Colour traps are the second advanced reduction.
                try:
                    color_updates = self.search_colorTraps(debug=False)
                except Exception:
                    color_updates = 0

                if color_updates > 0:
                    self._step_log(f"step: colour traps removed {color_updates} candidate(s)")
                    try:
                        self.updatePossibleValues()
                    except Exception:
                        raise

                    allSingles = []
                    allSingles.extend(self.search_nakedSingles())
                    allSingles.extend(self.search_hiddenSingles())
                    if len(allSingles) > 0:
                        self._step_log(f"step: placing {allSingles[0][0]} at r{allSingles[0][1]}c{allSingles[0][2]} via {allSingles[0][3]}")
                        self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
                        return

                    continue

                # Bridge colouring is the third advanced reduction.
                try:
                    bridge_updates = self.search_bridgeColoring(debug=False)
                except Exception:
                    bridge_updates = 0

                if bridge_updates > 0:
                    self._step_log(f"step: bridge colouring removed {bridge_updates} candidate(s)")
                    try:
                        self.updatePossibleValues()
                    except Exception:
                        raise

                    allSingles = []
                    allSingles.extend(self.search_nakedSingles())
                    allSingles.extend(self.search_hiddenSingles())
                    if len(allSingles) > 0:
                        self._step_log(f"step: placing {allSingles[0][0]} at r{allSingles[0][1]}c{allSingles[0][2]} via {allSingles[0][3]}")
                        self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
                        return

                    continue

                # XY wings are the fourth advanced reduction.
                try:
                    xy_wing_updates = self.search_xy_wings(debug=False)
                except Exception:
                    xy_wing_updates = 0

                if xy_wing_updates > 0:
                    self._step_log(f"step: xy wings removed {xy_wing_updates} candidate(s)")
                    try:
                        self.updatePossibleValues()
                    except Exception:
                        raise

                    allSingles = []
                    allSingles.extend(self.search_nakedSingles())
                    allSingles.extend(self.search_hiddenSingles())
                    if len(allSingles) > 0:
                        self._step_log(f"step: placing {allSingles[0][0]} at r{allSingles[0][1]}c{allSingles[0][2]} via {allSingles[0][3]}")
                        self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
                        return

                    continue

                # XY chains are the final advanced reduction.
                try:
                    xy_updates = self.search_xy_chains(debug=False, stop_on_first_elim=True)
                except Exception:
                    xy_updates = 0

                if xy_updates > 0:
                    self._step_log(f"step: xy chains removed {xy_updates} candidate(s)")
                    try:
                        self.updatePossibleValues()
                    except Exception:
                        raise

                    allSingles = []
                    allSingles.extend(self.search_nakedSingles())
                    allSingles.extend(self.search_hiddenSingles())
                    if len(allSingles) > 0:
                        self._step_log(f"step: placing {allSingles[0][0]} at r{allSingles[0][1]}c{allSingles[0][2]} via {allSingles[0][3]}")
                        self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
                        return

                    continue

                # Aligned pair exclusion comes before ALS-XZ.
                try:
                    ape_updates = self.search_aligned_pair_exclusion(debug=False, mode=self.aligned_pair_mode)
                except Exception:
                    ape_updates = 0

                if ape_updates > 0:
                    self._step_log(
                        f"step: aligned pair exclusion ({self.aligned_pair_mode}) removed {ape_updates} candidate(s)"
                    )
                    try:
                        self.updatePossibleValues()
                    except Exception:
                        raise

                    allSingles = []
                    allSingles.extend(self.search_nakedSingles())
                    allSingles.extend(self.search_hiddenSingles())
                    if len(allSingles) > 0:
                        self._step_log(f"step: placing {allSingles[0][0]} at r{allSingles[0][1]}c{allSingles[0][2]} via {allSingles[0][3]}")
                        self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
                        return

                    continue

                # ALS-XZ is next.
                try:
                    als_updates = self.search_als_xz(max_als_size=4, debug=False)
                except Exception:
                    als_updates = 0

                if als_updates > 0:
                    self._step_log(f"step: als-xz removed {als_updates} candidate(s)")
                    try:
                        self.updatePossibleValues()
                    except Exception:
                        raise

                    allSingles = []
                    allSingles.extend(self.search_nakedSingles())
                    allSingles.extend(self.search_hiddenSingles())
                    if len(allSingles) > 0:
                        self._step_log(f"step: placing {allSingles[0][0]} at r{allSingles[0][1]}c{allSingles[0][2]} via {allSingles[0][3]}")
                        self.enterValue(value=allSingles[0][0], row=allSingles[0][1], col=allSingles[0][2])
                        return

                    continue

                # Almost Locked Set chains are the next advanced reduction.
                try:
                    als_chain_updates = self.search_almost_locked_set_chains(max_als_size=4, debug=False)
                except Exception:
                    als_chain_updates = 0

                if als_chain_updates > 0:
                    self._step_log(f"step: almost locked set chains removed {als_chain_updates} candidate(s)")
                    try:
                        self.updatePossibleValues()
                    except Exception:
                        raise

                    allSingles = []
                    allSingles.extend(self.search_nakedSingles())
                    allSingles.extend(self.search_hiddenSingles())
                    if len(allSingles) > 0:
                        self._step_log(f"step: placing {allSingles[0][0]} at r{allSingles[0][1]}c{allSingles[0][2]} via {allSingles[0][3]}")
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
        cache_key = (row, col)
        if cache_key in self._peer_cache:
            return self._peer_cache[cache_key]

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
        self._peer_cache[cache_key] = peers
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

    def search_xy_wings(self, debug=False):
        """Apply classic XY-wing eliminations."""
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
        planned_eliminations = {}

        for pivot in bivalue_cells:
            pivot_vals = set(possible_snapshot[pivot])
            if len(pivot_vals) != 2:
                continue
            x, y = tuple(pivot_vals)

            pivot_peers = [peer for peer in self._get_peers(*pivot) if peer in possible_snapshot]
            xz_candidates = []
            yz_candidates = []

            for peer in pivot_peers:
                peer_vals = set(possible_snapshot[peer])
                shared = pivot_vals & peer_vals
                if len(shared) != 1:
                    continue
                shared_digit = next(iter(shared))
                other = next(iter(peer_vals - {shared_digit}))
                if other in pivot_vals:
                    continue
                if shared_digit == x:
                    xz_candidates.append((peer, other))
                elif shared_digit == y:
                    yz_candidates.append((peer, other))

            for (p1, z1) in xz_candidates:
                for (p2, z2) in yz_candidates:
                    if p1 == p2 or z1 != z2:
                        continue

                    z = z1
                    common = self._get_peers(*p1) & self._get_peers(*p2)
                    for (i, j) in common:
                        if (i, j) in (pivot, p1, p2):
                            continue
                        if self.infoGrid[i][j]["value"] != 0:
                            continue
                        if z not in self.infoGrid[i][j]["possible_values"]:
                            continue
                        key = (i, j, z)
                        if key not in planned_eliminations:
                            planned_eliminations[key] = (pivot, p1, p2)

        for (i, j, z), (pivot, p1, p2) in planned_eliminations.items():
            if self.infoGrid[i][j]["value"] != 0:
                continue
            if z not in self.infoGrid[i][j]["possible_values"]:
                continue
            if len(self.infoGrid[i][j]["possible_values"]) == 1:
                raise ValueError(f"XY-wing elimination would empty cell ({i+1},{j+1})")

            self._remove_candidate(i, j, z, source=f"xy_wing pivot={pivot} pincers={p1},{p2}", debug=debug)
            updates += 1
            if debug:
                print(
                    f"XY-wing pivot r{pivot[0]+1}c{pivot[1]+1} {sorted(set(possible_snapshot[pivot]))}; "
                    f"pincers r{p1[0]+1}c{p1[1]+1}, r{p2[0]+1}c{p2[1]+1}; "
                    f"remove {z} from r{i+1}c{j+1}"
                )

        return updates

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
                    if link_digit not in neighbor_values:
                        continue
                    stack.append((neighbor, link_digit, [start, neighbor], [link_digit]))

                def path_all_in_same_house(path):
                    rows = {cell[0] for cell in path}
                    cols = {cell[1] for cell in path}
                    boxes = {self.infoGrid[cell[0]][cell[1]]['box'] for cell in path}
                    return len(rows) == 1 or len(cols) == 1 or len(boxes) == 1

                def chain_forces_target_if_start_not_target(path, target_digit, edge_digits):
                    # With start forced to the non-target candidate, propagate each
                    # strong-link assignment along the chain and verify that the
                    # endpoint is forced to the target digit.
                    start_cell = path[0]
                    start_values = tuple(possible_snapshot[start_cell])
                    if target_digit not in start_values:
                        return False
                    current_value = start_values[1] if start_values[0] == target_digit else start_values[0]

                    if len(edge_digits) != len(path) - 1:
                        return False

                    for idx in range(len(edge_digits)):
                        edge_digit = edge_digits[idx]
                        b = path[idx + 1]
                        b_values = set(possible_snapshot[b])
                        if edge_digit not in b_values:
                            return False
                        if current_value != edge_digit:
                            return False
                        next_values = b_values - {edge_digit}
                        if len(next_values) != 1:
                            return False
                        current_value = next_values.pop()

                    return current_value == target_digit

                while stack:
                    current, incoming_digit, path, edge_digits = stack.pop()
                    ci, cj = current
                    current_values = set(possible_snapshot[current])

                    if current != start and target_digit in current_values:
                        if path_all_in_same_house(path):
                            if debug:
                                print(f"skip XY chain on same house: {fmt_path(path)}")
                        elif not chain_forces_target_if_start_not_target(path, target_digit, edge_digits):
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
                        if outgoing_digit not in next_values:
                            continue
                        stack.append((next_cell, outgoing_digit, path + [next_cell], edge_digits + [outgoing_digit]))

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
        """Centralized candidate removal with optional debug logging."""
        # ensure candidate exists
        cell = self.infoGrid[i][j]
        if value not in cell["possible_values"]:
            return

        # normal removal
        cell["possible_values"].remove(value)
        if debug:
            print(f"removed {value} from r{i+1}c{j+1} (source={source})")

    def _search_for_solution_on_copy(self, depth=0, max_depth=81):
        """Depth-first feasibility search on a temporary board copy."""
        if depth > max_depth:
            return False

        try:
            self.updatePossibleValues()
        except Exception:
            return False

        if self.openValues == 0:
            return True

        singles = self.search_nakedSingles() + self.search_hiddenSingles()
        if singles:
            value, row, col, _ = singles[0]
            trial_game = copy.deepcopy(self)
            try:
                trial_game.enterValue(value, row, col)
            except Exception:
                return False
            return trial_game._search_for_solution_on_copy(depth + 1, max_depth=max_depth)

        empty_cells = []
        for i in range(9):
            for j in range(9):
                if self.infoGrid[i][j]["value"] == 0:
                    candidates = self.infoGrid[i][j]["possible_values"]
                    if candidates:
                        empty_cells.append((i, j, candidates))

        if not empty_cells:
            return False

        empty_cells.sort(key=lambda item: len(item[2]))
        row, col, candidates = empty_cells[0]
        for value in sorted(candidates):
            trial_game = copy.deepcopy(self)
            try:
                trial_game.enterValue(value, row + 1, col + 1)
            except Exception:
                continue
            if trial_game._search_for_solution_on_copy(depth + 1, max_depth=max_depth):
                return True

        return False

    def _apply_candidate_elimination_if_safe(self, row, col, digit, source=None, debug=False):
        """Apply a candidate elimination only if the resulting board remains solvable."""
        if self.infoGrid[row][col]["value"] != 0:
            return False
        if digit not in self.infoGrid[row][col]["possible_values"]:
            return False
        if len(self.infoGrid[row][col]["possible_values"]) <= 1:
            return False

        trial_game = copy.deepcopy(self)
        trial_game._remove_candidate(row, col, digit, source=source, debug=False)
        if not trial_game._search_for_solution_on_copy():
            return False

        self._remove_candidate(row, col, digit, source=source, debug=debug)
        return True

    def search_fish_patterns(self, max_size=4, debug=False):
        """Apply generalized fish eliminations for sizes 2..max_size.

        size=2 -> X-Wing, size=3 -> Swordfish, size=4 -> Jellyfish.
        """
        updates = 0
        technique_names = {2: "x-wing", 3: "swordfish", 4: "jellyfish"}
        planned_eliminations = {}

        for digit in range(1, 10):
            row_candidates = {
                row: {
                    col
                    for col in range(9)
                    if self.infoGrid[row][col]["value"] == 0
                    and digit in self.infoGrid[row][col]["possible_values"]
                }
                for row in range(9)
            }
            col_candidates = {
                col: {
                    row
                    for row in range(9)
                    if self.infoGrid[row][col]["value"] == 0
                    and digit in self.infoGrid[row][col]["possible_values"]
                }
                for col in range(9)
            }

            for size in range(2, max_size + 1):
                # Row-based fish: choose base rows, cover columns.
                row_bases = [row for row in range(9) if 2 <= len(row_candidates[row]) <= size]
                for base_rows in combinations(row_bases, size):
                    cover_cols = set()
                    for row in base_rows:
                        cover_cols |= row_candidates[row]
                    if len(cover_cols) != size:
                        continue

                    # Each cover column should participate in at least two base rows.
                    col_hits = {col: 0 for col in cover_cols}
                    for row in base_rows:
                        for col in row_candidates[row]:
                            if col in col_hits:
                                col_hits[col] += 1
                    if any(hit_count < 2 for hit_count in col_hits.values()):
                        continue

                    for col in cover_cols:
                        for row in range(9):
                            if row in base_rows:
                                continue
                            if self.infoGrid[row][col]["value"] != 0:
                                continue
                            if digit not in self.infoGrid[row][col]["possible_values"]:
                                continue
                            key = (row, col, digit)
                            if key not in planned_eliminations:
                                fish_name = technique_names.get(size, f"{size}-fish")
                                planned_eliminations[key] = (
                                    f"{fish_name} row-based digit {digit} "
                                    f"bases={[r + 1 for r in base_rows]} covers={[c + 1 for c in sorted(cover_cols)]}"
                                )

                # Column-based fish: choose base columns, cover rows.
                col_bases = [col for col in range(9) if 2 <= len(col_candidates[col]) <= size]
                for base_cols in combinations(col_bases, size):
                    cover_rows = set()
                    for col in base_cols:
                        cover_rows |= col_candidates[col]
                    if len(cover_rows) != size:
                        continue

                    # Each cover row should participate in at least two base columns.
                    row_hits = {row: 0 for row in cover_rows}
                    for col in base_cols:
                        for row in col_candidates[col]:
                            if row in row_hits:
                                row_hits[row] += 1
                    if any(hit_count < 2 for hit_count in row_hits.values()):
                        continue

                    for row in cover_rows:
                        for col in range(9):
                            if col in base_cols:
                                continue
                            if self.infoGrid[row][col]["value"] != 0:
                                continue
                            if digit not in self.infoGrid[row][col]["possible_values"]:
                                continue
                            key = (row, col, digit)
                            if key not in planned_eliminations:
                                fish_name = technique_names.get(size, f"{size}-fish")
                                planned_eliminations[key] = (
                                    f"{fish_name} col-based digit {digit} "
                                    f"bases={[c + 1 for c in base_cols]} covers={[r + 1 for r in sorted(cover_rows)]}"
                                )

        for (row, col, digit), source in sorted(planned_eliminations.items()):
            if self._apply_candidate_elimination_if_safe(row, col, digit, source=source, debug=debug):
                updates += 1
                if debug:
                    print(f"fish: remove {digit} from r{row+1}c{col+1} ({source})")

        return updates

    def _build_house_based_als(self, max_als_size=4):
        """Build ALS candidates from row/column/box subsets.

        An ALS has n cells with exactly n+1 distinct candidates across them.
        """
        als_by_cells = {}

        houses = []
        # Rows
        for i in range(9):
            houses.append([(i, j) for j in range(9)])
        # Columns
        for j in range(9):
            houses.append([(i, j) for i in range(9)])
        # Boxes
        for br in range(0, 9, 3):
            for bc in range(0, 9, 3):
                houses.append([(br + dr, bc + dc) for dr in range(3) for dc in range(3)])

        for house_cells in houses:
            candidates_in_house = [
                cell
                for cell in house_cells
                if self.infoGrid[cell[0]][cell[1]]["value"] == 0
                and len(self.infoGrid[cell[0]][cell[1]]["possible_values"]) >= 2
            ]

            if len(candidates_in_house) < 2:
                continue

            max_size_here = min(max_als_size, len(candidates_in_house))
            for size in range(2, max_size_here + 1):
                for subset in combinations(candidates_in_house, size):
                    union_digits = set()
                    for (r, c) in subset:
                        union_digits |= set(self.infoGrid[r][c]["possible_values"])

                    if len(union_digits) != size + 1:
                        continue

                    key = tuple(sorted(subset))
                    if key in als_by_cells:
                        continue

                    digit_cells = {digit: set() for digit in union_digits}
                    for (r, c) in subset:
                        for digit in self.infoGrid[r][c]["possible_values"]:
                            if digit in digit_cells:
                                digit_cells[digit].add((r, c))

                    als_by_cells[key] = {
                        "cells": key,
                        "digits": set(union_digits),
                        "digit_cells": digit_cells,
                    }

        return list(als_by_cells.values())

    def search_als_xz(self, max_als_size=4, debug=False):
        """Apply ALS-XZ eliminations using house-based ALS generation."""
        return self.search_almost_locked_sets(max_als_size=max_als_size, debug=debug)

    def search_almost_locked_sets(self, max_als_size=4, debug=False):
        """Apply ALS-XZ eliminations using house-based ALS generation."""
        updates = 0
        planned_eliminations = {}
        all_als = self._build_house_based_als(max_als_size=max_als_size)

        if len(all_als) < 2:
            return 0

        def shares_house(a, b):
            ra, ca = a
            rb, cb = b
            if ra == rb or ca == cb:
                return True
            return self.infoGrid[ra][ca]["box"] == self.infoGrid[rb][cb]["box"]

        for idx in range(len(all_als)):
            als_a = all_als[idx]
            cells_a = set(als_a["cells"])
            for jdx in range(idx + 1, len(all_als)):
                als_b = all_als[jdx]
                cells_b = set(als_b["cells"])

                if cells_a & cells_b:
                    continue

                common_digits = als_a["digits"] & als_b["digits"]
                if len(common_digits) < 2:
                    continue

                for x_digit in common_digits:
                    x_cells_a = als_a["digit_cells"].get(x_digit, set())
                    x_cells_b = als_b["digit_cells"].get(x_digit, set())
                    if not x_cells_a or not x_cells_b:
                        continue

                    # x is an RCC if every x in ALS-A sees every x in ALS-B.
                    is_rcc = True
                    for a_cell in x_cells_a:
                        for b_cell in x_cells_b:
                            if not shares_house(a_cell, b_cell):
                                is_rcc = False
                                break
                        if not is_rcc:
                            break
                    if not is_rcc:
                        continue

                    for z_digit in (common_digits - {x_digit}):
                        z_cells_a = als_a["digit_cells"].get(z_digit, set())
                        z_cells_b = als_b["digit_cells"].get(z_digit, set())
                        if not z_cells_a or not z_cells_b:
                            continue

                        for row in range(9):
                            for col in range(9):
                                cell = (row, col)
                                if cell in cells_a or cell in cells_b:
                                    continue
                                if self.infoGrid[row][col]["value"] != 0:
                                    continue
                                if z_digit not in self.infoGrid[row][col]["possible_values"]:
                                    continue

                                sees_all_a = all(shares_house(cell, z_cell) for z_cell in z_cells_a)
                                if not sees_all_a:
                                    continue

                                sees_all_b = all(shares_house(cell, z_cell) for z_cell in z_cells_b)
                                if not sees_all_b:
                                    continue

                                key = (row, col, z_digit)
                                if key not in planned_eliminations:
                                    source = (
                                        f"als-xz rcc={x_digit} z={z_digit} "
                                        f"A={[f'r{r+1}c{c+1}' for (r, c) in als_a['cells']]} "
                                        f"B={[f'r{r+1}c{c+1}' for (r, c) in als_b['cells']]}"
                                    )
                                    planned_eliminations[key] = source

        for (row, col, digit), source in sorted(planned_eliminations.items()):
            if self._apply_candidate_elimination_if_safe(row, col, digit, source=source, debug=debug):
                updates += 1
                if debug:
                    print(f"als: remove {digit} from r{row+1}c{col+1} ({source})")

        return updates

    def search_almost_locked_set_chains(self, max_als_size=4, debug=False):
        """Apply a lightweight ALS-chain reduction.

        This builds short ALS chains from pairs of ALSs that share one digit and
        then removes candidates from cells that can see both ALS endpoints and
        sit in the same house context as the chain.
        """
        updates = 0
        planned_eliminations = {}
        all_als = self._build_house_based_als(max_als_size=max_als_size)

        def shares_house(a, b):
            ra, ca = a
            rb, cb = b
            if ra == rb or ca == cb:
                return True
            return self.infoGrid[ra][ca]["box"] == self.infoGrid[rb][cb]["box"]

        for idx in range(len(all_als)):
            als_a = all_als[idx]
            cells_a = set(als_a["cells"])
            if len(als_a["cells"]) > 3:
                continue
            for jdx in range(idx + 1, len(all_als)):
                als_b = all_als[jdx]
                cells_b = set(als_b["cells"])
                if len(als_b["cells"]) > 3:
                    continue
                if cells_a & cells_b:
                    continue

                shared_digits = als_a["digits"] & als_b["digits"]
                if len(shared_digits) != 1:
                    continue
                link_digit = next(iter(shared_digits))

                for candidate_digit in (als_a["digits"] | als_b["digits"]) - {link_digit}:
                    for row in range(9):
                        for col in range(9):
                            cell = (row, col)
                            if cell in cells_a or cell in cells_b:
                                continue
                            if self.infoGrid[row][col]["value"] != 0:
                                continue
                            if candidate_digit not in self.infoGrid[row][col]["possible_values"]:
                                continue

                            if not all(shares_house(cell, endpoint) for endpoint in cells_a):
                                continue
                            if not all(shares_house(cell, endpoint) for endpoint in cells_b):
                                continue

                            key = (row, col, candidate_digit)
                            if key not in planned_eliminations:
                                planned_eliminations[key] = (
                                    f"als_chain link={link_digit} A={[f'r{r+1}c{c+1}' for (r, c) in als_a['cells']]} "
                                    f"B={[f'r{r+1}c{c+1}' for (r, c) in als_b['cells']] }"
                                )

        for (row, col, digit), source in sorted(planned_eliminations.items()):
            if self._apply_candidate_elimination_if_safe(row, col, digit, source=source, debug=debug):
                updates += 1
                if debug:
                    print(f"als-chain: remove {digit} from r{row+1}c{col+1} ({source})")

        return updates

    def _aligned_pair_assignment_feasible(self, cell_a, cell_b, value_a, value_b, mode="local", trial_cache=None):
        """Return True when assigning (value_a, value_b) is locally feasible.

        local mode: direct house conflicts + common-peer candidate exhaustion.
        trial mode: local mode plus trial placement with propagation.
        """
        ra, ca = cell_a
        rb, cb = cell_b

        # If the two aligned cells share any house, they cannot take the same value.
        if (ra == rb or ca == cb or self.infoGrid[ra][ca]["box"] == self.infoGrid[rb][cb]["box"]) and value_a == value_b:
            return False

        common_peers = self._get_peers(ra, ca) & self._get_peers(rb, cb)
        for (rp, cp) in common_peers:
            if self.infoGrid[rp][cp]["value"] != 0:
                continue
            remaining = set(self.infoGrid[rp][cp]["possible_values"]) - {value_a, value_b}
            if len(remaining) == 0:
                return False

        if mode == "trial" and trial_cache is not None:
            key = (cell_a, cell_b, value_a, value_b)
            if key in trial_cache:
                return trial_cache[key]

            feasible = True
            trial_game = copy.deepcopy(self)
            try:
                trial_game.enterValue(value_a, ra + 1, ca + 1)
                trial_game.enterValue(value_b, rb + 1, cb + 1)
                trial_game.updatePossibleValues()
            except Exception:
                feasible = False

            trial_cache[key] = feasible
            return feasible

        return True

    def search_aligned_pair_exclusion(self, debug=False, mode="auto"):
        """Apply aligned pair exclusion reductions.

        For each peer pair of unsolved cells A/B, remove candidate v from A if
        every pairing (v, w in B) is infeasible. Symmetric check is applied to B.
        """
        if mode == "auto":
            local_updates = self.search_aligned_pair_exclusion(debug=debug, mode="local")
            if local_updates > 0:
                return local_updates

            unsolved_cells = [
                (i, j)
                for i in range(9)
                for j in range(9)
                if self.infoGrid[i][j]["value"] == 0 and len(self.infoGrid[i][j]["possible_values"]) >= 2
            ]
            if len(unsolved_cells) > 30:
                return 0
            return self.search_aligned_pair_exclusion(debug=debug, mode="trial")

        if mode not in {"local", "trial"}:
            raise ValueError("mode must be 'local', 'trial', or 'auto'")

        planned_eliminations = {}
        unsolved_cells = [
            (i, j)
            for i in range(9)
            for j in range(9)
            if self.infoGrid[i][j]["value"] == 0 and len(self.infoGrid[i][j]["possible_values"]) >= 2
        ]
        trial_cache = {} if mode == "trial" else None

        for idx in range(len(unsolved_cells)):
            cell_a = unsolved_cells[idx]
            for jdx in range(idx + 1, len(unsolved_cells)):
                cell_b = unsolved_cells[jdx]

                if cell_b not in self._get_peers(*cell_a):
                    continue

                cand_a = list(self.infoGrid[cell_a[0]][cell_a[1]]["possible_values"])
                cand_b = list(self.infoGrid[cell_b[0]][cell_b[1]]["possible_values"])

                # Keep this pass tractable on dense states.
                max_cands = 4 if mode == "local" else 3
                if len(cand_a) > max_cands or len(cand_b) > max_cands:
                    continue

                # Evaluate A candidates.
                for value_a in cand_a:
                    any_feasible = False
                    for value_b in cand_b:
                        if self._aligned_pair_assignment_feasible(
                            cell_a,
                            cell_b,
                            value_a,
                            value_b,
                            mode=mode,
                            trial_cache=trial_cache,
                        ):
                            any_feasible = True
                            break
                    if not any_feasible:
                        key = (cell_a[0], cell_a[1], value_a)
                        source = f"aligned_pair_exclusion with r{cell_b[0]+1}c{cell_b[1]+1}"
                        if key not in planned_eliminations:
                            planned_eliminations[key] = set()
                        planned_eliminations[key].add(source)

                # Evaluate B candidates.
                for value_b in cand_b:
                    any_feasible = False
                    for value_a in cand_a:
                        if self._aligned_pair_assignment_feasible(
                            cell_a,
                            cell_b,
                            value_a,
                            value_b,
                            mode=mode,
                            trial_cache=trial_cache,
                        ):
                            any_feasible = True
                            break
                    if not any_feasible:
                        key = (cell_b[0], cell_b[1], value_b)
                        source = f"aligned_pair_exclusion with r{cell_a[0]+1}c{cell_a[1]+1}"
                        if key not in planned_eliminations:
                            planned_eliminations[key] = set()
                        planned_eliminations[key].add(source)

        updates = 0
        for (row, col, digit), sources in sorted(planned_eliminations.items()):
            source = '; '.join(sorted(sources))
            if self._apply_candidate_elimination_if_safe(row, col, digit, source=source, debug=debug):
                updates += 1
                if debug:
                    print(f"ape: remove {digit} from r{row+1}c{col+1} ({source})")

        return updates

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

    def search_bridgeColoring(self, debug=False):
        """Apply bridge-colouring eliminations across two strong-link clusters.

        For a digit, build strong-link clusters (bicolored components). If two
        clusters are connected by two or more weak links (bridges), evaluate all
        colour assignments for the two clusters under those weak constraints and
        remove candidates that are false in every assignment.
        """
        updates = 0

        for digit in range(1, 10):
            candidate_cells = [
                (i, j)
                for i in range(9)
                for j in range(9)
                if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]
            ]
            if len(candidate_cells) < 4:
                continue

            # Build strong-link edges for this digit from houses where the digit
            # appears in exactly two candidate cells.
            strong_edges = set()

            def add_strong_edge(cells):
                if len(cells) == 2:
                    a, b = cells
                    if a != b:
                        edge = (a, b) if a < b else (b, a)
                        strong_edges.add(edge)

            for i in range(9):
                row_cells = [
                    (i, j)
                    for j in range(9)
                    if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]
                ]
                add_strong_edge(row_cells)

            for j in range(9):
                col_cells = [
                    (i, j)
                    for i in range(9)
                    if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]
                ]
                add_strong_edge(col_cells)

            for br in range(0, 9, 3):
                for bc in range(0, 9, 3):
                    box_cells = [
                        (i, j)
                        for i in range(br, br + 3)
                        for j in range(bc, bc + 3)
                        if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]
                    ]
                    add_strong_edge(box_cells)

            if not strong_edges:
                continue

            adjacency = {cell: set() for cell in candidate_cells}
            for a, b in strong_edges:
                adjacency[a].add(b)
                adjacency[b].add(a)

            # Build bicolored strong-link components.
            components = []
            node_component = {}
            node_color = {}
            visited = set()

            for seed in candidate_cells:
                if seed in visited or not adjacency[seed]:
                    continue

                queue = [seed]
                local_color = {seed: 0}
                local_nodes = {seed}
                visited.add(seed)
                valid_component = True

                while queue and valid_component:
                    current = queue.pop(0)
                    for nxt in adjacency[current]:
                        expected = 1 - local_color[current]
                        if nxt not in local_color:
                            local_color[nxt] = expected
                            local_nodes.add(nxt)
                            queue.append(nxt)
                            visited.add(nxt)
                        elif local_color[nxt] != expected:
                            valid_component = False
                            break

                if not valid_component or len(local_nodes) < 2:
                    continue

                comp_id = len(components)
                components.append(list(local_nodes))
                for node in local_nodes:
                    node_component[node] = comp_id
                    node_color[node] = local_color[node]

            if len(components) < 2:
                continue

            # Collect weak links between different strong-link components.
            weak_links_by_pair = {}

            def add_weak_links_from_house(house_cells):
                for idx in range(len(house_cells)):
                    for jdx in range(idx + 1, len(house_cells)):
                        a = house_cells[idx]
                        b = house_cells[jdx]
                        if a not in node_component or b not in node_component:
                            continue
                        ca = node_component[a]
                        cb = node_component[b]
                        if ca == cb:
                            continue
                        if ca < cb:
                            key = (ca, cb)
                            link = (a, b)
                        else:
                            key = (cb, ca)
                            link = (b, a)
                        if key not in weak_links_by_pair:
                            weak_links_by_pair[key] = set()
                        weak_links_by_pair[key].add(link)

            for i in range(9):
                row_cells = [
                    (i, j)
                    for j in range(9)
                    if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]
                ]
                add_weak_links_from_house(row_cells)

            for j in range(9):
                col_cells = [
                    (i, j)
                    for i in range(9)
                    if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]
                ]
                add_weak_links_from_house(col_cells)

            for br in range(0, 9, 3):
                for bc in range(0, 9, 3):
                    box_cells = [
                        (i, j)
                        for i in range(br, br + 3)
                        for j in range(bc, bc + 3)
                        if self.infoGrid[i][j]["value"] == 0 and digit in self.infoGrid[i][j]["possible_values"]
                    ]
                    add_weak_links_from_house(box_cells)

            for (comp_a, comp_b), links in weak_links_by_pair.items():
                if len(links) < 2:
                    continue

                links = list(links)
                valid_assignments = []
                for ta in (False, True):
                    for tb in (False, True):
                        assignment_valid = True
                        for (a, b) in links:
                            a_true = ta if node_color[a] == 0 else (not ta)
                            b_true = tb if node_color[b] == 0 else (not tb)
                            if a_true and b_true:
                                assignment_valid = False
                                break
                        if assignment_valid:
                            valid_assignments.append((ta, tb))

                if not valid_assignments:
                    continue

                # Remove candidates that are false for all valid assignments.
                for node in components[comp_a] + components[comp_b]:
                    i, j = node
                    if self.infoGrid[i][j]["value"] != 0:
                        continue
                    if digit not in self.infoGrid[i][j]["possible_values"]:
                        continue

                    always_false = True
                    for (ta, tb) in valid_assignments:
                        if node_component[node] == comp_a:
                            node_true = ta if node_color[node] == 0 else (not ta)
                        else:
                            node_true = tb if node_color[node] == 0 else (not tb)
                        if node_true:
                            always_false = False
                            break

                    if not always_false:
                        continue
                    if len(self.infoGrid[i][j]["possible_values"]) == 1:
                        raise ValueError(f"Bridge-colouring elimination would empty cell ({i+1},{j+1})")

                    self._remove_candidate(i, j, digit, source=f"bridge_colouring digit{digit} comps={comp_a},{comp_b}", debug=debug)
                    updates += 1
                    if debug:
                        print(
                            f"bridge colouring: remove {digit} from r{i+1}c{j+1} "
                            f"using components {comp_a} and {comp_b}"
                        )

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


