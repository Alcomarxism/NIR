from langchain_core.tools import tool
from collections import deque
import random


def can_reach(map, start, target, max_step, blocked=None):
    if blocked is None:
        blocked = set()
    rows = len(map)
    cols = len(map[0]) if rows > 0 else 0
    tr, tc = target
    if not (0 <= tr < rows and 0 <= tc < cols and map[tr][tc] not in ("WALL", "DOOR")):
        return False
    queue = deque([(start, 0)])
    visited = {start}
    while queue:
        (r, c), dist = queue.popleft()
        if (r, c) == target:
            return True
        if dist >= max_step:
            continue
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = r + dr, c + dc
            if (nr, nc) in visited:
                continue
            if (nr, nc) in blocked:
                continue
            if 0 <= nr < rows and 0 <= nc < cols and map[nr][nc] not in ("WALL", "DOOR"):
                visited.add((nr, nc))
                queue.append(((nr, nc), dist + 1))
    return False


def create_wait_tool(agent):
    @tool
    def wait() -> str:
        """
        Инструмент для пропуска хода.
        Агент не выполняет никаких действий и ход передаётся дальше.
        """
        agent.action_taken_env = True
        agent.squad.metrics_collector.record_useless_step()
        return "Ход пропущен."
    return wait


def create_move_tool(agent, squad, map, max_step=1):
    @tool
    def move_to_cell(x: int, y: int) -> str:
        """
        Инструмент для перемещения агента по лабиринту.
        Принимает целевые координаты x и y.
        За один вызов агент может пройти не более разрешённого ему числа клеток, не сквозь стены.
        Возвращает результат попытки перемещения (feedback).
        """
        occupied_cells = set()
        sim = getattr(agent, "sim", None)
        squads = sim.squads.values() if sim is not None else [squad]
        for sq in squads:
            for ag in sq.agents:
                if ag is not agent:
                    occupied_cells.add(ag.pos)
        if (x, y) != agent.pos and (x, y) not in occupied_cells and can_reach(map, agent.pos, (x, y), max_step, occupied_cells):
            agent.pos = (x, y)
            squad.metrics_collector.true_move += 1
            if map[x][y] == "COVER":
                squad.metrics_collector.record_cover_contact()
            return "Успешный шаг."
        else:
            squad.metrics_collector.false_move += 1
            squad.metrics_collector.record_useless_step()
            return "Ошибка, шаг невозможен"

    return move_to_cell


def create_send_message_tool(agent, squad, channel):
    @tool
    def send_message(to_agent_name: str, message: str) -> str:
        """
        Инструмент для отправки сообщения другому агенту.
        Принимает имя получателя и текст сообщения.
        """
        result = channel.send_message(agent, to_agent_name, message)
        squad.metrics_collector.record_coordination_message(effective=(result.startswith("Сообщение отправлено")))
        if result.startswith("Сообщение отправлено"):
            squad.metrics_collector.true_orders += 1
        else:
            squad.metrics_collector.false_orders += 1
        return result
    return send_message


def create_send_message_broadcast_tool(agent, squad, channel):
    @tool
    def send_message_broadcast(message: str) -> str:
        """
        Инструмент для отправки сообщения всем агентам сразу.
        Принимает текст сообщения.
        """
        result = channel.send_message_broadcast(agent, message)
        squad.metrics_collector.record_coordination_message(effective=(result.startswith("Сообщение отправлено")))
        if result.startswith("Сообщение отправлено"):
            squad.metrics_collector.true_orders += 1
        else:
            squad.metrics_collector.false_orders += 1
        return result
    return send_message_broadcast


def create_heal_agent_tool(agent, squad):
    @tool
    def heal_agent(x: int, y: int) -> str:
        """
        Инструмент для лечения другого агента своего отряда.
        Принимает целевые координаты x и y.
        Лечит на 1 HP на расстоянии не более 1 клетки.
        """
        target_pos = (x, y)
        target_agent = None
        for ag in squad.agents:
            if ag is not agent and ag.pos == target_pos:
                target_agent = ag
                break

        if target_agent is None:
            squad.metrics_collector.false_heal += 1
            return "Агент для лечения не найден на указанных координатах"

        dist = abs(agent.pos[0] - x) + abs(agent.pos[1] - y)
        if dist > 1:
            squad.metrics_collector.false_heal += 1
            return "Цель слишком далеко: лечение возможно только на расстоянии 1 клетки"

        max_hp = agent.max_hp
        if target_agent.hp >= max_hp:
            squad.metrics_collector.false_heal += 1
            return f"У агента {target_agent.name} уже полное HP ({target_agent.hp})"

        target_agent.hp += 1
        squad.metrics_collector.true_heal += 1
        return f"Агент {target_agent.name} исцелен. HP: {target_agent.hp}/{max_hp}"

    return heal_agent


def create_give_order_tool(commander_agent, squad, channel):
    @tool
    def give_order(name: str, order: str) -> str:
        """
        Инструмент для выдачи приказа агенту через канал связи.
        Принимает имя агента и текст приказа (целевая точка или маршрут).
        """
        if name == commander_agent.name:
            return "Нельзя отдавать приказ самому себе."
        target_agent = None
        for ag in squad.agents:
            if ag.name == name:
                target_agent = ag
                break
        if target_agent is None:
            return f"Агент {name} не найден в отряде."
        return channel.send_order(commander_agent, name, order)
    return give_order


def create_shoot_enemy_tool(agent, squad, simulation, maxdist):
    @tool
    def shoot_enemy(x: int, y: int) -> str:
        """
        Инструмент для устранения вражеского разведчика.
        Принимает целевые координаты x и y.
        Возвращает результат устранения (feedback).
        """
        enemy_pos = (x, y)
        rows = len(simulation.map)
        cols = len(simulation.map[0]) if rows > 0 else 0
        if not (0 <= x < rows and 0 <= y < cols):
            squad.metrics_collector.false_shoot += 1
            return "Промах: цель за пределами карты"
        dist = abs(agent.pos[0] - x) + abs(agent.pos[1] - y)
        if maxdist <= 0 or dist > maxdist:
            squad.metrics_collector.false_shoot += 1
            return "Промах: цель вне радиуса стрельбы"
        if not simulation.map.has_line_of_sight(agent.pos[0], agent.pos[1], x, y):
            squad.metrics_collector.false_shoot += 1
            return "Промах: нет линии видимости"
        target_agent = None
        target_squad = None
        for sq in simulation.squads:
            if sq == squad.squad_name:
                continue
            for ag in simulation.squads[sq].agents:
                if ag.pos == enemy_pos:
                    target_agent = ag
                    target_squad = simulation.squads[sq]
                    break
            if target_agent is not None:
                break
        if target_agent is None:
            squad.metrics_collector.false_shoot += 1
            return "Промах: противник не найден"
        prob = max(0.0, min(1.0, 1 + 1 / maxdist - dist / maxdist))
        if simulation.map.is_cover(x, y):
            prob /= 2.0
        if random.random() < prob:
            squad.metrics_collector.true_shoot += 1
            if target_squad.kill_agent(target_agent.name):
                squad.metrics_collector.enemies_killed += 1
                return "Вражеский агент устранен"
            return "Попал"
        squad.metrics_collector.false_shoot += 1
        return "Промах"

    return shoot_enemy


def create_open_door_tool(agent, squad, field):
    @tool
    def open_door(x: int, y: int) -> str:
        """
        Инструмент для открытия двери.
        Принимает целевые координаты x и y.
        Дверь может быть открыта только на расстоянии не более 1 клетки.
        После открытия клетка становится пустой.
        """
        dist = abs(agent.pos[0] - x) + abs(agent.pos[1] - y)
        if dist > 1:
            return "Дверь слишком далеко: открытие возможно только на расстоянии 1 клетки"
        if not field.is_in_bounds(x, y):
            return "Координаты за пределами карты"
        if not field.is_door(x, y):
            return "На указанных координатах нет двери"
        field.open_door(x, y)
        return "Дверь открыта"

    return open_door


def create_place_door_tool(agent, squad, field):
    @tool
    def place_door(x: int, y: int) -> str:
        """
        Инструмент для установки двери.
        Принимает целевые координаты x и y.
        Дверь может быть установлена только на пустую клетку на расстоянии не более 1 клетки.
        """
        dist = abs(agent.pos[0] - x) + abs(agent.pos[1] - y)
        if dist > 1:
            return "Дверь можно поставить только на расстоянии 1 клетки"
        if not field.is_in_bounds(x, y):
            return "Координаты за пределами карты"
        if field.get_cell(x, y) != "EMPTY":
            return "На указанных координатах нет пустой клетки"
        field.grid[x][y] = "DOOR"
        return "Дверь установлена"

    return place_door


def create_place_cover_tool(agent, squad, field):
    @tool
    def place_cover(x: int, y: int) -> str:
        """
        Инструмент для установки укрытия.
        Принимает целевые координаты x и y.
        Укрытие может быть установлено только на пустую клетку на расстоянии не более 1 клетки.
        Агент на клетке укрытия получает двойную защиту от стрельбы.
        """
        dist = abs(agent.pos[0] - x) + abs(agent.pos[1] - y)
        if dist > 1:
            return "Укрытие можно поставить только на расстоянии 1 клетки"
        if not field.is_in_bounds(x, y):
            return "Координаты за пределами карты"
        if field.get_cell(x, y) != "EMPTY":
            return "На указанных координатах нет пустой клетки"
        field.grid[x][y] = "COVER"
        return "Укрытие установлено"

    return place_cover
