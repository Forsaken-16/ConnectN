"""
ui.py - The game window. Run:  python ui.py

A menu opens first where you choose the mode:
    Human vs Human, Human vs AI, AI vs Human, AI vs AI (watch),
    or Arena (many AI vs AI games played in the background, with results).

Menu:     Up/Down pick a setting, Left/Right (or click < >) change it, Enter/Start to begin.
Game:     click a column to drop a piece, R restarts, Esc goes back to the menu.
Arena:    R runs again, Esc cancels / goes back to the menu.
"""

import os
import sys
from multiprocessing import Pool

import pygame

import arena
import game
import players

# ---- Default settings (all can be changed in the menu) ----
ROWS = 6
COLS = 7
N = 4
DEFAULTS = {
    "mode": "Human vs AI",
    "red": "frames", "red_depth": 5,          # Red moves first
    "yellow": "frames", "yellow_depth": 5,
    "games": 20, "opening": 2,                # arena only
    "rows": ROWS, "cols": COLS, "n": N,
}

MODES = ["Human vs Human", "Human vs AI", "AI vs Human", "AI vs AI (watch)", "Arena"]
AI_TYPES = list(players.HEURISTICS) + ["random"]

MENU_W, MENU_H = 640, 720
TOP = 60               # space for the text at the top of the game screen

BLUE = (30, 90, 200)
BLACK = (20, 20, 30)
PANEL = (38, 40, 56)
GREY = (140, 140, 160)
WHITE = (255, 255, 255)
GREEN = (60, 190, 110)
COLORS = {game.PLAYER1: (220, 50, 50), game.PLAYER2: (240, 210, 40)}
NAMES = {game.PLAYER1: "Red", game.PLAYER2: "Yellow"}


def red_is_ai(mode):
    return mode in ("AI vs Human", "AI vs AI (watch)", "Arena")


def yellow_is_ai(mode):
    return mode in ("Human vs AI", "AI vs AI (watch)", "Arena")


def player_class(kind, depth):
    return arena.make_player(kind, depth)


# ------------------------------------------------------------------ menu

class Menu:
    # (key, label, choices, shown when)
    OPTIONS = [
        ("mode", "Mode", MODES, lambda s: True),
        ("red", "Red AI", AI_TYPES, lambda s: red_is_ai(s["mode"])),
        ("red_depth", "Red depth", list(range(1, 10)),
         lambda s: red_is_ai(s["mode"]) and s["red"] != "random"),
        ("yellow", "Yellow AI", AI_TYPES, lambda s: yellow_is_ai(s["mode"])),
        ("yellow_depth", "Yellow depth", list(range(1, 10)),
         lambda s: yellow_is_ai(s["mode"]) and s["yellow"] != "random"),
        ("games", "Games", [2, 10, 20, 50, 100, 200, 500, 1000], lambda s: s["mode"] == "Arena"),
        ("opening", "Random opening moves", list(range(0, 9)), lambda s: s["mode"] == "Arena"),
        ("rows", "Rows", list(range(4, 11)), lambda s: True),
        ("cols", "Columns", list(range(4, 13)), lambda s: True),
        ("n", "Connect", list(range(3, 7)), lambda s: True),
    ]

    def __init__(self, settings):
        self.s = settings
        self.selected = 0
        self.hitboxes = []     # (rect, action) filled in while drawing

    def visible(self):
        return [o for o in self.OPTIONS if o[3](self.s)]

    def change(self, key, step):
        choices = next(o[2] for o in self.OPTIONS if o[0] == key)
        i = choices.index(self.s[key]) if self.s[key] in choices else 0
        self.s[key] = choices[(i + step) % len(choices)]

    def key(self, k):
        """Returns "start" when the player wants to begin."""
        rows = self.visible()
        self.selected = min(self.selected, len(rows))   # last index = Start button
        if k == pygame.K_UP:
            self.selected = (self.selected - 1) % (len(rows) + 1)
        elif k == pygame.K_DOWN:
            self.selected = (self.selected + 1) % (len(rows) + 1)
        elif k in (pygame.K_LEFT, pygame.K_RIGHT) and self.selected < len(rows):
            self.change(rows[self.selected][0], -1 if k == pygame.K_LEFT else 1)
        elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            return "start"

    def click(self, pos):
        for rect, action in self.hitboxes:
            if rect.collidepoint(pos):
                if action == "start":
                    return "start"
                key, step = action
                self.change(key, step)
                return None

    def draw(self, screen, fonts):
        big, font, small = fonts
        screen.fill(BLACK)
        title = big.render("Connect N", True, WHITE)
        screen.blit(title, title.get_rect(center=(MENU_W // 2, 50)))

        self.hitboxes = []
        rows = self.visible()
        self.selected = min(self.selected, len(rows))
        y = 110
        for i, (key, label, _, _) in enumerate(rows):
            row_rect = pygame.Rect(30, y, MENU_W - 60, 44)
            pygame.draw.rect(screen, PANEL if i != self.selected else (60, 64, 92),
                             row_rect, border_radius=8)
            color = COLORS[game.PLAYER1] if key.startswith("red") else \
                COLORS[game.PLAYER2] if key.startswith("yellow") else WHITE
            text = font.render(label, True, color)
            screen.blit(text, text.get_rect(midleft=(row_rect.x + 16, row_rect.centery)))

            value = font.render(str(self.s[key]), True, WHITE)
            vx = row_rect.right - 130
            screen.blit(value, value.get_rect(center=(vx, row_rect.centery)))
            left = pygame.Rect(vx - 115, y, 40, 44)
            right = pygame.Rect(row_rect.right - 44, y, 40, 44)
            for rect, sym, step in ((left, "<", -1), (right, ">", 1)):
                arrow = font.render(sym, True, GREY)
                screen.blit(arrow, arrow.get_rect(center=rect.center))
                self.hitboxes.append((rect, (key, step)))
            y += 52

        start = pygame.Rect(MENU_W // 2 - 100, y + 20, 200, 54)
        selected = self.selected == len(rows)
        pygame.draw.rect(screen, GREEN, start, border_radius=10)
        if selected:
            pygame.draw.rect(screen, WHITE, start, 3, border_radius=10)
        label = font.render("Start", True, BLACK)
        screen.blit(label, label.get_rect(center=start.center))
        self.hitboxes.append((start, "start"))

        hint = small.render("Up/Down select  -  Left/Right change  -  Enter start",
                            True, GREY)
        screen.blit(hint, hint.get_rect(center=(MENU_W // 2, MENU_H - 25)))


# ------------------------------------------------------------------ game

class Game:
    def __init__(self, settings):
        s = settings
        self.rows, self.cols, self.n = s["rows"], s["cols"], s["n"]
        self.cell = max(40, min(90, 1000 // self.cols, 800 // (self.rows + 1)))
        self.radius = int(self.cell * 0.42)
        self.width = max(self.cols * self.cell, 420)
        self.height = TOP + (self.rows + 1) * self.cell   # +1 row for the hovering piece
        self.x0 = (self.width - self.cols * self.cell) // 2

        red = player_class(s["red"], s["red_depth"]) if red_is_ai(s["mode"]) else players.HumanPlayer
        yellow = player_class(s["yellow"], s["yellow_depth"]) if yellow_is_ai(s["mode"]) \
            else players.HumanPlayer
        self.players = {game.PLAYER1: red(game.PLAYER1, self.n),
                        game.PLAYER2: yellow(game.PLAYER2, self.n)}
        self.labels = {p: NAMES[p] if pl.is_human else
                       f"{NAMES[p]} ({getattr(pl, 'name', 'random')})"
                       for p, pl in self.players.items()}
        self.restart()

    def size(self):
        return self.width, self.height

    def cell_center(self, row, col):
        """Pixel position of a board cell (row -1 is the hover row above the board)."""
        return (self.x0 + col * self.cell + self.cell // 2,
                TOP + (row + 1) * self.cell + self.cell // 2)

    def restart(self):
        self.board = game.create_board(self.rows, self.cols)
        self.turn = game.PLAYER1
        self.winner = None
        self.win_line = None
        self.tied = False
        self.falling = None   # the piece currently falling: [col, y, speed]
        self.wait_until = 0   # small pause before the computer moves

    def is_over(self):
        return self.winner is not None or self.tied

    def start_drop(self, col):
        if col in game.legal_moves(self.board):
            self.falling = [col, self.cell_center(-1, col)[1], 0]

    def mouse_col(self, x):
        return (x - self.x0) // self.cell

    def click(self, pos):
        if not self.is_over() and self.falling is None and self.players[self.turn].is_human:
            self.start_drop(self.mouse_col(pos[0]))

    def key(self, k):
        if k == pygame.K_r:
            self.restart()

    def update(self):
        # Animate the falling piece (it speeds up like gravity).
        if self.falling:
            col, y, speed = self.falling
            speed += 2 * self.cell / 90
            y += speed
            target_row = max(r for r in range(self.rows) if self.board[r][col] == game.EMPTY)
            if y >= self.cell_center(target_row, col)[1]:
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
        row = game.drop_piece(self.board, col, self.turn)
        self.win_line = game.winning_line(self.board, (row, col), self.turn, self.n)
        if self.win_line:
            self.winner = self.turn
        elif game.is_draw(self.board):
            self.tied = True
        else:
            self.turn = game.PLAYER2 if self.turn == game.PLAYER1 else game.PLAYER1

    def draw(self, screen, fonts):
        _, font, small = fonts
        screen.fill(BLACK)

        # Text at the top
        if self.winner:
            text, color = f"{self.labels[self.winner]} wins!", COLORS[self.winner]
        elif self.tied:
            text, color = "Draw!", WHITE
        else:
            text, color = f"{self.labels[self.turn]}'s turn", COLORS[self.turn]
        label = font.render(text, True, color)
        screen.blit(label, label.get_rect(center=(self.width // 2, TOP // 2 - 6)))
        hint = small.render("R restart  -  Esc menu", True, GREY)
        screen.blit(hint, hint.get_rect(center=(self.width // 2, TOP - 10)))

        # Piece hovering above the column under the mouse
        if not self.is_over() and self.falling is None and self.players[self.turn].is_human:
            col = self.mouse_col(pygame.mouse.get_pos()[0])
            if 0 <= col < self.cols:
                pygame.draw.circle(screen, COLORS[self.turn], self.cell_center(-1, col), self.radius)

        # Board and pieces
        pygame.draw.rect(screen, BLUE, (self.x0, TOP + self.cell,
                                        self.cols * self.cell, self.rows * self.cell))
        for row in range(self.rows):
            for col in range(self.cols):
                piece = self.board[row][col]
                color = COLORS[piece] if piece else BLACK
                pygame.draw.circle(screen, color, self.cell_center(row, col), self.radius)

        # Falling piece (drawn after the board so it stays visible)
        if self.falling:
            col, y, _ = self.falling
            pygame.draw.circle(screen, COLORS[self.turn],
                               (self.cell_center(0, col)[0], y), self.radius)

        # Winning line: white rings around the winning pieces
        if self.win_line:
            for row, col in self.win_line:
                pygame.draw.circle(screen, WHITE, self.cell_center(row, col), self.radius, 5)


# ------------------------------------------------------------------ arena

class ArenaRun:
    """Plays many AI vs AI games in worker processes (see arena.py) and shows the results.
    A = the "Red AI" setting, B = the "Yellow AI" setting; colours swap every game."""

    def __init__(self, settings):
        self.s = settings
        self.a_spec = (settings["red"], settings["red_depth"])
        self.b_spec = (settings["yellow"], settings["yellow_depth"])
        self.a_name = "A  " + arena.spec_name(self.a_spec)
        self.b_name = "B  " + arena.spec_name(self.b_spec)
        self.pool = None
        self.start()

    def size(self):
        return MENU_W, MENU_H

    def start(self):
        self.stop()
        s = self.s
        self.results, self.errors = [], []
        self.seed = int.from_bytes(os.urandom(4), "little") >> 2
        self.started = pygame.time.get_ticks()
        self.elapsed = 0
        jobs = [(i, self.a_spec, self.b_spec, s["rows"], s["cols"], s["n"], s["opening"], self.seed)
                for i in range(s["games"])]
        self.pool = Pool(max(1, min(os.cpu_count() or 1, len(jobs))))
        for job in jobs:
            # Callbacks run in a pool thread; list.append is thread-safe.
            self.pool.apply_async(arena.run_one, (job,), callback=self.results.append,
                                  error_callback=lambda e: self.errors.append(repr(e)))
        self.pool.close()

    def stop(self):
        if self.pool is not None:
            self.pool.terminate()
            self.pool.join()
            self.pool = None

    def done(self):
        return len(self.results) + len(self.errors) >= self.s["games"]

    def key(self, k):
        if k == pygame.K_r:
            self.start()

    def click(self, pos):
        pass

    def update(self):
        if self.pool is not None:
            if self.done():
                self.pool.join()
                self.pool = None
            else:
                self.elapsed = (pygame.time.get_ticks() - self.started) / 1000

    def draw(self, screen, fonts):
        big, font, small = fonts
        screen.fill(BLACK)
        title = big.render("Arena", True, WHITE)
        screen.blit(title, title.get_rect(center=(MENU_W // 2, 45)))
        s = self.s
        sub = small.render(f"{s['rows']}x{s['cols']} board, connect {s['n']}, "
                           f"{s['opening']} random opening moves, seed {self.seed}", True, GREY)
        screen.blit(sub, sub.get_rect(center=(MENU_W // 2, 85)))

        # Progress bar
        total = s["games"]
        played = len(self.results)
        bar = pygame.Rect(40, 110, MENU_W - 80, 26)
        pygame.draw.rect(screen, PANEL, bar, border_radius=6)
        fill = bar.copy()
        fill.width = int(bar.width * played / total)
        if fill.width:
            pygame.draw.rect(screen, GREEN, fill, border_radius=6)
        status = "done" if self.done() else "playing..."
        p = small.render(f"{played} / {total} games  -  {self.elapsed:.1f}s  -  {status}",
                         True, WHITE)
        screen.blit(p, p.get_rect(center=bar.center))

        y = 160
        summary = arena.summarize(list(self.results))
        if summary:
            # Table
            cols_x = [40, 300, 390, 480, 570]
            heads = ["", "wins", "win %", "as Red", "as Yel"]
            for x, h in zip(cols_x, heads):
                t = small.render(h, True, GREY)
                screen.blit(t, t.get_rect(topright=(x + 40, y)) if h else (x, y))
            y += 30
            n = summary["total"]
            table = [
                (self.a_name, summary["a_wins"], summary["a_red"], summary["a_yellow"]),
                (self.b_name, summary["b_wins"], summary["b_red"], summary["b_yellow"]),
                ("draws", summary["draws"], None, None),
            ]
            for name, wins, as_red, as_yel in table:
                cells = [name, str(wins), f"{100 * wins / n:.1f}%",
                         "" if as_red is None else str(as_red),
                         "" if as_yel is None else str(as_yel)]
                for i, (x, c) in enumerate(zip(cols_x, cells)):
                    t = font.render(c, True, WHITE)
                    screen.blit(t, (x, y) if i == 0 else t.get_rect(topright=(x + 40, y)))
                y += 42

            y += 10
            lines = [
                f"avg game length: {summary['avg_len']:.1f} moves",
                f"avg think time per move:  A {summary['a_ms']:.1f} ms,  B {summary['b_ms']:.1f} ms",
                f"A's score (win=1, draw=0.5): {100 * summary['score']:.1f}%",
                f"95% CI: {100 * summary['lo']:.1f}% - {100 * summary['hi']:.1f}%",
            ]
            for line in lines:
                t = small.render(line, True, WHITE)
                screen.blit(t, (40, y))
                y += 30

            if self.done():
                y += 15
                v = arena.verdict(summary, self.a_name, self.b_name)
                t = font.render("Verdict:", True, GREEN)
                screen.blit(t, (40, y))
                t = small.render(v, True, WHITE)
                screen.blit(t, (40, y + 38))
                y += 70

        for err in self.errors[:3]:
            t = small.render(f"error: {err[:70]}", True, COLORS[game.PLAYER1])
            screen.blit(t, (40, y))
            y += 26

        hint = small.render("A plays Red in even games, Yellow in odd games  -  "
                            "R run again  -  Esc menu", True, GREY)
        screen.blit(hint, hint.get_rect(center=(MENU_W // 2, MENU_H - 25)))


# ------------------------------------------------------------------ main loop

def main():
    pygame.init()
    pygame.display.set_caption("Connect N")
    screen = pygame.display.set_mode((MENU_W, MENU_H))
    fonts = (pygame.font.SysFont(None, 64), pygame.font.SysFont(None, 40),
             pygame.font.SysFont(None, 26))
    clock = pygame.time.Clock()
    settings = dict(DEFAULTS)
    menu = Menu(settings)
    current = menu

    def go_to(scene):
        nonlocal current, screen
        if isinstance(current, ArenaRun):
            current.stop()
        current = scene
        size = scene.size() if scene is not menu else (MENU_W, MENU_H)
        if screen.get_size() != size:
            screen = pygame.display.set_mode(size)

    def start_selected():
        if settings["n"] > max(settings["rows"], settings["cols"]):
            settings["n"] = max(settings["rows"], settings["cols"])
        go_to(ArenaRun(dict(settings)) if settings["mode"] == "Arena" else Game(dict(settings)))

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                if isinstance(current, ArenaRun):
                    current.stop()
                pygame.quit()
                sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if current.click(event.pos) == "start":
                    start_selected()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE and current is not menu:
                    go_to(menu)
                elif current.key(event.key) == "start":
                    start_selected()

        if current is not menu:
            current.update()
        current.draw(screen, fonts)
        pygame.display.flip()
        clock.tick(60)


if __name__ == "__main__":
    main()
