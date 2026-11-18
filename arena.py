"""
arena.py - Play AI vs AI many times (no graphics) and see which AI is better.

Each AI is written as  heuristic:depth   (heuristics: frames, positional, threats)

Examples:
    python arena.py frames:5 threats:4
    python arena.py frames:4 positional:4 --games 200 --opening 2
    python arena.py threats:3 frames:3 --rows 6 --cols 7 --n 4 --workers 8

Fairness:
    - Colours are swapped every game, so each AI moves first in half the games.
    - Games come in pairs that start from the same random opening (--opening
      random moves), once with each AI as Red. Without random openings the
      games would mostly repeat, since the search is (nearly) deterministic.
"""

import argparse
import math
import os
import random
import time
from multiprocessing import Pool

import game
import players


def make_player(name, depth):
    """Player class from a (name, depth) spec. "random" plays random moves (depth ignored)."""
    if name == "random":
        return players.RandomPlayer
    return players.make_ai(name, depth)


def spec_name(spec):
    name, depth = spec
    return "random" if name == "random" else f"{name}@d{depth}"


def parse_ai(text):
    try:
        name, depth = text.split(":")
        make_player(name, int(depth))       # validates
        return name, int(depth)
    except ValueError as e:
        raise argparse.ArgumentTypeError(
            f"{text!r}: expected heuristic:depth with heuristic in "
            f"{list(players.HEURISTICS) + ['random']} and depth >= 1 ({e})")


def random_opening(rows, cols, n, moves, rng):
    """A list of `moves` random columns that doesn't end the game."""
    while True:
        board = game.create_board(rows, cols)
        opening, piece, ok = [], game.PLAYER1, True
        for _ in range(moves):
            legal = game.legal_moves(board)
            if not legal:
                ok = False
                break
            col = rng.choice(legal)
            row = game.drop_piece(board, col, piece)
            if game.winning_line(board, (row, col), piece, n):
                ok = False
                break
            opening.append(col)
            piece = 3 - piece
        if ok:
            return opening


def play_game(red_cls, yellow_cls, rows, cols, n, opening):
    """Play one game. Returns (winner piece or 0 for draw, number of moves, seconds per AI)."""
    board = game.create_board(rows, cols)
    ais = {game.PLAYER1: red_cls(game.PLAYER1, n), game.PLAYER2: yellow_cls(game.PLAYER2, n)}
    think = {game.PLAYER1: 0.0, game.PLAYER2: 0.0}
    turn, moves = game.PLAYER1, 0

    while True:
        if moves < len(opening):
            col = opening[moves]
        else:
            start = time.perf_counter()
            col = ais[turn].get_move([r[:] for r in board])
            think[turn] += time.perf_counter() - start
            if col not in game.legal_moves(board):
                name = getattr(ais[turn], "name", type(ais[turn]).__name__)
                raise RuntimeError(f"{name} played illegal column {col}")
        row = game.drop_piece(board, col, turn)
        moves += 1
        if game.winning_line(board, (row, col), turn, n):
            return turn, moves, think
        if game.is_draw(board):
            return 0, moves, think
        turn = 3 - turn


def run_one(job):
    """One game in a worker process. AIs are passed as (heuristic, depth) so they can be pickled."""
    i, a_spec, b_spec, rows, cols, n, opening_moves, seed = job
    a_cls, b_cls = make_player(*a_spec), make_player(*b_spec)
    rng = random.Random(seed + i // 2)          # both games of a pair share an opening
    opening = random_opening(rows, cols, n, opening_moves, rng)
    random.seed(seed * 1_000_003 + i)           # for the AI's random tie-breaks
    a_is_red = (i % 2 == 0)
    red, yellow = (a_cls, b_cls) if a_is_red else (b_cls, a_cls)
    winner, moves, think = play_game(red, yellow, rows, cols, n, opening)

    a_piece = game.PLAYER1 if a_is_red else game.PLAYER2
    if winner == 0:
        result = "draw"
    else:
        result = "A" if winner == a_piece else "B"
    return {"i": i, "a_is_red": a_is_red, "result": result, "moves": moves,
            "a_time": think[a_piece], "b_time": think[3 - a_piece]}


def summarize(results):
    """Totals for a list of run_one() results (works on a partial list too)."""
    def count(res, red=None):
        return sum(1 for r in results
                   if r["result"] == res and (red is None or r["a_is_red"] == red))

    total = len(results)
    if total == 0:
        return None
    a_w, b_w, d = count("A"), count("B"), count("draw")
    score = (a_w + 0.5 * d) / total     # win = 1, draw = 0.5
    se = math.sqrt(max(score * (1 - score), 1e-9) / total)   # 95% CI, normal approximation
    moves = sum(r["moves"] for r in results)
    half_moves = moves / 2                                     # roughly half the moves each
    return {
        "total": total, "a_wins": a_w, "b_wins": b_w, "draws": d,
        "a_red": count("A", True), "a_yellow": count("A", False),
        "b_red": count("B", False), "b_yellow": count("B", True),
        "score": score, "lo": max(score - 1.96 * se, 0), "hi": min(score + 1.96 * se, 1),
        "avg_len": moves / total,
        "a_ms": sum(r["a_time"] for r in results) / half_moves * 1000,
        "b_ms": sum(r["b_time"] for r in results) / half_moves * 1000,
    }


def verdict(s, a_name, b_name):
    if s["lo"] > 0.5:
        return f"{a_name} is better"
    if s["hi"] < 0.5:
        return f"{b_name} is better"
    return "no clear winner yet - try more games or more opening moves"


def main():
    p = argparse.ArgumentParser(description="Pit two Connect-N AIs against each other.")
    p.add_argument("ai_a", type=parse_ai, help="first AI, e.g. frames:5")
    p.add_argument("ai_b", type=parse_ai, help="second AI, e.g. threats:4")
    p.add_argument("-g", "--games", type=int, default=20, help="number of games (default 20)")
    p.add_argument("--rows", type=int, default=6)
    p.add_argument("--cols", type=int, default=7)
    p.add_argument("--n", type=int, default=4, help="how many in a row to win")
    p.add_argument("--opening", type=int, default=2,
                   help="random moves at the start of each game pair (default 2, 0 = none)")
    p.add_argument("--seed", type=int, default=None, help="random seed (for repeatable runs)")
    p.add_argument("--workers", type=int, default=os.cpu_count(),
                   help="games played in parallel (default: all CPU cores)")
    p.add_argument("-q", "--quiet", action="store_true", help="don't print each game")
    args = p.parse_args()

    a_name = "A = " + spec_name(args.ai_a)
    b_name = "B = " + spec_name(args.ai_b)
    seed = args.seed if args.seed is not None else random.randrange(1 << 30)
    print(f"{a_name}  vs  {b_name}")
    print(f"{args.games} games, {args.rows}x{args.cols} board, connect {args.n}, "
          f"{args.opening} random opening moves, seed {seed}\n")

    jobs = [(i, args.ai_a, args.ai_b, args.rows, args.cols, args.n, args.opening, seed)
            for i in range(args.games)]
    results = []
    start = time.perf_counter()
    with Pool(max(1, args.workers)) as pool:
        for r in pool.imap_unordered(run_one, jobs):
            results.append(r)
            if not args.quiet:
                red = "A" if r["a_is_red"] else "B"
                outcome = "draw" if r["result"] == "draw" else f"{r['result']} wins"
                print(f"  game {r['i'] + 1:4d}  (Red={red})  {outcome:7s} in {r['moves']} moves"
                      f"   [{len(results)}/{args.games}]")
    elapsed = time.perf_counter() - start

    # ---- Summary ----
    s = summarize(results)
    total = s["total"]
    print("\n" + "=" * 60)
    print(f"{'':22s}{'wins':>8s}{'win %':>9s}{'as Red':>10s}{'as Yellow':>11s}")
    print(f"{a_name:22s}{s['a_wins']:8d}{100 * s['a_wins'] / total:8.1f}%"
          f"{s['a_red']:10d}{s['a_yellow']:11d}")
    print(f"{b_name:22s}{s['b_wins']:8d}{100 * s['b_wins'] / total:8.1f}%"
          f"{s['b_red']:10d}{s['b_yellow']:11d}")
    print(f"{'draws':22s}{s['draws']:8d}{100 * s['draws'] / total:8.1f}%")
    print("=" * 60)
    print(f"avg game length: {s['avg_len']:.1f} moves, total time {elapsed:.1f}s")
    print(f"avg think time per move:  A {s['a_ms']:.1f} ms,  B {s['b_ms']:.1f} ms")
    print(f"\nA's score (win=1, draw=0.5): {100 * s['score']:.1f}%  "
          f"(95% CI {100 * s['lo']:.1f}% - {100 * s['hi']:.1f}%)")
    print(f"Verdict: {verdict(s, a_name, b_name)}")

if __name__ == "__main__":
    main()
