
import game

WIN = 10**9

_table_cache = {}


def cell_values(rows, cols, n):
    """value[r][c] = number of length-N lines (across, down, 2 diagonals) through that cell."""
    key = (rows, cols, n)
    if key in _table_cache:
        return _table_cache[key]

    value = [[0] * cols for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            for dr, dc in [(0, 1), (1, 0), (1, 1), (1, -1)]:
                # every line of length n that starts at (r - dr*i, c - dc*i)
                for i in range(n):
                    sr, sc = r - dr * i, c - dc * i
                    er, ec = sr + dr * (n - 1), sc + dc * (n - 1)
                    if 0 <= sr < rows and 0 <= er < rows and 0 <= sc < cols and 0 <= ec < cols:
                        value[r][c] += 1
    _table_cache[key] = value
    return value


def heuristic(board, cell, h_old, n, piece):
    """Place `piece` at `cell` (like heuristic.py does) and return the updated score."""
    row, col = cell
    board[row][col] = piece
    v = cell_values(len(board), len(board[0]), n)[row][col]
    return h_old + v if piece == 1 else h_old - v
