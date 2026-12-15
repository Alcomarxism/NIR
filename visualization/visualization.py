import asyncio
import pygame
import textwrap

COLOR_FOG = (128, 128, 128)
COLOR_EMPTY = (255, 255, 255)
COLOR_WALL = (0, 0, 0)
COLOR_DOOR = (139, 69, 19)
COLOR_COVER = (0, 128, 0)
COLOR_AGENT_RED = (255, 0, 0)
COLOR_AGENT_BLUE = (0, 0, 255)
COLOR_TARGET = (255, 215, 0)
COLOR_GRID = (100, 100, 100)
COLOR_TEXT_BG = (20, 20, 20)
COLOR_TEXT = (220, 220, 220)
COLOR_AGENT_TEXT = (255, 255, 255)
COLOR_SCROLLBAR_BG = (60, 60, 60)
COLOR_SCROLLBAR_THUMB = (150, 150, 150)
COLOR_SCROLLBAR_THUMB_HOVER = (200, 200, 200)

CELL_MIN = 20
CELL_MAX = 44
FIELD_MIN = 250
FIELD_MAX = 500
PADDING = 16
TOP_MARGIN_PX = 50
BOTTOM_MARGIN_PX = 20

DEFAULT_WIDTH = 1200
DEFAULT_HEIGHT = 800


def _clamp(value, vmin, vmax):
    return max(vmin, min(vmax, value))


class Visualizator:

    def __init__(self, sim=None):
        pygame.init()
        pygame.font.init()

        map_size = len(sim.map) if sim is not None else 15

        self.map_size = map_size
        self.padding = PADDING
        self.cell_size = CELL_MAX

        self.width = DEFAULT_WIDTH
        self.height = DEFAULT_HEIGHT

        self.screen = pygame.display.set_mode(
            (self.width, self.height),
            pygame.RESIZABLE,
        )
        pygame.display.set_caption("Squad Simulation — RED vs BLUE")
        self.clock = pygame.time.Clock()

        self.top_margin = TOP_MARGIN_PX
        self.bottom_margin = BOTTOM_MARGIN_PX
        self.scroll_offsets = {}

        self._recompute_fonts()
        self._recompute_layout(sim)

    def _recompute_fonts(self):
        cs = self.cell_size
        self.font = pygame.font.SysFont("Consolas", max(9, cs // 3))
        self.font_title = pygame.font.SysFont("Consolas", max(12, cs // 2), bold=True)

    def _recompute_layout(self, sim=None):
        avail_w = self.width - self.padding * 6
        avail_h = self.height - self.top_margin - self.bottom_margin

        field_max_w = int(avail_w * 0.35)
        field_w = _clamp(field_max_w, self.map_size * CELL_MIN, FIELD_MAX)
        cell = field_w // self.map_size
        cell = _clamp(cell, CELL_MIN, CELL_MAX)
        self.cell_size = cell
        self.field_width = cell * self.map_size
        self.field_height = self.field_width

        remaining_w = avail_w - self.field_width
        panel_w = max(150, remaining_w // 4)

        self.col0 = self.padding
        self.col1 = self.col0 + self.field_width + self.padding
        self.col2 = self.col1 + panel_w + self.padding
        self.col3 = self.col2 + panel_w + self.padding
        self.col4 = self.col3 + panel_w + self.padding

        self.row0 = self.top_margin
        self.row1 = self.field_height + self.padding + self.top_margin

        self.panel_width = panel_w
        self.panel_height = self.field_height

    def resize(self, new_w, new_h):
        self.width = new_w
        self.height = new_h
        self.screen = pygame.display.set_mode((self.width, self.height), pygame.RESIZABLE)
        self._recompute_layout()

    def draw_agent(self, agent_pos, color, offset_x=0, offset_y=0, label=""):
        agent_x = int(offset_x + agent_pos[1] * self.cell_size + self.cell_size // 2)
        agent_y = int(offset_y + agent_pos[0] * self.cell_size + self.cell_size // 2)
        radius = max(3, int(self.cell_size // 3))
        pygame.draw.circle(self.screen, color, (agent_x, agent_y), radius)
        pygame.draw.circle(self.screen, COLOR_AGENT_TEXT, (agent_x, agent_y), radius, 1)
        if label:
            font_size = max(10, int(radius * 1.6))
            agent_font = pygame.font.SysFont("Consolas", font_size, bold=True)
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                outline = agent_font.render(str(label)[:2], True, (0, 0, 0))
                orect = outline.get_rect(center=(agent_x + dx, agent_y + dy))
                self.screen.blit(outline, orect)
            text_surface = agent_font.render(str(label)[:2], True, COLOR_AGENT_TEXT)
            text_rect = text_surface.get_rect(center=(agent_x, agent_y))
            self.screen.blit(text_surface, text_rect)

    def draw_field(self, sim, offset_x=0, offset_y=0):
        cell_size = self.cell_size
        for r in range(len(sim.map)):
            for c in range(len(sim.map)):
                rect = pygame.Rect(offset_x + c * cell_size, offset_y + r * cell_size, cell_size, cell_size)
                cell_type = sim.map[r][c]
                if cell_type == "WALL":
                    pygame.draw.rect(self.screen, COLOR_WALL, rect)
                elif cell_type == "DOOR":
                    pygame.draw.rect(self.screen, COLOR_DOOR, rect)
                elif cell_type == "COVER":
                    pygame.draw.rect(self.screen, COLOR_COVER, rect)
                elif cell_type == "TARGET":
                    pygame.draw.rect(self.screen, COLOR_TARGET, rect)
                else:
                    pygame.draw.rect(self.screen, COLOR_EMPTY, rect)
                pygame.draw.rect(self.screen, COLOR_GRID, rect, 1)
        squad_keys = list(sim.squads.keys())
        red_key = squad_keys[0] if len(squad_keys) > 0 else 'RED'
        blue_key = squad_keys[1] if len(squad_keys) > 1 else 'BLUE'
        for cls, pos in sim.squads[red_key].get_agents_pos():
            class_label = "R" if cls == "Recon" else "A" if cls == "Assault" else "М" if cls == "Medic" else "С" if cls == "Commander" else "Е" if cls == "Engineer" else ""
            self.draw_agent(pos, COLOR_AGENT_RED, offset_x, offset_y, class_label)
        for cls, pos in sim.squads[blue_key].get_agents_pos():
            class_label = "R" if cls == "Recon" else "A" if cls == "Assault" else "М" if cls == "Medic" else "С" if cls == "Commander" else "Е" if cls == "Engineer" else ""
            self.draw_agent(pos, COLOR_AGENT_BLUE, offset_x, offset_y, class_label)

    def draw_memory(self, memory, offset_x=0, offset_y=0, ally_color=COLOR_AGENT_RED,
                    enemy_color=COLOR_AGENT_BLUE, medic_positions=None,
                    sim_agents=None):
        cell_size = self.cell_size
        medic_positions = medic_positions or set()
        sim_agents = sim_agents or []
        for r in range(len(memory)):
            for c in range(len(memory)):
                rect = pygame.Rect(offset_x + c * cell_size, offset_y + r * cell_size, cell_size, cell_size)
                cell_type = memory[r][c]
                if cell_type == "?":
                    pygame.draw.rect(self.screen, COLOR_FOG, rect)
                elif cell_type == "WALL":
                    pygame.draw.rect(self.screen, COLOR_WALL, rect)
                elif cell_type == "DOOR":
                    pygame.draw.rect(self.screen, COLOR_DOOR, rect)
                elif cell_type == "COVER":
                    pygame.draw.rect(self.screen, COLOR_COVER, rect)
                elif cell_type == "TARGET":
                    pygame.draw.rect(self.screen, COLOR_TARGET, rect)
                else:
                    pygame.draw.rect(self.screen, COLOR_EMPTY, rect)
                pygame.draw.rect(self.screen, COLOR_GRID, rect, 1)

    def _prepare_lines(self, lines, width):
        padding_internal = 8
        char_width = self.font.size("A")[0] or 7
        max_chars_per_line = max(1, (width - padding_internal * 2) // char_width)
        wrapped_lines = []
        for line in lines or []:
            wrapped = textwrap.wrap(str(line), width=max_chars_per_line)
            wrapped_lines.extend(wrapped if wrapped else [""])
        return wrapped_lines

    def draw_text_panel(self, title, lines, offset_x=0, offset_y=0, title_color=COLOR_TEXT,
                        width=None, height=None, panel_key="default"):
        width = width or self.panel_width
        height = height or self.panel_height
        panel_rect = pygame.Rect(offset_x, offset_y, width, height)
        pygame.draw.rect(self.screen, COLOR_TEXT_BG, panel_rect)
        pygame.draw.rect(self.screen, COLOR_GRID, panel_rect, 1)
        self.screen.set_clip(panel_rect)
        padding_internal = 8
        line_height = max(13, self.font.get_linesize() + 2)
        title_surface = self.font_title.render(title, True, title_color)
        self.screen.blit(title_surface, (offset_x + padding_internal, offset_y + padding_internal))

        wrapped_lines = self._prepare_lines(lines, width)
        total_line_height = line_height + 5
        content_top = offset_y + padding_internal + line_height + 5
        content_height = height - padding_internal * 2 - line_height - 5

        scroll = self.scroll_offsets.get(panel_key, 0)
        max_scroll = max(0, (len(wrapped_lines) * total_line_height) - content_height)
        scroll = _clamp(scroll, 0, max_scroll)
        self.scroll_offsets[panel_key] = scroll

        clip_rect = pygame.Rect(offset_x + padding_internal, content_top,
                                width - padding_internal * 2, content_height)
        self.screen.set_clip(clip_rect)

        start_line = int(scroll // total_line_height)
        start_offset = scroll % total_line_height
        y = content_top - start_offset
        for i in range(start_line, len(wrapped_lines)):
            if y > offset_y + height - padding_internal:
                break
            text_surface = self.font.render(wrapped_lines[i], True, COLOR_TEXT)
            self.screen.blit(text_surface, (offset_x + padding_internal, y))
            y += total_line_height
        self.screen.set_clip(None)

        if max_scroll > 0:
            scroll_x = offset_x + width - 12
            scroll_y = content_top
            scroll_h = content_height
            scroll_w = 10
            thumb_h = max(20, int(scroll_h * (content_height / (content_height + max_scroll))))
            thumb_y = scroll_y + int(scroll * (scroll_h - thumb_h) / max_scroll) if max_scroll > 0 else scroll_y

            mx, my = pygame.mouse.get_pos()
            thumb_rect = pygame.Rect(scroll_x, thumb_y, scroll_w, thumb_h)
            hovered = thumb_rect.collidepoint(mx, my)
            thumb_color = COLOR_SCROLLBAR_THUMB_HOVER if hovered else COLOR_SCROLLBAR_THUMB

            pygame.draw.rect(self.screen, COLOR_SCROLLBAR_BG,
                             pygame.Rect(scroll_x, scroll_y, scroll_w, scroll_h))
            pygame.draw.rect(self.screen, thumb_color, thumb_rect)

    def render(self, sim):
        self.screen.fill((10, 10, 10))

        f = self.field_width
        p = self.padding
        c0 = self.col0
        c1 = self.col1
        c2 = self.col2
        c3 = self.col3
        c4 = self.col4
        r0 = self.row0
        r1 = self.row1
        squad_keys = list(sim.squads.keys())

        self.draw_field(sim, offset_x=c0, offset_y=r0)
        red_key = squad_keys[0] if len(squad_keys) > 0 else 'RED'
        blue_key = squad_keys[1] if len(squad_keys) > 1 else 'BLUE'
        self.draw_memory(sim.squads[red_key].map, offset_x=c1, offset_y=r0,
                         ally_color=COLOR_AGENT_RED, enemy_color=COLOR_AGENT_BLUE,
                         medic_positions={ag.pos for ag in sim.squads[red_key].agents if ag.agent_class == "Medic"},
                         sim_agents=sim.squads[red_key].agents)
        self.draw_memory(sim.squads[blue_key].map, offset_x=c0, offset_y=r1,
                         ally_color=COLOR_AGENT_BLUE, enemy_color=COLOR_AGENT_RED,
                         medic_positions={ag.pos for ag in sim.squads[blue_key].agents if ag.agent_class == "Medic"},
                         sim_agents=sim.squads[blue_key].agents)
        self.draw_text_panel("Отряд " + red_key, sim.squads[red_key].get_logs(), offset_x=c2, offset_y=r0,
                             title_color=COLOR_AGENT_RED, width=self.panel_width,
                             panel_key="logs_red")
        self.draw_text_panel("Отряд " + blue_key, sim.squads[blue_key].get_logs(), offset_x=c2, offset_y=r1,
                             title_color=COLOR_AGENT_BLUE, width=self.panel_width,
                             panel_key="logs_blue")
        self.draw_text_panel("Метрики " + red_key, sim.squads[red_key].metrics_collector.get_text_metrics(),
                             offset_x=c3, offset_y=r0, title_color=COLOR_AGENT_RED, width=self.panel_width,
                             panel_key="metrics_red")
        self.draw_text_panel("Метрики " + blue_key, sim.squads[blue_key].metrics_collector.get_text_metrics(),
                             offset_x=c3, offset_y=r1, title_color=COLOR_AGENT_BLUE, width=self.panel_width,
                             panel_key="metrics_blue")
        all_messages = []
        for sq_name, sq in sim.squads.items():
            history = sq.communication_channel.get_history() if sq.communication_channel is not None else []
            for msg in history[-20:]:
                prefix = "[" + sq_name + "] "
                if msg["type"] == "message":
                    all_messages.append(prefix + "СООБЩЕНИЕ " + msg["from"] + " -> " + msg["to"] + ": " + str(msg["content"])[:60])
                elif msg["type"] == "broadcast":
                    all_messages.append(prefix + "БРОАДКАСТ " + msg["from"] + " -> все: " + str(msg["content"])[:60])
                else:
                    all_messages.append(prefix + msg["type"].upper() + " " + msg["from"] + ": " + str(msg["content"])[:60])
        all_messages.reverse()
        self.draw_text_panel("История сообщений", all_messages, offset_x=c4, offset_y=r0,
                             title_color=COLOR_TEXT, width=self.panel_width, height=self.field_height * 2,
                             panel_key="messages")
        pygame.display.flip()

    async def run_async_visualization(self, sim):
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.VIDEORESIZE:
                    self.resize(event.w, event.h)
                elif event.type == pygame.MOUSEWHEEL:
                    mx, my = pygame.mouse.get_pos()
                    panel_key = self._panel_at(mx, my)
                    if panel_key:
                        step = 30
                        new_scroll = self.scroll_offsets.get(panel_key, 0) - event.y * step
                        self.scroll_offsets[panel_key] = max(0, new_scroll)
            self.render(sim)
            if getattr(sim, "is_finished", False):
                running = False
            await asyncio.sleep(0)
            self.clock.tick(30)

    def _panel_at(self, mx, my):
        panels = [
            ("logs_red", self.col2, self.row0, self.panel_width, self.panel_height),
            ("logs_blue", self.col2, self.row1, self.panel_width, self.panel_height),
            ("metrics_red", self.col3, self.row0, self.panel_width, self.panel_height),
            ("metrics_blue", self.col3, self.row1, self.panel_width, self.panel_height),
            ("messages", self.col4, self.row0, self.panel_width, self.field_height * 2),
        ]
        for key, ox, oy, w, h in panels:
            if ox <= mx <= ox + w and oy <= my <= oy + h:
                return key
        return None
