class GridBase:
    def __init__(self, grid_or_size):
        if isinstance(grid_or_size, list):
            self.grid = grid_or_size
        else:
            self.grid = [['?' for _ in range(grid_or_size)] for _ in range(grid_or_size)]
        self.height = len(self.grid)
        self.width = len(self.grid[0]) if self.height > 0 else 0
        self.size = self.height

    def __len__(self):
        return self.height

    def __getitem__(self, index):
        return self.grid[index]

    def __setitem__(self, index, value):
        self.grid[index] = value

    def is_in_bounds(self, r, c):
        return 0 <= r < self.height and 0 <= c < self.width

    def get_cell(self, r, c):
        return self.grid[r][c]

    def set_cell(self, r, c, value):
        self.grid[r][c] = value
