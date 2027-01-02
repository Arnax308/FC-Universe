"""Puts the best eleven of a group of players on the pitch."""

# name -> [(position, left %, top %)] on an upright pitch, attacking the top
FORMATIONS = {
    "4-3-3": [("GK", 50, 89), ("LB", 14, 69), ("CB", 37, 74), ("CB", 63, 74), ("RB", 86, 69), ("CM", 25, 47),
              ("CDM", 50, 54), ("CM", 75, 47), ("LW", 17, 22), ("ST", 50, 14), ("RW", 83, 22)],
    "4-2-3-1": [("GK", 50, 89), ("LB", 14, 69), ("CB", 37, 74), ("CB", 63, 74), ("RB", 86, 69), ("CDM", 34, 54),
                ("CDM", 66, 54), ("LM", 17, 33), ("CAM", 50, 35), ("RM", 83, 33), ("ST", 50, 14)],
    "4-4-2": [("GK", 50, 89), ("LB", 14, 69), ("CB", 37, 74), ("CB", 63, 74), ("RB", 86, 69), ("LM", 14, 42),
              ("CM", 38, 48), ("CM", 62, 48), ("RM", 86, 42), ("ST", 35, 16), ("ST", 65, 16)],
    "3-4-3": [("GK", 50, 89), ("CB", 22, 70), ("CB", 50, 69), ("CB", 78, 70), ("LM", 14, 45), ("CM", 38, 51),
              ("CM", 62, 51), ("RM", 86, 45), ("LW", 20, 21), ("ST", 50, 14), ("RW", 80, 21)],
    "3-5-2": [("GK", 50, 89), ("CB", 22, 70), ("CB", 50, 69), ("CB", 78, 70), ("LM", 13, 42), ("CDM", 34, 54),
              ("CAM", 50, 35), ("CDM", 66, 54), ("RM", 87, 42), ("ST", 35, 15), ("ST", 65, 15)],
}
LINES = ({"CB", "LB", "RB"}, {"CDM", "CM", "CAM"}, {"LM", "RM", "LW", "RW", "ST"})
TWINS = ({"LM", "LW"}, {"RM", "RW"}, {"CM", "CDM"}, {"CM", "CAM"})


def fit(spot: str, position: str | None, others: str | None) -> float:
    """How much of a player's worth counts in a spot: all of it in their own position."""
    if "GK" in (spot, position):
        return float(spot == position)
    if spot == position:
        return 1.0
    if any({spot, position} <= t for t in TWINS):
        return 0.95
    if spot in (others or "").replace(" ", "").split(","):
        return 0.8
    return 0.2 if any({spot, position} <= line for line in LINES) else 0.05


def assign(value: list[list[float]]) -> list[int | None]:
    """The column to give each row so that the values add up to the most (the Hungarian method).
    A row goes without when there are too few columns, or when nothing there is worth anything."""
    rows = len(value)
    wide = [list(r) + [0.0] * rows for r in value]  # a spare column for every row that may stay empty
    cols = len(value[0]) + rows if rows else 0
    top = max((max(r) for r in wide), default=0)
    u, v, taken, way = [0.0] * (rows + 1), [0.0] * (cols + 1), [0] * (cols + 1), [0] * (cols + 1)
    for i in range(1, rows + 1):
        taken[0], j0 = i, 0
        least, used = [float("inf")] * (cols + 1), [False] * (cols + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = taken[j0], float("inf"), 0
            for j in range(1, cols + 1):
                if not used[j]:
                    cost = top - wide[i0 - 1][j - 1] - u[i0] - v[j]
                    if cost < least[j]:
                        least[j], way[j] = cost, j0
                    if least[j] < delta:
                        delta, j1 = least[j], j
            for j in range(cols + 1):
                if used[j]:
                    u[taken[j]] += delta
                    v[j] -= delta
                else:
                    least[j] -= delta
            j0 = j1
            if not taken[j0]:
                break
        while j0:
            taken[j0] = taken[way[j0]]
            j0 = way[j0]
    out: list[int | None] = [None] * rows
    for j in range(1, cols + 1):
        if taken[j] and j <= cols - rows and value[taken[j] - 1][j - 1] > 0:
            out[taken[j] - 1] = j - 1
    return out


def line_up(players: list[tuple], spots: list[tuple[str, int, int]]) -> tuple[list, float]:
    """(player id or None for every spot, what the team is worth) from (id, points, position, other positions)."""
    worth = [[points * fit(spot, position, others) for _, points, position, others in players] for spot, *_ in spots]
    # Nobody outside a spot's own best eleven can make the team
    keep = sorted({i for row in worth for i in sorted(range(len(row)), key=lambda i: -row[i])[:len(spots)]})
    chosen = assign([[row[i] for i in keep] for row in worth]) if keep else [None] * len(spots)
    team = [None if c is None else keep[c] for c in chosen]
    return [None if i is None else players[i][0] for i in team], sum(worth[s][i] for s, i in enumerate(team) if i is not None)
