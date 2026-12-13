from map.gridbase import GridBase
from map import maptools


class MemoryMap(GridBase):
    def __init__(self, size):
        super().__init__(size)
        self.markers = {}

    def get_frontier(self):
        return maptools.get_frontier(self.grid)

    def get_all_enemies(self):
        return maptools.get_all_enemies(self.grid)

    def get_enemies_in_radius(self, pos, radius):
        return maptools.get_enemies_in_radius(self.grid, pos, radius)

    def get_target(self):
        return maptools.get_target(self.grid)

    def get_view(self, pos, radius):
        return maptools.get_view(self.grid, pos, radius)

    def find_dangerous_cells(self, pos, radius):
        return maptools.find_dangerous_cells(self.grid, pos, radius)

    def update_from_gamemap(self, field, agent, radius, squads, step_num):
        r, c = agent.pos
        for dr in range(-radius, radius + 1):
            for dc in range(-radius, radius + 1):
                if dr * dr + dc * dc > radius * radius:
                    continue
                nr, nc = r + dr, c + dc
                if not self.is_in_bounds(nr, nc):
                    continue
                if field.has_line_of_sight(r, c, nr, nc):
                    cell = field.get_cell(nr, nc)
                    if cell == "DOOR":
                        self.grid[nr][nc] = "DOOR"
                    elif cell == "WALL":
                        self.grid[nr][nc] = "WALL"
                    elif cell == "EMPTY":
                        self.grid[nr][nc] = "EMPTY"
                    else:
                        self.grid[nr][nc] = cell
                    for sq in squads:
                        for ag in squads[sq].agents:
                            if ag.pos[0] == nr and ag.pos[1] == nc:
                                if cell == "TARGET" or cell == "WALL":
                                    continue
                                if sq == agent.squad.squad_name:
                                    self.grid[ag.pos[0]][ag.pos[1]] = "ALLY"
                                else:
                                    self.grid[ag.pos[0]][ag.pos[1]] = "ENEMY"
                                self.markers[(nr, nc)] = step_num

    def expire_markers(self, agents, step_num, max_age=2):
        for pos in list(self.markers):
            if step_num - self.markers[pos] > max_age:
                r, c = pos
                agent_here = any(ag.pos == pos for ag in agents)
                if not agent_here and self.grid[r][c] in ("ENEMY", "ALLY"):
                    self.grid[r][c] = "EMPTY"
                del self.markers[pos]
