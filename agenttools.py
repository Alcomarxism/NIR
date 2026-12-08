import maptools
from langchain_core.tools import tool
import random

def create_move_tool(agent,squad,map):
    @tool
    def move_to_cell(x: int, y: int) -> str:
        """
        Инструмент для перемещения разведчика на смежную клетку лабиринта.
        Принимает целевые координаты x и y.
        Возвращает результат попытки перемещения (feedback).
        """
        if 0 <= x < len(map) and 0 <= y < len(map) and map[x][y] == 0 and abs(x-agent.pos[0])+abs(y-agent.pos[1])<=1:
            agent.pos=(x,y)
            squad.metrics_collector.true_move += 1
            return "Успешный шаг."
        else:
            squad.metrics_collector.false_move += 1
            return "Ошибка, шаг невозможен"
    
    return move_to_cell

def create_send_report_tool(agent,squad):
    @tool
    def send_report(report: str,is_completed: bool):
        """
        Инструмент для отправко отчета командиру
        Принимает отчет в формате строки и булевый флаг, отвечающий за то, был ли выполене приказ
        """
        squad.reports[agent.name]=report
        if is_completed:
            squad.metrics_collector.true_orders += 1
        else:
            squad.metrics_collector.false_orders += 1
        return "Отчет отправлен"
    return send_report

def create_shoot_enemy_tool(agent,squad,simulation,maxdist):
    @tool
    def shoot_enemy(x: int, y: int) -> str:
        """
        Инструмент для устранения вражеского разведчика.
        Принимает целевые координаты x и y.
        Возвращает результат устранения (feedback).
        """
        enemy_pos=(x,y)
        if not maptools.has_line_of_sight(simulation.map,agent.pos[0],agent.pos[1],x,y):
            squad.metrics_collector.false_shoot += 1
            return "Промах: нет линии видимости"
        target_agent = None
        target_squad = None
        for sq in simulation.squads:
            if sq == squad.squad_name:
                continue
            for ag in simulation.squads[sq].agents:
                if ag.pos==enemy_pos:
                    target_agent = ag
                    target_squad = simulation.squads[sq]
                    break
            if target_agent is not None:
                break
        if target_agent is None:
            squad.metrics_collector.false_shoot += 1
            return "Промах: противник не найден"
        dist = abs(agent.pos[0]-x)+abs(agent.pos[1]-y)
        prob = 1+1/maxdist-dist/maxdist
        if random.random() < prob:
            squad.metrics_collector.true_shoot += 1
            if target_squad.kill_agent(target_agent.name):
                squad.metrics_collector.enemies_killed += 1
                return "Вражеский агент устранен"
            return "Попал"
        squad.metrics_collector.false_shoot += 1
        return "Промах"

    return shoot_enemy
