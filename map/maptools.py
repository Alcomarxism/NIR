from collections import deque

_bfs_path_calls = 0


def reset_pathfinding_calls():
    global _bfs_path_calls
    _bfs_path_calls = 0


def get_pathfinding_calls():
    global _bfs_path_calls
    return _bfs_path_calls


def get_frontier(mp):
    frontier = []
    directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    for i in range(len(mp)):
        for j in range(len(mp)):
            if mp[i][j] == 'EMPTY':
                has_unknown_neighbor = False
                for di, dj in directions:
                    ni, nj = i + di, j + dj
                    if 0 <= ni < len(mp) and 0 <= nj < len(mp[0]):
                        if mp[ni][nj] == '?':
                            has_unknown_neighbor = True
                            break
                if has_unknown_neighbor:
                    frontier.append((i, j))
    return frontier

def get_enemies_in_radius(mp, pos, radius=None):
    enemies = []
    r, c = pos
    if radius is None:
        radius = max(len(mp), len(mp[0]))
    for dr in range(-radius, radius + 1):
        for dc in range(-radius, radius + 1):
            nr, nc = r + dr, c + dc
            if 0 <= nr < len(mp) and 0 <= nc < len(mp):
                if mp[nr][nc] == 'ENEMY':
                    enemies.append((nr, nc))
    return enemies

def get_target(mp):
    for i in range(len(mp)):
        for j in range(len(mp)):
            if mp[i][j] == "TARGET":
                return (i, j)
    return None

def get_view(mp, pos, radius=None):
    r, c = pos
    if radius is None:
        radius = max(len(mp), len(mp[0]))
    view = {}
    for dr in range(-radius, radius + 1):
        for dc in range(-radius, radius + 1):
            nr, nc = r + dr, c + dc
            if 0 <= nr < len(mp) and 0 <= nc < len(mp):
                view[f"[{nr},{nc}]"] = mp[nr][nc]
    return view

def find_dangerous_cells(mp, pos, radius=None):
    r, c = pos
    if radius is None:
        radius = max(len(mp), len(mp[0]))
    enemy_positions = get_enemies_in_radius(mp, pos, radius)
    dangerous = {}
    for dr in range(-radius, radius + 1):
        for dc in range(-radius, radius + 1):
            nr, nc = r + dr, c + dc
            if 0 <= nr < len(mp) and 0 <= nc < len(mp):
                cell_type = mp[nr][nc]
                if cell_type == "WALL" or cell_type == "?":
                    continue
                dg = 0
                for er, ec in enemy_positions:
                    if has_line_of_sight(mp, nr, nc, er, ec):
                        dist = abs(nr - er) + abs(nc - ec)
                        dg += 1 / (dist + 1)
                dangerous[f"[{nr},{nc}]"] = dg
    return dangerous

def bfs_path(map, start, target, blocked=None):
    global _bfs_path_calls
    _bfs_path_calls += 1
    if blocked is None:
        blocked = set()
    if start == target:
        return []

    rows = len(map)
    cols = len(map[0]) if rows > 0 else 0
    sr, sc = start
    gr, gc = target

    if not (0 <= sr < rows and 0 <= sc < cols and 0 <= gr < rows and 0 <= gc < cols):
        return []

    queue = deque([(sr, sc)])
    came_from = {(sr, sc): None}
    directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]

    while queue:
        r, c = queue.popleft()
        if (r, c) == (gr, gc):
            break

        for dr, dc in directions:
            nr, nc = r + dr, c + dc
            if not (0 <= nr < rows and 0 <= nc < cols):
                continue
            if (nr, nc) in came_from:
                continue
            if (nr, nc) in blocked and (nr, nc) != (gr, gc):
                continue
            cell = map[nr][nc]
            if (nr, nc) == (gr, gc) or cell in ("EMPTY", "TARGET"):
                came_from[(nr, nc)] = (r, c)
                queue.append((nr, nc))

    if (gr, gc) not in came_from:
        return []

    path = []
    curr = (gr, gc)
    while curr != (sr, sc):
        path.append(curr)
        curr = came_from[curr]
    path.reverse()
    return path

def has_line_of_sight(grid, r0, c0, r1, c1):
    dr = abs(r1 - r0)
    dc = abs(c1 - c0)
    sr = 1 if r0 < r1 else -1
    sc = 1 if c0 < c1 else -1
    err = dr - dc
    curr_r, curr_c = r0, c0
    while True:
        if curr_r == r1 and curr_c == c1:
            return True
        if (curr_r, curr_c) != (r0, c0) and grid[curr_r][curr_c] in ("WALL", "DOOR"):
            return False
        e2 = 2 * err
        if e2 > -dc:
            err -= dc
            curr_r += sr
        if e2 < dr:
            err += dr
            curr_c += sc
    return False
