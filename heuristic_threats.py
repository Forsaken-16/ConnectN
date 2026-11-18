
"""
threats.py - Threat heuristic.
 
Scores a board by its THREATS: empty cells that would complete N in a row
for a player. A threat that can be played right now (bottom row, or the cell
under it is filled) is worth much more than one floating above an empty cell.
Two or more playable threats at once is a fork: the opponent can block only one.
"""
 
import game
 
PLAYABLE = 1000      # threat cell that can be played right now
FLOATING = 200       # threat cell that needs the cell under it filled first
FORK = 5000          # bonus for 2+ playable threats at once
CENTRE = 10          # small bonus per piece in the centre column (helps early on)
 
 
def is_threat(board, row, col, piece, n):
    """Would `piece` placed at this empty cell make N in a row?"""
    board[row][col] = piece
    won = game.winning_line(board, (row, col), piece, n) is not None
    board[row][col] = 0
    return won
 
 
def has_neighbour(board, row, col, piece):
    """A threat cell must touch at least one of that player's pieces."""
    rows, cols = len(board), len(board[0])
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            r, c = row + dr, col + dc
            if (dr or dc) and 0 <= r < rows and 0 <= c < cols and board[r][c] == piece:
                return True
    return False
 
 
def threat_score(board, piece, n):
    rows, cols = len(board), len(board[0])
    score = 0
    playable_count = 0
    for row in range(rows):
        for col in range(cols):
            if board[row][col] != 0 or not has_neighbour(board, row, col, piece):
                continue
            if is_threat(board, row, col, piece, n):
                playable = row == rows - 1 or board[row + 1][col] != 0
                if playable:
                    score += PLAYABLE
                    playable_count += 1
                else:
                    score += FLOATING
    if playable_count >= 2:
        score += FORK
    centre = cols // 2
    score += CENTRE * sum(1 for row in range(rows) if board[row][centre] == piece)
    return score
 
 
def heuristic(board, cell, h_old, n, piece):
    """Place `piece` at `cell` (like heuristic.py does) and score the board from scratch.
    h_old is not needed: threats can appear or vanish anywhere after a move."""
    row, col = cell
    board[row][col] = piece
    return threat_score(board, 1, n) - threat_score(board, 2, n)
 
