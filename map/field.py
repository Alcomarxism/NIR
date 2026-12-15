from map.gridbase import GridBase


def generate_field():
    field = [
        [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 3, 3, 3, 3, 2, 0, 0, 0, 0, 0, 0, 3, 0, 0, 0, 0, 2, 3, 3, 1],
        [1, 3, 3, 3, 3, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 3, 3, 1],
        [1, 3, 3, 3, 3, 2, 0, 0, 1, 1, 1, 2, 1, 1, 1, 1, 1, 1, 1, 2, 1],
        [1, 3, 3, 3, 3, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
        [1, 2, 1, 2, 1, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 1],
        [1, 0, 0, 0, 0, 1, 1, 1, 1, 2, 1, 1, 1, 2, 1, 1, 0, 0, 0, 0, 1],
        [1, 0, 0, 0, 0, 2, 3, 0, 0, 0, 0, 0, 0, 0, 3, 1, 0, 0, 0, 0, 1],
        [1, 0, 0, 0, 0, 1, 0, 0, 1, 1, 2, 1, 1, 0, 0, 1, 1, 1, 2, 1, 1],
        [1, 0, 3, 0, 0, 1, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 1],
        [1, 0, 0, 0, 0, 2, 0, 0, 2, 0, 4, 0, 2, 0, 0, 2, 0, 0, 0, 0, 1],
        [1, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1, 0, 0, 3, 0, 1],
        [1, 1, 2, 1, 1, 1, 0, 0, 1, 1, 2, 1, 1, 0, 0, 1, 0, 0, 0, 0, 1],
        [1, 0, 0, 0, 0, 1, 3, 0, 0, 0, 0, 0, 0, 0, 3, 2, 0, 0, 0, 0, 1],
        [1, 0, 3, 0, 0, 1, 1, 2, 1, 1, 1, 2, 1, 1, 1, 1, 0, 0, 0, 0, 1],
        [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 1, 2, 1, 2, 1],
        [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 3, 3, 3, 3, 1],
        [1, 2, 1, 1, 1, 1, 1, 1, 1, 2, 1, 1, 1, 0, 0, 2, 3, 3, 3, 3, 1],
        [1, 3, 3, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 3, 3, 3, 3, 1],
        [1, 3, 3, 2, 0, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0, 2, 3, 3, 3, 3, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
    ]
    return field


def _cell_to_text(cell):
    if cell == 0:
        return "EMPTY"
    if cell == 1:
        return "WALL"
    if cell == 2:
        return "DOOR"
    if cell == 3:
        return "COVER"
    if cell == 4:
        return "TARGET"
    return cell


class Field(GridBase):
    def __init__(self, grid=None):
        raw = generate_field() if grid is None else grid
        grid = [[_cell_to_text(cell) for cell in row] for row in raw]
        super().__init__(grid)

    def is_wall(self, r, c):
        return self.grid[r][c] == "WALL"

    def is_passable(self, r, c):
        return self.grid[r][c] not in ("WALL", "DOOR")

    def is_door(self, r, c):
        return self.grid[r][c] == "DOOR"

    def is_cover(self, r, c):
        return self.grid[r][c] == "COVER"

    def open_door(self, r, c):
        if self.is_door(r, c):
            self.grid[r][c] = "EMPTY"
            return True
        return False

    def find_target(self):
        for i in range(self.height):
            for j in range(self.width):
                if self.grid[i][j] == "TARGET":
                    return (i, j)
        return None

    def get_target(self):
        return self.find_target()

    def has_line_of_sight(self, r0, c0, r1, c1):
        from map import maptools
        return maptools.has_line_of_sight(self.grid, r0, c0, r1, c1)
