import heuristic
import game

WIN = heuristic.WIN
INF = float('inf')


def centre_first(board):
    """Legal cells, centre columns first (good moves first = more pruning)."""
    centre = len(board[0]) // 2
    return sorted(game.legal_cells(board), key=lambda cell: abs(cell[1] - centre))


def search(board, cell_last, depth, h, piece, n, alpha, beta, heuristic_fn=heuristic.heuristic):
    mover = 3 - piece
    row, col = cell_last
    h = heuristic_fn(board, cell_last, h, n, mover)

    if game.winning_line(board, cell_last, mover, n):
        value = WIN if mover == 1 else -WIN
    elif depth == 0:
        value = h
    elif not game.legal_cells(board):
        value = 0
    else:
        value = -INF if piece == 1 else INF
        for cell in centre_first(board):
            v = search(board, cell, depth - 1, h, mover, n, alpha, beta, heuristic_fn)
            if piece == 1:
                value = max(value, v)
                alpha = max(alpha, v)
            else:
                value = min(value, v)
                beta = min(beta, v)
            if alpha >= beta:
                break

    board[row][col] = 0
    return value


def best_move(board, depth, h, piece, n, heuristic_fn=heuristic.heuristic):
    alpha, beta = -INF, INF
    best_col = None
    for cell in centre_first(board):
        v = search(board, cell, depth - 1, h, 3 - piece, n, alpha, beta, heuristic_fn)
        if piece == 1 and v > alpha:
            alpha, best_col = v, cell[1]
        if piece == 2 and v < beta:
            beta, best_col = v, cell[1]
    return best_col
