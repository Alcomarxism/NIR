from map.gridbase import GridBase
from map import maptools


class MemoryMap(GridBase):
    def __init__(self, size):
        super().__init__(size)
        self.markers = {}
        self.agents_positions = {}

    def get_frontier(self):
        return maptools.get_frontier(self.grid)

    def get_all_enemies(self, squad_name=None):
        result = []
        for name, info in self.agents_positions.items():
            if squad_name is not None and info["squad"] == squad_name:
                continue
            result.append((name, info["pos"]))
        return result

    def get_enemies_in_radius(self, pos, radius=None, squad_name=None):
        enemies = []
        if radius is None:
            radius = max(self.height, self.width)
        r, c = pos
        for name, info in self.agents_positions.items():
            er, ec = info["pos"]
            if abs(er - r) + abs(ec - c) <= radius:
                if squad_name is not None and info["squad"] == squad_name:
                    continue
                enemies.append((name, (er, ec)))
        return enemies

    def get_target(self):
        return maptools.get_target(self.grid)

    def get_view(self, pos, radius=None):
        return maptools.get_view(self.grid, pos, radius)

    def find_dangerous_cells(self, pos, radius=None):
        return maptools.find_dangerous_cells(self.grid, pos, radius)

    def update_from_gamemap(self, field, agent, radius, squads, step_num):
        r, c = agent.pos
        if radius is None:
            radius = max(self.height, self.width)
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
                    elif cell == "COVER":
                        self.grid[nr][nc] = "COVER"
                    else:
                        self.grid[nr][nc] = cell
                    self.markers[(nr, nc)] = step_num

        self.agents_positions = {}
        for sq_name, sq in squads.items():
            for ag in sq.agents:
                self.agents_positions[ag.name] = {
                    "pos": ag.pos,
                    "squad": sq_name,
                    "agent_class": ag.agent_class,
                    "hp": ag.hp,
                }

    def expire_markers(self, agents, step_num, max_age=2):
        for pos in list(self.markers):
            if step_num - self.markers[pos] > max_age:
                del self.markers[pos]

    def get_agents_positions(self):
        return dict(self.agents_positions)

    def get_allies_positions(self, squad_name):
        return {
            name: info for name, info in self.agents_positions.items()
            if info["squad"] == squad_name
        }

    def get_enemies_positions(self, squad_name):
        return {
            name: info for name, info in self.agents_positions.items()
            if info["squad"] != squad_name
        }

    def get_agent_pos(self, agent_name):
        info = self.agents_positions.get(agent_name)
        if info is None:
            return None
        return info["pos"]

    def is_agent_at(self, r, c, exclude_name=None):
        for name, info in self.agents_positions.items():
            if name == exclude_name:
                continue
            if info["pos"] == (r, c):
                return name
        return None

    def is_enemy_at(self, r, c, squad_name):
        for name, info in self.agents_positions.items():
            if info["squad"] != squad_name and info["pos"] == (r, c):
                return name
        return None

    def is_ally_at(self, r, c, squad_name):
        for name, info in self.agents_positions.items():
            if info["squad"] == squad_name and info["pos"] == (r, c):
                return name
        return None
