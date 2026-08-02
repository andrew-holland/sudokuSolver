from solverClass import game

oldStr = '..7.....34...6..12.....37..1.8.57.......8..6......21...........6...459....9....87'
newStr = oldStr.replace('.', '0')
print(newStr)


def test_no_progress_logs_instead_of_crashing():
    puzzle = '..7.....34...6..12.....37..1.8.57.......8..6......21...........6...459....9....87'
    solver = game(gridStr=puzzle, verbose_steps=False)

    solver.search_lockedCandidates = lambda debug=False: 0
    solver.search_colorTraps = lambda debug=False: 0
    solver.search_xy_chains = lambda debug=False, stop_on_first_elim=False: 0
    solver.search_fish_patterns = lambda max_size=4, debug=False: 0
    solver.search_bridgeColoring = lambda debug=False: 0
    solver.search_xy_wings = lambda debug=False: 0
    solver.search_aligned_pair_exclusion = lambda debug=False, mode='auto': 0
    solver.search_als_xz = lambda max_als_size=4, debug=False: 0
    solver.search_almost_locked_set_chains = lambda max_als_size=4, debug=False: 0
    solver._apply_branching_guess = lambda deadline=None: False

    solver.solverStep()


def test_run_solver_auto_returns_boolean_for_dead_end():
    puzzle = '..7.....34...6..12.....37..1.8.57.......8..6......21...........6...459....9....87'
    solver = game(gridStr=puzzle, verbose_steps=False)
    solver.search_lockedCandidates = lambda debug=False: 0
    solver.search_colorTraps = lambda debug=False: 0
    solver.search_xy_chains = lambda debug=False, stop_on_first_elim=False: 0
    solver.search_fish_patterns = lambda max_size=4, debug=False: 0
    solver.search_bridgeColoring = lambda debug=False: 0
    solver.search_xy_wings = lambda debug=False: 0
    solver.search_aligned_pair_exclusion = lambda debug=False, mode='auto': 0
    solver.search_als_xz = lambda max_als_size=4, debug=False: 0
    solver.search_almost_locked_set_chains = lambda max_als_size=4, debug=False: 0
    solver._apply_branching_guess = lambda deadline=None: False
    result = solver.runSolverAuto()
    assert isinstance(result, bool)


if __name__ == '__main__':
    test_no_progress_logs_instead_of_crashing()
    test_run_solver_auto_returns_boolean_for_dead_end()
    print('regression check passed')