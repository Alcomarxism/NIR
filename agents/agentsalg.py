import asyncio
from map import maptools
from agents import agenttools


class AgentCommander:
    def __init__(self,pos,name,squad,sim):
        self.pos = pos
        self.name = name
        self.agent_class = "Commander"
        self.hp = 4
        self.order = "Нет приказа"
        self.squad = squad
        self.sim = sim
        self.reports = {}
        self.move_tool = agenttools.create_move_tool(self, squad, sim.map, 1)
        self.give_order_tool = agenttools.create_give_order_tool(name, squad)
        self.frontier_assignments = {}  # frontier -> agent name, чтобы не дублировать

    def init_reports(self):
        self.reports = {ag.name: "Нет отчета" for ag in self.squad.agents}

    async def make_decision(self):
        frontiers = self.squad.map.get_frontier()
        enemies = self.squad.map.get_all_enemies()
        target = self.squad.map.get_target()

        # Собираем занятые позиции
        occupied = {a.pos for a in self.squad.agents if a is not self}

        # Определяем роли агентов
        recons = [ag for ag in self.squad.agents if ag.agent_class == "Recon"]
        assaults = [ag for ag in self.squad.agents if ag.agent_class == "Assault"]
        medics = [ag for ag in self.squad.agents if ag.agent_class == "Medic"]

        # --- Стратегия commanders: распределяем агентов ---

        # 1. Разведчики — на фронтиры, по одному на каждый
        available_frontiers = list(frontiers)
        # Удаляем уже взятые фронтиры
        used_frontiers = set(self.frontier_assignments.values())
        available_frontiers = [f for f in available_frontiers if f not in used_frontiers]

        # Сначала проверяем, есть ли разведчики рядом с врагом — если да, отозвать их
        for ag in recons:
            enemies_near = self.squad.map.get_enemies_in_radius(ag.pos, ag.view_radius)
            if len(enemies_near) > 0:
                # Разведчик увидел врага — отозвать с фронта
                if ag.name in self.frontier_assignments:
                    del self.frontier_assignments[ag.name]
                ag.order = []
                continue

        # Назначаем новых разведчиков на фронтиры
        for ag in recons:
            if len(getattr(ag, "order", [])) > 0:
                continue  # Уже выполняет приказ
            if not available_frontiers:
                break
            # Ближайший свободный фронтир
            nearest = min(available_frontiers, key=lambda f: abs(f[0]-ag.pos[0]) + abs(f[1]-ag.pos[1]))
            path = maptools.bfs_path(self.squad.map.grid, ag.pos, nearest, occupied)
            if path:
                ag.order = path
                self.frontier_assignments[ag.name] = nearest
                available_frontiers.remove(nearest)

        # 2. Штурмовики — на ближайших врагов (несколько на одного для численного перевеса)
        for ag in assaults:
            if len(getattr(ag, "order", [])) > 0:
                continue
            if not enemies:
                break
            # Ближайший враг
            nearest_enemy = min(enemies, key=lambda e: abs(e[0]-ag.pos[0]) + abs(e[1]-ag.pos[1]))
            path = maptools.bfs_path(self.squad.map.grid, ag.pos, nearest_enemy, occupied)
            if path:
                ag.order = path

        # 3. Медики — к раненым союзникам (HP < 4)
        for ag in medics:
            if len(getattr(ag, "order", [])) > 0:
                continue
            wounded = None
            for other in self.squad.agents:
                if other is not ag and other.hp < 4:
                    dist = abs(other.pos[0]-ag.pos[0]) + abs(other.pos[1]-ag.pos[1])
                    if dist <= 2:  # Медик может дойти за 2 хода
                        wounded = other
                        break
            if wounded:
                path = maptools.bfs_path(self.squad.map.grid, ag.pos, wounded.pos, occupied)
                if path:
                    ag.order = path

        # 4. Если цель найдена и nadie не занят — sending assault к цели
        if target is not None:
            for ag in assaults:
                if len(getattr(ag, "order", [])) == 0:
                    path = maptools.bfs_path(self.squad.map.grid, ag.pos, target, occupied)
                    if path:
                        ag.order = path
                        break

        # 5. Командир сам может сходить к цели, если всё спокойно
        if not recons and not assaults and not medics:
            if target:
                path = maptools.bfs_path(self.squad.map.grid, self.pos, target, occupied)
                if path:
                    self.order = path


class AgentSolder():
    def __init__(self,pos,name,squad,sim,agent_class,view_radius,shoot_max_radius,hp,move_range):
        self.view_radius=view_radius
        self.shoot_max_radius=shoot_max_radius
        self.agent_class=agent_class
        self.squad=squad
        self.sim=sim
        self.pos=pos
        self.name=name
        self.hp = hp
        self.order = []
        self.commander = getattr(squad, "commander", None)
        self.retreated = False
        self.blocked_steps = 0
        self.move_range = move_range
        self.move_tool = agenttools.create_move_tool(self,self.squad,self.sim.map,self.move_range)
        self.send_report = agenttools.create_send_report_tool(self,self.squad)
        self.shoot_enemy = agenttools.create_shoot_enemy_tool(self,self.squad,self.squad.sim,self.shoot_max_radius)
        self.open_door_tool = agenttools.create_open_door_tool(self,self.squad,self.sim.map)

    def report(self,text,is_completed):
        self.send_report.invoke({"report": text, "is_completed": is_completed})

    def follow_order(self):
        if len(self.order)==0:
            return
        for _ in range(self.move_range):
            order = self.order
            if len(order)==0:
                break
            goal = order[-1]
            nr, nc = order[0]
            result = self.move_tool.invoke({"x": nr, "y": nc})
            if result != "Успешный шаг.":
                # Если клетка - закрытая дверь, пытаемся открыть её
                if self.sim.map.is_door(nr, nc):
                    open_result = self.open_door_tool.invoke({"x": nr, "y": nc})
                    if "открыта" in open_result:
                        self.report("Открыл дверь и прошёл", False)
                    else:
                        self.report(f"Не удалось открыть дверь: {open_result}", False)
                    self.order = order[1:] if len(order) > 1 else []
                    return
                occupied = {a.pos for a in self.squad.agents if a is not self}
                new_order = maptools.bfs_path(self.squad.map.grid, self.pos, goal, occupied)
                if new_order:
                    self.order = new_order
                else:
                    self.blocked_steps += 1
                    if self.blocked_steps >= 3:
                        self.report("Приказ невыполним: путь заблокирован", False)
                        self.order = []
                return
            self.blocked_steps = 0
            self.order = order[1:]
        if len(self.order)==0:
            self.report("Приказ выполнен", True)

    def get_safest_neighbor(self):
        danger_map = self.squad.map.find_dangerous_cells(self.pos, self.view_radius)
        r, c = self.pos
        candidates = []
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            key = f"[{nr},{nc}]"
            if key not in danger_map:
                continue
            if self.squad.map[nr][nc] == "ENEMY":
                continue
            candidates.append((danger_map[key], (nr, nc)))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0])
        return candidates[0][1]

    def shoot_enemies(self,enemies):
        candidates = []
        for e in enemies:
            dist = abs(e[0] - self.pos[0]) + abs(e[1] - self.pos[1])
            if dist > self.shoot_max_radius:
                continue
            if self.sim.map.has_line_of_sight(self.pos[0], self.pos[1], e[0], e[1]):
                candidates.append((e,dist))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[1])
        return self.shoot_enemy.invoke({"x": candidates[0][0][0], "y": candidates[0][0][1]})


class AgentRecon(AgentSolder):
    def __init__(self,pos,name,squad,sim):
        super().__init__(pos,name,squad,sim,"Recon",1,1,4,2)

    async def make_decision(self):
        await asyncio.sleep(0)
        self.squad.map.update_from_gamemap(self.sim.map, self, self.view_radius, self.sim.squads, self.sim.step_num)
        enemies = self.squad.map.get_enemies_in_radius(self.pos, self.view_radius)

        # Если рядом враг — отступаем (как у AI разведчика)
        if len(enemies)>0:
            # Отступаем на безопасную клетку
            moved = False
            for _ in range(self.move_range):
                nxt = self.get_safest_neighbor()
                if nxt is None:
                    break
                result = self.move_tool.invoke({"x": nxt[0], "y": nxt[1]})
                if result != "Успешный шаг.":
                    break
                if len(self.squad.map.get_enemies_in_radius(self.pos, self.view_radius))==0:
                    moved = True
                    break
            # После отступления отправляем отчет
            self.report("Отошёл в безопасную зону", False)
            self.order = []
        else:
            self.follow_order()
        self.squad.metrics_collector.true_response += 1


class AgentAssault(AgentSolder):
    def __init__(self,pos,name,squad,sim):
        super().__init__(pos,name,squad,sim,"Assault",1,3,4,1)

    async def make_decision(self):
        await asyncio.sleep(0)
        self.squad.map.update_from_gamemap(self.sim.map, self, self.view_radius, self.sim.squads, self.sim.step_num)

        # Если HP <= 2 — отступаем (как у AI штурмовика)
        if self.hp <= 2:
            if not self.retreated:
                nxt = self.get_safest_neighbor()
                if nxt is not None:
                    result = self.move_tool.invoke({"x": nxt[0], "y": nxt[1]})
                    if result == "Успешный шаг.":
                        self.report("Отступил из-за низкого HP", False)
                self.retreated = True
            self.squad.metrics_collector.true_response += 1
            return

        # Если есть враги в радиусе_view — стреляем в ближайшего (как у AI штурмовика)
        enemies = self.squad.map.get_enemies_in_radius(self.pos, self.view_radius)
        if len(enemies)>0:
            fb = self.shoot_enemies(enemies)
            if fb is not None:
                self.report("Стрельба: "+fb, False)
                self.order = []
            else:
                self.follow_order()
        else:
            self.follow_order()
        self.squad.metrics_collector.true_response += 1


class AgentMedic(AgentSolder):
    def __init__(self,pos,name,squad,sim):
        super().__init__(pos,name,squad,sim,"Medic",1,0,4,1)
        self.heal_agent_tool = agenttools.create_heal_agent_tool(self,self.squad)

    def report(self,text,is_completed):
        self.send_report.invoke({"report": text, "is_completed": is_completed})

    def follow_order(self):
        if len(self.order)==0:
            return
        for _ in range(self.move_range):
            order = self.order
            if len(order)==0:
                break
            goal = order[-1]
            nr, nc = order[0]
            result = self.move_tool.invoke({"x": nr, "y": nc})
            if result != "Успешный шаг.":
                # Если клетка - закрытая дверь, пытаемся открыть её
                if self.sim.map.is_door(nr, nc):
                    open_result = self.open_door_tool.invoke({"x": nr, "y": nc})
                    if "открыта" in open_result:
                        self.report("Открыл дверь и прошёл", False)
                    else:
                        self.report(f"Не удалось открыть дверь: {open_result}", False)
                    self.order = order[1:] if len(order) > 1 else []
                    return
                occupied = {a.pos for a in self.squad.agents if a is not self}
                new_order = maptools.bfs_path(self.squad.map.grid, self.pos, goal, occupied)
                if new_order:
                    self.order = new_order
                else:
                    self.blocked_steps += 1
                    if self.blocked_steps >= 3:
                        self.report("Приказ невыполним: путь заблокирован", False)
                        self.order = []
                return
            self.blocked_steps = 0
            self.order = order[1:]
        if len(self.order)==0:
            self.report("Приказ выполнен", True)

    def get_safest_neighbor(self):
        danger_map = self.squad.map.find_dangerous_cells(self.pos, self.view_radius)
        r, c = self.pos
        candidates = []
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            key = f"[{nr},{nc}]"
            if key not in danger_map:
                continue
            if self.squad.map[nr][nc] == "ENEMY":
                continue
            candidates.append((danger_map[key], (nr, nc)))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0])
        return candidates[0][1]

    async def make_decision(self):
        await asyncio.sleep(0)
        self.squad.map.update_from_gamemap(self.sim.map, self, self.view_radius, self.sim.squads, self.sim.step_num)

        # Если есть раненые союзники рядом — лечим их (как у AI медика)
        healed = False
        for ag in self.squad.agents:
            if ag is not self and ag.hp < 4:
                dist = abs(ag.pos[0] - self.pos[0]) + abs(ag.pos[1] - self.pos[1])
                if dist <= 1:
                    result = self.heal_agent_tool.invoke({"x": ag.pos[0], "y": ag.pos[1]})
                    self.report("Лечение союзника: "+result, False)
                    healed = True
                    break

        if healed:
            self.order = []
            self.squad.metrics_collector.true_response += 1
            return

        # Если HP <= 2 — отступаем
        if self.hp <= 2:
            if not self.retreated:
                nxt = self.get_safest_neighbor()
                if nxt is not None:
                    result = self.move_tool.invoke({"x": nxt[0], "y": nxt[1]})
                    if result == "Успешный шаг.":
                        self.report("Отступил из-за низкого HP", False)
                self.retreated = True
            self.squad.metrics_collector.true_response += 1
            return

        self.follow_order()
        self.squad.metrics_collector.true_response += 1
