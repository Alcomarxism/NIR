import asyncio
from map import maptools
from agents import agenttools


class AgentCommander:
    def __init__(self,pos,name,squad,sim):
        self.pos = pos
        self.name = name
        self.agent_class = "Commander"
        self.hp = 4
        self.squad = squad
        self.sim = sim

    async def make_decision(self):
        frontiers = self.squad.map.get_frontier()
        enemies = self.squad.map.get_all_enemies()
        target = self.squad.map.get_target()
        for ag in self.squad.agents:
            if len(self.squad.orders[ag.name])>0:
                continue
            occupied = {a.pos for a in self.squad.agents if a is not ag}
            if target is not None:
                path_to_target = maptools.bfs_path(self.squad.map.grid, ag.pos, target, occupied)
                if path_to_target:
                    self.squad.orders[ag.name] = path_to_target
                    continue
            if ag.agent_class == "Assault":
                for nearest_enemy in sorted(enemies,key=lambda e: abs(e[0] - ag.pos[0]) + abs(e[1] - ag.pos[1])):
                    path_to_enemy = maptools.bfs_path(self.squad.map.grid, ag.pos, nearest_enemy, occupied)
                    if path_to_enemy:
                        self.squad.orders[ag.name] = path_to_enemy
                        break
            elif ag.agent_class == "Recon":
                for nearest_frontier in sorted(frontiers,key=lambda e:abs(e[0] - ag.pos[0]) + abs(e[1] - ag.pos[1])):
                    path_to_frontier = maptools.bfs_path(self.squad.map.grid,ag.pos,nearest_frontier,occupied)
                    if path_to_frontier:
                        self.squad.orders[ag.name] = path_to_frontier
                        frontiers.remove(nearest_frontier)
                        break


class AgentSolder():
    def __init__(self,pos,name,squad,sim,agent_class,recognise_radius,view_radius,shoot_max_radius,hp,move_range):
        self.recognise_radius=recognise_radius
        self.view_radius=view_radius
        self.shoot_max_radius=shoot_max_radius
        self.agent_class=agent_class
        self.squad=squad
        self.sim=sim
        self.pos=pos
        self.name=name
        self.hp = hp
        self.retreated = False
        self.blocked_steps = 0
        self.move_range = move_range
        self.move_tool = agenttools.create_move_tool(self,self.squad,self.sim.map,self.move_range)
        self.send_report = agenttools.create_send_report_tool(self,self.squad)
        self.shoot_enemy = agenttools.create_shoot_enemy_tool(self,self.squad,self.squad.sim,self.shoot_max_radius)

    def report(self,text,is_completed):
        self.send_report.invoke({"report": text, "is_completed": is_completed})

    def follow_order(self):
        if len(self.squad.orders[self.name])==0:
            return
        for _ in range(self.move_range):
            order = self.squad.orders[self.name]
            if len(order)==0:
                break
            goal = order[-1]
            nr, nc = order[0]
            result = self.move_tool.invoke({"x": nr, "y": nc})
            if result != "Успешный шаг.":
                occupied = {a.pos for a in self.squad.agents if a is not self}
                new_order = maptools.bfs_path(self.squad.map.grid, self.pos, goal, occupied)
                if new_order:
                    self.squad.orders[self.name] = new_order
                else:
                    self.blocked_steps += 1
                    if self.blocked_steps >= 3:
                        self.report("Приказ невыполним: путь заблокирован", False)
                        self.squad.orders[self.name] = []
                return
            self.blocked_steps = 0
            self.squad.orders[self.name] = order[1:]
        if len(self.squad.orders[self.name])==0:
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
        super().__init__(pos,name,squad,sim,"Recon",3,1,1,4,2)

    async def make_decision(self):
        await asyncio.sleep(0)
        self.squad.map.update_from_gamemap(self.sim.map, self, self.recognise_radius, self.sim.squads, self.sim.step_num)
        enemies = self.squad.map.get_enemies_in_radius(self.pos, self.view_radius)
        if len(enemies)>0:
            for _ in range(self.move_range):
                nxt = self.get_safest_neighbor()
                if nxt is None:
                    break
                result = self.move_tool.invoke({"x": nxt[0], "y": nxt[1]})
                if result != "Успешный шаг.":
                    break
                if len(self.squad.map.get_enemies_in_radius(self.pos, self.view_radius))==0:
                    break
            enemies = self.squad.map.get_enemies_in_radius(self.pos, self.view_radius)
            if len(enemies)>0:
                self.shoot_enemies(enemies)
            else:
                self.report("Отошёл в безопасную зону", False)
            self.squad.orders[self.name] = []
        else:
            self.follow_order()
        self.squad.metrics_collector.true_response += 1


class AgentAssault(AgentSolder):
    def __init__(self,pos,name,squad,sim):
        super().__init__(pos,name,squad,sim,"Assault",1,1,3,4,1)

    async def make_decision(self):
        await asyncio.sleep(0)
        self.squad.map.update_from_gamemap(self.sim.map, self, self.recognise_radius, self.sim.squads, self.sim.step_num)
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
        enemies = self.squad.map.get_enemies_in_radius(self.pos, self.view_radius)
        if len(enemies)>0:
            fb = self.shoot_enemies(enemies)
            if fb is not None:
                self.report("Стрельба: "+fb, False)
                self.squad.orders[self.name] = []
            else:
                self.follow_order()
        else:
            self.follow_order()
        self.squad.metrics_collector.true_response += 1


class AgentMedic(AgentSolder):
    def __init__(self,pos,name,squad,sim):
        super().__init__(pos,name,squad,sim,"Medic",1,1,0,4,1)
        self.heal_agent_tool = agenttools.create_heal_agent_tool(self,self.squad)

    def report(self,text,is_completed):
        self.send_report.invoke({"report": text, "is_completed": is_completed})

    def follow_order(self):
        if len(self.squad.orders[self.name])==0:
            return
        for _ in range(self.move_range):
            order = self.squad.orders[self.name]
            if len(order)==0:
                break
            goal = order[-1]
            nr, nc = order[0]
            result = self.move_tool.invoke({"x": nr, "y": nc})
            if result != "Успешный шаг.":
                occupied = {a.pos for a in self.squad.agents if a is not self}
                new_order = maptools.bfs_path(self.squad.map.grid, self.pos, goal, occupied)
                if new_order:
                    self.squad.orders[self.name] = new_order
                else:
                    self.blocked_steps += 1
                    if self.blocked_steps >= 3:
                        self.report("Приказ невыполним: путь заблокирован", False)
                        self.squad.orders[self.name] = []
                return
            self.blocked_steps = 0
            self.squad.orders[self.name] = order[1:]
        if len(self.squad.orders[self.name])==0:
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
        self.squad.map.update_from_gamemap(self.sim.map, self, self.recognise_radius, self.sim.squads, self.sim.step_num)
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
            self.squad.orders[self.name] = []
            self.squad.metrics_collector.true_response += 1
            return
        self.follow_order()
        self.squad.metrics_collector.true_response += 1
