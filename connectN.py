"""
connectN.py - Connect N in one file.  Run:  python connectN.py

Settings screen: Up/Down pick a setting, Left/Right change it, Enter starts.
Game: click a column to drop a piece, R restarts, Esc goes back to settings.
"""

import random
import sys

import pygame

ROWS = 6
COLS = 7
N = 4

# ---------------------------------------------------------------- rules

EMPTY = 0
PLAYER1 = 1   # Red, moves first
PLAYER2 = 2   # Yellow


def create_board(rows, cols):
    return [[EMPTY] * cols for i in range(rows)]


def legal_moves(board):
    """Columns that are not full."""
    return [col for col in range(len(board[0])) if board[0][col] == EMPTY]


def legal_cells(board):
    """The (row, col) a piece would land in, for each column that is not full."""
    cells = []
    for col in legal_moves(board):
        for row in range(len(board) - 1, -1, -1):
            if board[row][col] == EMPTY:
                cells.append((row, col))
                break
    return cells


def drop_piece(board, col, piece):
    """Put a piece in the lowest empty cell of a column. Returns the row it landed in."""
    for row in range(len(board) - 1, -1, -1):
        if board[row][col] == EMPTY:
            board[row][col] = piece
            return row
    raise ValueError("Column is full")


def winning_line(board, cell, piece, n):
    row, col = cell
    rows, cols = len(board), len(board[0])
    for dr, dc in [(0, 1), (1, 0), (1, 1), (1, -1)]:
        for i in range(-(n - 1), 1):
            cells = [(row + dr * j, col + dc * j) for j in range(i, i + n)]
            if all(0 <= r < rows and 0 <= c < cols and board[r][c] == piece for r, c in cells):
                return cells
    return None


def is_draw(board):
    return len(legal_moves(board)) == 0


# ---------------------------------------------------------------- heuristics
# Each one places `piece` at `cell` and returns the new score (+ good for Red).

WIN = 10**9


def score_frame(board, frame):
    pieces = [board[r][c] for r, c in frame]
    ones, twos = pieces.count(1), pieces.count(2)
    if (ones and twos) or ones == twos == 0:
        return 0
    if ones == len(frame):
        return WIN
    if twos == len(frame):
        return -WIN
    return 10**(2 + ones) if ones else -10**(2 + twos)


def frames_through(board, cell, n):
    """Score of every length-n window that contains `cell`."""
    row, col = cell
    rows, cols = len(board), len(board[0])
    total = 0
    for dr, dc in [(0, 1), (1, 0), (1, 1), (1, -1)]:
        for i in range(n):
            frame = [(row + dr * (j - i), col + dc * (j - i)) for j in range(n)]
            if all(0 <= r < rows and 0 <= c < cols for r, c in frame):
                total += score_frame(board, frame)
    return total


def heuristic_frames(board, cell, h_old, n, piece):
    row, col = cell
    s_old = frames_through(board, cell, n)
    board[row][col] = piece
    return h_old + frames_through(board, cell, n) - s_old


def heuristic_positional(board, cell, h_old, n, piece):
    """A cell is worth the number of length-n lines through it."""
    row, col = cell
    board[row][col] = EMPTY
    v = sum(1 for dr, dc in [(0, 1), (1, 0), (1, 1), (1, -1)] for i in range(n)
            if all(0 <= row + dr * (j - i) < len(board) and 0 <= col + dc * (j - i) < len(board[0])
                   for j in range(n)))
    board[row][col] = piece
    return h_old + v if piece == 1 else h_old - v


THREAT_PLAYABLE = 1000   # threat cell that can be played right now
THREAT_FLOATING = 200    # threat cell that needs the cell under it filled first
THREAT_FORK = 5000       # bonus for 2+ playable threats at once
THREAT_CENTRE = 10       # small bonus per piece in the centre column


def is_threat(board, row, col, piece, n):
    """Would `piece` placed at this empty cell make N in a row?"""
    board[row][col] = piece
    won = winning_line(board, (row, col), piece, n)
    board[row][col] = EMPTY
    return bool(won)


def threat_score(board, piece, n):
    rows, cols = len(board), len(board[0])
    score, playable_count = 0, 0
    for row in range(rows):
        for col in range(cols):
            if board[row][col] != EMPTY or not is_threat(board, row, col, piece, n):
                continue
            if row == rows - 1 or board[row + 1][col] != EMPTY:
                score += THREAT_PLAYABLE
                playable_count += 1
            else:
                score += THREAT_FLOATING
    if playable_count >= 2:
        score += THREAT_FORK
    centre = cols // 2
    score += THREAT_CENTRE * sum(1 for row in range(rows) if board[row][centre] == piece)
    return score


def heuristic_threats(board, cell, h_old, n, piece):
    row, col = cell
    board[row][col] = piece
    return threat_score(board, PLAYER1, n) - threat_score(board, PLAYER2, n)


HEURISTICS = {"frames": heuristic_frames, "positional": heuristic_positional, "threats": heuristic_threats}


# ---------------------------------------------------------------- search (minimax + alpha-beta)

INF = float("inf")


def centre_first(board):
    """Legal cells, centre columns first (good moves first = more pruning)."""
    centre = len(board[0]) // 2
    return sorted(legal_cells(board), key=lambda cell: abs(cell[1] - centre))


def search(board, cell_last, depth, h, piece, n, alpha, beta, heuristic, alpha_beta):
    mover = 3 - piece
    row, col = cell_last
    h = heuristic(board, cell_last, h, n, mover)

    if winning_line(board, cell_last, mover, n):
        value = WIN + depth if mover == 1 else -WIN - depth   # + depth: sooner wins score higher
    elif depth == 0:
        value = h
    elif not legal_cells(board):
        value = 0
    else:
        value = -INF if piece == 1 else INF
        for cell in centre_first(board):
            v = search(board, cell, depth - 1, h, mover, n, alpha, beta, heuristic, alpha_beta)
            if piece == 1:
                value = max(value, v)
                alpha = max(alpha, v)
            else:
                value = min(value, v)
                beta = min(beta, v)
            if alpha_beta and alpha >= beta:
                break

    board[row][col] = EMPTY
    return value


def best_move(board, depth, piece, n, heuristic, alpha_beta):
    alpha, beta = -INF, INF
    cells = centre_first(board)
    best_col = cells[0][1]
    for cell in cells:
        v = search(board, cell, depth - 1, 0, 3 - piece, n, alpha, beta, heuristic, alpha_beta)
        if piece == 1 and v > alpha:
            alpha, best_col = v, cell[1]
        if piece == 2 and v < beta:
            beta, best_col = v, cell[1]
    return best_col


# ---------------------------------------------------------------- players

class HumanPlayer:
    is_human = True


class AIPlayer:
    is_human = False

    def __init__(self, piece, kind, depth, alpha_beta):
        self.piece, self.kind, self.depth, self.alpha_beta = piece, kind, depth, alpha_beta

    def get_move(self, board):
        if self.kind == "random":
            return random.choice(legal_moves(board))
        return best_move(board, self.depth, self.piece, N, HEURISTICS[self.kind], self.alpha_beta)


# ---------------------------------------------------------------- ui

CELL = 90              # size of one square in pixels
RADIUS = 38            # size of a piece
TOP = 60               # space for the text at the top
WIDTH = COLS * CELL
HEIGHT = TOP + (ROWS + 1) * CELL   # +1 row above the board for the hovering piece

BLUE = (30, 90, 200)
BLACK = (20, 20, 30)
GREY = (140, 140, 160)
WHITE = (255, 255, 255)
COLORS = {PLAYER1: (220, 50, 50), PLAYER2: (240, 210, 40)}
NAMES = {PLAYER1: "Red", PLAYER2: "Yellow"}

AI_KINDS = list(HEURISTICS) + ["random"]
DEPTHS = list(range(5, 11)) + list(range(1, 5))

# (name, choices). The first choice of each is the default.
# In Human vs AI you play Red against AI 2. In AI vs AI, AI 1 and AI 2 play
# many games against each other (swapping colours) and you get the score.
SETTINGS = [
    ("Mode", ["Human vs AI", "AI vs AI"]),
    ("AI 1", AI_KINDS),
    ("AI 1 depth", DEPTHS),
    ("AI 1 alpha-beta", ["on", "off"]),
    ("AI 2", AI_KINDS),
    ("AI 2 depth", DEPTHS),
    ("AI 2 alpha-beta", ["on", "off"]),
    ("Games", [20, 50, 100, 10, 2]),
]
OPENING = 2            # random moves at the start of every AI vs AI game


def cell_center(row, col):
    """Pixel position of a board cell (row -1 is the hover row above the board)."""
    return col * CELL + CELL // 2, TOP + (row + 1) * CELL + CELL // 2


class Menu:
    def __init__(self):
        self.values = {name: choices[0] for name, choices in SETTINGS}
        self.selected = 0

    def shown(self):
        """In Human vs AI only AI 2 (your opponent) is shown."""
        human = self.values["Mode"] == "Human vs AI"
        return [s for s in SETTINGS if not (human and s[0].startswith(("AI 1", "Games")))]

    def key(self, k):
        shown = self.shown()
        self.selected = min(self.selected, len(shown) - 1)
        name, choices = shown[self.selected]
        if k == pygame.K_UP:
            self.selected = (self.selected - 1) % len(shown)
        elif k == pygame.K_DOWN:
            self.selected = (self.selected + 1) % len(shown)
        elif k in (pygame.K_LEFT, pygame.K_RIGHT):
            step = 1 if k == pygame.K_RIGHT else -1
            self.values[name] = choices[(choices.index(self.values[name]) + step) % len(choices)]

    def ai(self, which, piece):
        """AIPlayer for "AI 1" / "AI 2" playing `piece`."""
        v = self.values
        return AIPlayer(piece, v[which], v[f"{which} depth"], v[f"{which} alpha-beta"] == "on")

    def ai_name(self, which):
        v = self.values
        if v[which] == "random":
            return "random"
        return f"{v[which]} d{v[which + ' depth']} {'AB' if v[which + ' alpha-beta'] == 'on' else 'no AB'}"

    def start(self):
        """The screen to switch to when Enter is pressed."""
        if self.values["Mode"] == "Human vs AI":
            return Game({PLAYER1: HumanPlayer(), PLAYER2: self.ai("AI 2", PLAYER2)})
        return Match(self)

    def draw_screen(self, screen, font):
        screen.fill(BLACK)
        title = font.render(f"Connect {N}", True, WHITE)
        screen.blit(title, title.get_rect(center=(WIDTH // 2, 60)))
        shown = self.shown()
        self.selected = min(self.selected, len(shown) - 1)
        for i, (name, _) in enumerate(shown):
            color = COLORS[PLAYER1] if name.startswith("AI 1") else \
                COLORS[PLAYER2] if name.startswith("AI 2") else WHITE
            arrow = ">" if i == self.selected else " "
            text = font.render(f"{arrow} {name}:  < {self.values[name]} >", True, color)
            screen.blit(text, (60, 140 + i * 55))
        hint = font.render("Enter to start", True, GREY)
        screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 60)))


class Game:
    def __init__(self, players):
        self.players = players
        self.restart()

    def restart(self):
        self.board = create_board(ROWS, COLS)
        self.turn = PLAYER1
        self.winner = None
        self.win_line = None
        self.draw = False
        self.falling = None   # the piece currently falling: [col, y, speed]
        self.wait_until = 0   # small pause before the computer moves

    def is_over(self):
        return self.winner is not None or self.draw

    def start_drop(self, col):
        if col in legal_moves(self.board):
            self.falling = [col, cell_center(-1, col)[1], 0]

    def click(self, x):
        if not self.is_over() and self.falling is None and self.players[self.turn].is_human:
            self.start_drop(x // CELL)

    def update(self):
        # Animate the falling piece (it speeds up like gravity).
        if self.falling:
            col, y, speed = self.falling
            speed += 2
            y += speed
            target_row = max(r for r in range(ROWS) if self.board[r][col] == EMPTY)
            if y >= cell_center(target_row, col)[1]:
                self.falling = None
                self.land(col)
            else:
                self.falling = [col, y, speed]
            return

        # Computer's turn: wait a moment, then ask it for a move.
        player = self.players[self.turn]
        if not self.is_over() and not player.is_human:
            now = pygame.time.get_ticks()
            if self.wait_until == 0:
                self.wait_until = now + 400
            elif now >= self.wait_until:
                self.wait_until = 0
                board_copy = [row[:] for row in self.board]
                self.start_drop(player.get_move(board_copy))

    def land(self, col):
        """The piece reached the bottom: add it to the board and check the result."""
        row = drop_piece(self.board, col, self.turn)
        self.win_line = winning_line(self.board, (row, col), self.turn, N)
        if self.win_line:
            self.winner = self.turn
        elif is_draw(self.board):
            self.draw = True
        else:
            self.turn = 3 - self.turn

    def draw_screen(self, screen, font):
        screen.fill(BLACK)

        # Text at the top
        if self.winner:
            text, color = f"{NAMES[self.winner]} wins!  (R restart, Esc menu)", COLORS[self.winner]
        elif self.draw:
            text, color = "Draw!  (R restart, Esc menu)", WHITE
        else:
            text, color = f"{NAMES[self.turn]}'s turn", COLORS[self.turn]
        label = font.render(text, True, color)
        screen.blit(label, label.get_rect(center=(WIDTH // 2, TOP // 2)))

        # Piece hovering above the column under the mouse
        if not self.is_over() and self.falling is None and self.players[self.turn].is_human:
            col = pygame.mouse.get_pos()[0] // CELL
            pygame.draw.circle(screen, COLORS[self.turn], cell_center(-1, col), RADIUS)

        # Board and pieces
        pygame.draw.rect(screen, BLUE, (0, TOP + CELL, WIDTH, ROWS * CELL))
        for row in range(ROWS):
            for col in range(COLS):
                piece = self.board[row][col]
                color = COLORS[piece] if piece else BLACK
                pygame.draw.circle(screen, color, cell_center(row, col), RADIUS)

        # Falling piece (drawn after the board so it stays visible)
        if self.falling:
            col, y, _ = self.falling
            pygame.draw.circle(screen, COLORS[self.turn], (cell_center(0, col)[0], y), RADIUS)

        # Winning line: white rings around the winning pieces
        if self.win_line:
            for row, col in self.win_line:
                pygame.draw.circle(screen, WHITE, cell_center(row, col), RADIUS, 5)


class Match:
    """AI 1 vs AI 2 for many games, no board drawn. One move is played per frame so
    the window stays responsive. Colours swap every game, and each pair of games
    starts from the same random opening, so neither AI gets an easier start."""

    def __init__(self, menu):
        self.menu = menu
        self.games = menu.values["Games"]
        self.names = {"AI 1": menu.ai_name("AI 1"), "AI 2": menu.ai_name("AI 2")}
        self.restart()

    def restart(self):
        self.wins = {"AI 1": 0, "AI 2": 0, "draw": 0}
        self.time = {"AI 1": 0.0, "AI 2": 0.0}    # seconds spent thinking
        self.moves = {"AI 1": 0, "AI 2": 0}
        self.played = 0
        self.new_game()

    def new_game(self):
        # AI 1 is Red in even games, Yellow in odd games
        red, yellow = ("AI 1", "AI 2") if self.played % 2 == 0 else ("AI 2", "AI 1")
        self.who = {PLAYER1: red, PLAYER2: yellow}
        self.players = {PLAYER1: self.menu.ai(red, PLAYER1), PLAYER2: self.menu.ai(yellow, PLAYER2)}
        self.board = create_board(ROWS, COLS)
        self.turn = PLAYER1
        self.opening = random.Random(self.played // 2)   # same opening for both games of a pair
        self.move_count = 0

    def done(self):
        return self.played >= self.games

    def click(self, x):
        pass

    def update(self):
        if self.done():
            return
        name = self.who[self.turn]
        if self.move_count < OPENING:
            col = self.opening.choice(legal_moves(self.board))
        else:
            start = pygame.time.get_ticks()
            col = self.players[self.turn].get_move([row[:] for row in self.board])
            self.time[name] += (pygame.time.get_ticks() - start) / 1000
            self.moves[name] += 1
        row = drop_piece(self.board, col, self.turn)
        self.move_count += 1

        if winning_line(self.board, (row, col), self.turn, N):
            self.wins[name] += 1
        elif is_draw(self.board):
            self.wins["draw"] += 1
        else:
            self.turn = 3 - self.turn
            return
        self.played += 1     # game over
        if not self.done():
            self.new_game()

    def draw_screen(self, screen, font):
        screen.fill(BLACK)
        status = "done" if self.done() else "playing..."
        lines = [(f"AI vs AI:  game {min(self.played + 1, self.games)} / {self.games}  {status}", WHITE), ("", WHITE)]
        for name, color in (("AI 1", COLORS[PLAYER1]), ("AI 2", COLORS[PLAYER2])):
            ms = 1000 * self.time[name] / max(1, self.moves[name])
            lines += [(f"{name}: {self.names[name]}", color),
                      (f"    wins {self.wins[name]}   ({ms:.0f} ms per move)", color)]
        lines += [(f"Draws: {self.wins['draw']}", WHITE), ("", WHITE)]
        if self.played:
            score = (self.wins["AI 1"] + 0.5 * self.wins["draw"]) / self.played
            lines.append((f"AI 1 score: {100 * score:.0f}%  (win 1, draw 0.5)", WHITE))
        lines.append(("R run again,  Esc menu", GREY))
        for i, (text, color) in enumerate(lines):
            screen.blit(font.render(text, True, color), (40, 50 + i * 50))


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption(f"Connect {N}")
    font = pygame.font.SysFont(None, 44)
    clock = pygame.time.Clock()
    menu = Menu()
    current = menu

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN and current is not menu:
                current.click(event.pos[0])
            if event.type == pygame.KEYDOWN:
                if current is menu:
                    if event.key == pygame.K_RETURN:
                        current = menu.start()
                    else:
                        menu.key(event.key)
                elif event.key == pygame.K_r:
                    current.restart()
                elif event.key == pygame.K_ESCAPE:
                    current = menu

        if current is not menu:
            current.update()
        current.draw_screen(screen, font)
        pygame.display.flip()
        clock.tick(60)


if __name__ == "__main__":
    main()
