"""
players.py - The players. Each one has get_move(board) that returns a column.
"""

import random

import heuristic
import heuristic_positional
import heuristic_threats

import game

import search 

class HumanPlayer:
    """Moves come from mouse clicks in ui.py."""
    is_human = True

    def __init__(self, piece, n):
        self.piece = piece
        self.n = n


class RandomPlayer:
    """Plays a random legal column."""
    is_human = False

    def __init__(self, piece, n):
        self.piece = piece
        self.n = n

    def get_move(self, board):
        return random.choice(game.legal_moves(board))


# Name -> heuristic function. All have the signature (board, cell, h_old, n, piece).
HEURISTICS = {
    "frames": heuristic.heuristic,                # heuristic.py
    "positional": heuristic_positional.heuristic, # heuristic_positional.py
    "threats": heuristic_threats.heuristic,       # heuristic_threats.py
}


class AIPlayer:
    """Minimax AI (search.py). Change `heuristic` / `depth` here, or use make_ai()."""
    is_human = False
    heuristic = "frames"
    depth = 5

    def __init__(self, piece, n):
        self.piece = piece   # game.PLAYER1 or game.PLAYER2
        self.n = n           # how many in a row to win

    @property
    def name(self):
        return f"{self.heuristic}@d{self.depth}"

    def get_move(self, board):
        # Uses the minimax search in search.py. Returns a column number that is not full.
        return search.best_move(board, self.depth, 0, self.piece, self.n,
                                HEURISTICS[self.heuristic])


def make_ai(heuristic_name="frames", depth=5):
    """Make an AIPlayer class with a chosen heuristic and depth.
    Use it anywhere a player class is expected, e.g. in ui.py:
        PLAYER2 = players.make_ai("threats", 4)
    """
    if heuristic_name not in HEURISTICS:
        raise ValueError(f"Unknown heuristic {heuristic_name!r}, choose from {list(HEURISTICS)}")
    if depth < 1:
        raise ValueError("depth must be at least 1")
    return type(f"AI_{heuristic_name}_d{depth}", (AIPlayer,),
                {"heuristic": heuristic_name, "depth": depth})
