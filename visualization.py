import asyncio
import pygame
import textwrap

COLOR_FOG = (30, 30, 30)
COLOR_EMPTY = (230, 230, 230)
COLOR_WALL = (70, 70, 70)
COLOR_AGENT_RED = (255, 0, 0)
COLOR_AGENT_BLUE = (0, 0, 255)
COLOR_TARGET = (0,255,0)
COLOR_GRID = (180, 180, 180)
COLOR_FRONTIER = (255, 0, 0)
COLOR_TEXT_BG = (20, 20, 20)
COLOR_TEXT = (220, 220, 220)
COLOR_AGENT_TEXT = (255, 255, 255)

class Visualizator:

    def __init__(self, padding=20):
        self.padding = padding
        self.field_width = 400
        self.field_height = 400
        self.width = self.field_width * 4 + self.padding * 3
        self.height = self.field_height * 2 + self.padding
        
        pygame.init()
        pygame.font.init()
        self.font = pygame.font.SysFont("Consolas", 12)
        self.font_title = pygame.font.SysFont("Consolas", 14, bold=True)
        self.screen = pygame.display.set_mode((self.width, self.height))
        pygame.display.set_caption("Window")
        self.clock = pygame.time.Clock()

    def draw_agent(self, cell_size, agent_pos, color, offset_x=0, offset_y=0, label=""):
        agent_x = int(offset_x + agent_pos[1] * cell_size + cell_size // 2)
        agent_y = int(offset_y + agent_pos[0] * cell_size + cell_size // 2)
        radius = max(2, int(cell_size // 3))
        pygame.draw.circle(self.screen, color, (agent_x, agent_y), radius)
        if label:
            font_size = max(10, int(radius * 1.4))
            agent_font = pygame.font.SysFont("Consolas", font_size, bold=True)
            text_surface = agent_font.render(str(label)[:2], True, COLOR_AGENT_TEXT)
            text_rect = text_surface.get_rect(center=(agent_x, agent_y))
            self.screen.blit(text_surface, text_rect)

    def draw_field(self, sim, offset_x=0, offset_y=0):
        cell_size = self.field_width / len(sim.map)
        for r in range(len(sim.map)):
            for c in range(len(sim.map)):
                rect = pygame.Rect(offset_x + c * cell_size, offset_y + r * cell_size, cell_size, cell_size)
                cell_type = sim.map[r][c]
                if cell_type == 1:
                    pygame.draw.rect(self.screen, COLOR_WALL, rect)
                elif cell_type == "TARGET":
                    pygame.draw.rect(self.screen, COLOR_TARGET, rect)
                else:
                    pygame.draw.rect(self.screen, COLOR_EMPTY, rect)
                pygame.draw.rect(self.screen, COLOR_GRID, rect, 1)
        for cls,pos in sim.squads['RED'].get_agents_pos():
            class_label = "R" if cls== "Recon" else "A" if cls == "Assault" else "М" if cls == "Medic" else "" 
            self.draw_agent(cell_size, pos, COLOR_AGENT_RED, offset_x, offset_y, class_label)
        for cls,pos in sim.squads['BLUE'].get_agents_pos():
            class_label = "R" if cls== "Recon" else "A" if cls == "Assault" else "М" if cls == "Medic" else "" 
            self.draw_agent(cell_size, pos, COLOR_AGENT_BLUE, offset_x, offset_y, class_label)

    def draw_memory(self, memory, offset_x=0, offset_y=0, ally_color=COLOR_AGENT_RED, enemy_color=COLOR_AGENT_BLUE, medic_positions=None):
        cell_size = self.field_width / len(memory)
        medic_positions = medic_positions or set()
        for r in range(len(memory)):
            for c in range(len(memory)):
                rect = pygame.Rect(offset_x + c * cell_size, offset_y + r * cell_size, cell_size, cell_size)
                cell_type = memory[r][c]
                if cell_type == "?":
                    pygame.draw.rect(self.screen, COLOR_FOG, rect)
                elif cell_type == "WALL":
                    pygame.draw.rect(self.screen, COLOR_WALL, rect)
                elif cell_type == "TARGET":
                    pygame.draw.rect(self.screen, COLOR_TARGET, rect)
                elif cell_type == "ENEMY":
                    pygame.draw.rect(self.screen, COLOR_EMPTY, rect)
                    self.draw_agent(cell_size, (r, c), enemy_color, offset_x, offset_y)
                elif cell_type == "ALLY":
                    pygame.draw.rect(self.screen, COLOR_EMPTY, rect)
                    label = "М" if (r, c) in medic_positions else ""
                    self.draw_agent(cell_size, (r, c), ally_color, offset_x, offset_y, label)
                else:
                    pygame.draw.rect(self.screen, COLOR_EMPTY, rect)
                pygame.draw.rect(self.screen, COLOR_GRID, rect, 1)


    def draw_text_panel(self, title, lines, offset_x=0, offset_y=0, title_color=COLOR_TEXT):
        panel_rect = pygame.Rect(offset_x, offset_y, self.field_width, self.field_height)
        pygame.draw.rect(self.screen, COLOR_TEXT_BG, panel_rect)
        pygame.draw.rect(self.screen, COLOR_GRID, panel_rect, 1)
        self.screen.set_clip(panel_rect)
        padding_internal = 8
        line_height = 16
        title_surface = self.font_title.render(title, True, title_color)
        self.screen.blit(title_surface, (offset_x + padding_internal, offset_y + padding_internal))
        char_width = self.font.size("A")[0] or 7
        max_chars_per_line = max(1, (self.field_width - padding_internal * 2) // char_width)
        wrapped_lines = []
        for line in lines or []:
            wrapped = textwrap.wrap(str(line), width=max_chars_per_line)
            wrapped_lines.extend(wrapped if wrapped else [""])
        max_visible_lines = (self.field_height - padding_internal * 2 - line_height - 5) // line_height
        visible_lines = wrapped_lines[-max_visible_lines:]
        for i, line_text in enumerate(visible_lines):
            text_surface = self.font.render(line_text, True, COLOR_TEXT)
            self.screen.blit(text_surface, (offset_x + padding_internal, offset_y + padding_internal + line_height + 5 + i * line_height))
        self.screen.set_clip(None)

    def render(self, sim):
        self.screen.fill((10, 10, 10))
        col0 = 0
        col1 = self.field_width + self.padding
        col2 = (self.field_width + self.padding) * 2
        col3 = (self.field_width + self.padding) * 3
        row0 = 0
        row1 = self.field_height + self.padding
        self.draw_field(sim, offset_x=col0, offset_y=row0)
        red_medics = {ag.pos for ag in sim.squads['RED'].agents if ag.agent_class == "Medic"}
        blue_medics = {ag.pos for ag in sim.squads['BLUE'].agents if ag.agent_class == "Medic"}
        self.draw_memory(sim.squads['RED'].map, offset_x=col1, offset_y=row0, ally_color=COLOR_AGENT_RED, enemy_color=COLOR_AGENT_BLUE, medic_positions=red_medics)
        self.draw_memory(sim.squads['BLUE'].map, offset_x=col0, offset_y=row1, ally_color=COLOR_AGENT_BLUE, enemy_color=COLOR_AGENT_RED, medic_positions=blue_medics)
        self.draw_text_panel("RED Squad", sim.squads['RED'].get_logs(), offset_x=col2, offset_y=row0, title_color=COLOR_AGENT_RED)
        self.draw_text_panel("BLUE Squad", sim.squads['BLUE'].get_logs(), offset_x=col2, offset_y=row1, title_color=COLOR_AGENT_BLUE)
        self.draw_text_panel("Метрики RED",  sim.squads['RED'].metrics_collector.get_text_metrics(), offset_x=col3, offset_y=row0, title_color=COLOR_AGENT_RED)
        self.draw_text_panel("Метрики BLUE", sim.squads['BLUE'].metrics_collector.get_text_metrics(), offset_x=col3, offset_y=row1, title_color=COLOR_AGENT_BLUE)
        pygame.display.flip()

    async def run_async_visualization(self, sim):
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
            self.render(sim)
            if getattr(sim, "is_finished", False):
                running = False
            await asyncio.sleep(0)
            self.clock.tick(60)