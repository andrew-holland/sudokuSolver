from solverClass import game

oldStr = '.7.162...4.23975..19.458..2..97..2.52..9..1..7.15236..6.42..8..9186.5.23.278....6'
newStr = str.replace(oldStr, '.', '0')
print(newStr)

solver = game(gridStr=oldStr, verbose_steps=False)
print('has search_als_xz:', hasattr(solver, 'search_als_xz'))
print('has search_almost_locked_set_chains:', hasattr(solver, 'search_almost_locked_set_chains'))
print('als-chain call result:', solver.search_almost_locked_set_chains(max_als_size=4, debug=False))