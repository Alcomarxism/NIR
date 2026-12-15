import asyncio
from map import maptools
from agents import action_tools


class AgentCommander:
    def __init__(self, pos, name, squad, sim, channel):
        self.pos = pos
        self.name = name
        self.agent_class = "Commander"
        self.max_hp = 4
        self.hp = self.max_hp
        self.squad = squad
        self.sim = sim
        self.channel = channel
        self.move_tool = action_tools.create_move_tool(self, squad, sim.map, 1)
        self.frontier_assignments = {}
        self.action_taken = False

    async def make_decision(self):
        self.channel.send_report(
            self,
            f"Позиция: {self.pos}, HP: {self.hp}/{self.max_hp}",
            False
        )
        frontiers = self.squad.map.get_frontier()
        enemies = self.squad.map.get_all_enemies(squad_name=self.squad.squad_name)
        target = self.squad.map.get_target()

        occupied = {a.pos for a in self.squad.agents if a is not self}

        recons = [ag for ag in self.squad.agents if ag.agent_class == "Recon"]
        assaults = [ag for ag in self.squad.agents if ag.agent_class == "Assault"]
        medics = [ag for ag in self.squad.agents if ag.agent_class == "Medic"]

        available_frontiers = list(frontiers)
        used_frontiers = set(self.frontier_assignments.values())
        available_frontiers = [f for f in available_frontiers if f not in used_frontiers]

        for ag in recons:
            enemies_near = self.squad.map.get_enemies_in_radius(ag.pos, squad_name=self.squad.squad_name)
            if len(enemies_near) > 0:
                if ag.name in self.frontier_assignments:
                    del self.frontier_assignments[ag.name]
                self.channel.clear_instruction(ag.name)
                continue

        for ag in recons:
            instr = self.channel.get_instruction(ag.name)
            if instr is not None:
                continue
            if not available_frontiers:
                break
            nearest = min(available_frontiers, key=lambda f: abs(f[0]-ag.pos[0]) + abs(f[1]-ag.pos[1]))
            path = maptools.bfs_path(self.squad.map.grid, ag.pos, nearest, occupied)
            if path:
                instruction = {"action": "move", "path": path, "target": nearest}
                self.channel.send_instruction(self, ag.name, instruction)
                self.frontier_assignments[ag.name] = nearest
                available_frontiers.remove(nearest)

        for ag in assaults:
            instr = self.channel.get_instruction(ag.name)
            if instr is not None:
                continue
            if not enemies:
                break
            nearest_enemy = min(enemies, key=lambda e: abs(e[1][0]-ag.pos[0]) + abs(e[1][1]-ag.pos[1]))
            path = maptools.bfs_path(self.squad.map.grid, ag.pos, nearest_enemy[1], occupied)
            if path:
                instruction = {"action": "move", "path": path, "target": nearest_enemy[1], "enemy": nearest_enemy[1]}
                self.channel.send_instruction(self, ag.name, instruction)

        for ag in medics:
            instr = self.channel.get_instruction(ag.name)
            if instr is not None:
                continue
            wounded = None
            for other in self.squad.agents:
                if other is not ag and other.hp < 4:
                    dist = abs(other.pos[0]-ag.pos[0]) + abs(other.pos[1]-ag.pos[1])
                    if dist <= 2:
                        wounded = other
                        break
            if wounded:
                path = maptools.bfs_path(self.squad.map.grid, ag.pos, wounded.pos, occupied)
                if path:
                    instruction = {"action": "heal", "target": wounded.pos, "path": path}
                    self.channel.send_instruction(self, ag.name, instruction)

        if target is not None:
            for ag in assaults:
                instr = self.channel.get_instruction(ag.name)
                if instr is not None:
                    continue
                path = maptools.bfs_path(self.squad.map.grid, ag.pos, target, occupied)
                if path:
                    instruction = {"action": "move", "path": path, "target": target}
                    self.channel.send_instruction(self, ag.name, instruction)
                    break

        self.action_taken = True


class AgentSolder():
    def __init__(self, pos, name, squad, sim, agent_class, shoot_max_radius, max_hp, move_range, channel):
        self.shoot_max_radius = shoot_max_radius
        self.agent_class = agent_class
        self.squad = squad
        self.sim = sim
        self.pos = pos
        self.name = name
        self.max_hp = max_hp
        self.hp = max_hp
        self.channel = channel
        self.retreated = False
        self.blocked_steps = 0
        self.move_range = move_range
        self.action_taken = False
        self.move_tool = action_tools.create_move_tool(self, self.squad, self.sim.map, self.move_range)
        self.send_report = action_tools.create_send_report_tool(self, self.squad, channel)
        self.shoot_enemy = action_tools.create_shoot_enemy_tool(self, self.squad, self.squad.sim, self.shoot_max_radius)
        self.open_door_tool = action_tools.create_open_door_tool(self, self.squad, self.sim.map)

    def report(self, text, is_completed):
        self.send_report.invoke({"report": text, "is_completed": is_completed})

    def get_instruction(self):
        return self.channel.get_instruction(self.name)

    def clear_instruction(self):
        self.channel.clear_instruction(self.name)

    def get_safest_neighbor(self):
        danger_map = self.squad.map.find_dangerous_cells(self.pos)
        r, c = self.pos
        candidates = []
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            key = f"[{nr},{nc}]"
            if key not in danger_map:
                continue
            if self.squad.map.is_enemy_at(nr, nc, self.squad.squad_name):
                continue
            candidates.append((danger_map[key], (nr, nc)))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0])
        return candidates[0][1]

    def shoot_enemies(self, enemies):
        candidates = []
        for e in enemies:
            dist = abs(e[1][0] - self.pos[0]) + abs(e[1][1] - self.pos[1])
            if dist > self.shoot_max_radius:
                continue
            if self.sim.map.has_line_of_sight(self.pos[0], self.pos[1], e[1][0], e[1][1]):
                candidates.append((e[1], dist))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[1])
        return self.shoot_enemy.invoke({"x": candidates[0][0][0], "y": candidates[0][0][1]})

    def execute_instruction(self, instruction):
        if instruction is None:
            return
        action = instruction.get("action")
        if action == "move":
            path = instruction.get("path", [])
            if not path:
                return
            nr, nc = path[0]
            result = self.move_tool.invoke({"x": nr, "y": nc})
            self.action_taken = True
            if result != "Успешный шаг.":
                if self.sim.map.is_door(nr, nc):
                    open_result = self.open_door_tool.invoke({"x": nr, "y": nc})
                    self.action_taken = True
                    if "открыта" in open_result:
                        self.report("Открыл дверь и прошёл", False)
                    else:
                        self.report(f"Не удалось открыть дверь: {open_result}", False)
                    return
                self.action_taken = True
                instruction["path"] = path[1:]
                if len(instruction["path"]) == 0:
                    self.report("Приказ выполнен", True)
                    self.clear_instruction()
                return
            self.action_taken = True
            instruction["path"] = path[1:]
            if len(instruction["path"]) == 0:
                self.report("Приказ выполнен", True)
                self.clear_instruction()
        elif action == "shoot":
            target = instruction.get("target")
            if target:
                fb = self.shoot_enemy.invoke({"x": target[0], "y": target[1]})
                self.action_taken = True
                self.report(f"Стрельба: {fb}", False)
                self.clear_instruction()
        elif action == "heal":
            target = instruction.get("target")
            if target:
                for ag in self.squad.agents:
                    if ag.pos == target and ag.hp < ag.max_hp:
                        result = self.heal_agent_tool.invoke({"x": ag.pos[0], "y": ag.pos[1]})
                        self.action_taken = True
                        self.report(f"Лечение союзника: {result}", False)
                        self.clear_instruction()
                        break


class AgentRecon(AgentSolder):
    def __init__(self, pos, name, squad, sim, channel):
        self.max_hp = 4
        super().__init__(pos, name, squad, sim, "Recon", 1, self.max_hp, 2, channel)

    async def make_decision(self):
        await asyncio.sleep(0)
        self.squad.map.update_from_gamemap(self.sim.map, self, None, self.sim.squads, self.sim.step_num)
        self.channel.send_report(
            self,
            f"Позиция: {self.pos}, HP: {self.hp}/{self.max_hp}",
            False
        )
        enemies = self.squad.map.get_enemies_in_radius(self.pos, squad_name=self.squad.squad_name)

        if len(enemies) > 0:
            moved = False
            for _ in range(self.move_range):
                nxt = self.get_safest_neighbor()
                if nxt is None:
                    break
                result = self.move_tool.invoke({"x": nxt[0], "y": nxt[1]})
                if result != "Успешный шаг.":
                    break
                self.action_taken = True
                if len(self.squad.map.get_enemies_in_radius(self.pos, squad_name=self.squad.squad_name)) == 0:
                    moved = True
                    break
            self.report("Отошёл в безопасную зону", False)
            self.clear_instruction()
        else:
            instruction = self.get_instruction()
            if instruction is not None:
                self.execute_instruction(instruction)
            else:
                self.action_taken = True
        self.squad.metrics_collector.true_response += 1


class AgentAssault(AgentSolder):
    def __init__(self, pos, name, squad, sim, channel):
        self.max_hp = 4
        super().__init__(pos, name, squad, sim, "Assault", 3, self.max_hp, 1, channel)

    async def make_decision(self):
        await asyncio.sleep(0)
        self.squad.map.update_from_gamemap(self.sim.map, self, None, self.sim.squads, self.sim.step_num)
        self.channel.send_report(
            self,
            f"Позиция: {self.pos}, HP: {self.hp}/{self.max_hp}",
            False
        )

        if self.hp <= 2:
            if not self.retreated:
                nxt = self.get_safest_neighbor()
                if nxt is not None:
                    result = self.move_tool.invoke({"x": nxt[0], "y": nxt[1]})
                    if result == "Успешный шаг.":
                        self.action_taken = True
                        self.report("Отступил из-за низкого HP", False)
                self.retreated = True
            self.squad.metrics_collector.true_response += 1
            return

        enemies = self.squad.map.get_enemies_in_radius(self.pos, squad_name=self.squad.squad_name)
        if len(enemies) > 0:
            fb = self.shoot_enemies(enemies)
            self.action_taken = True
            if fb is not None:
                self.report("Стрельба: " + fb, False)
                self.clear_instruction()
            else:
                instruction = self.get_instruction()
                if instruction is not None:
                    self.execute_instruction(instruction)
                else:
                    self.action_taken = True
        else:
            instruction = self.get_instruction()
            if instruction is not None:
                self.execute_instruction(instruction)
            else:
                self.action_taken = True
        self.squad.metrics_collector.true_response += 1


class AgentMedic(AgentSolder):
    def __init__(self, pos, name, squad, sim, channel):
        self.max_hp = 4
        super().__init__(pos, name, squad, sim, "Medic", 0, self.max_hp, 1, channel)
        self.heal_agent_tool = action_tools.create_heal_agent_tool(self, self.squad)

    def report(self, text, is_completed):
        self.send_report.invoke({"report": text, "is_completed": is_completed})

    async def make_decision(self):
        await asyncio.sleep(0)
        self.squad.map.update_from_gamemap(self.sim.map, self, None, self.sim.squads, self.sim.step_num)
        self.channel.send_report(
            self,
            f"Позиция: {self.pos}, HP: {self.hp}/{self.max_hp}",
            False
        )

        healed = False
        for ag in self.squad.agents:
            if ag is not self and ag.hp < 4:
                dist = abs(ag.pos[0] - self.pos[0]) + abs(ag.pos[1] - self.pos[1])
                if dist <= 1:
                    result = self.heal_agent_tool.invoke({"x": ag.pos[0], "y": ag.pos[1]})
                    self.action_taken = True
                    self.report("Лечение союзника: " + result, False)
                    healed = True
                    break

        if healed:
            self.clear_instruction()
            self.squad.metrics_collector.true_response += 1
            return

        if self.hp <= 2:
            if not self.retreated:
                nxt = self.get_safest_neighbor()
                if nxt is not None:
                    result = self.move_tool.invoke({"x": nxt[0], "y": nxt[1]})
                    if result == "Успешный шаг.":
                        self.action_taken = True
                        self.report("Отступил из-за низкого HP", False)
                self.retreated = True
            self.squad.metrics_collector.true_response += 1
            return

        instruction = self.get_instruction()
        if instruction is not None:
            self.execute_instruction(instruction)
        else:
            self.action_taken = True
        self.squad.metrics_collector.true_response += 1


class AgentEngineer(AgentSolder):
    def __init__(self, pos, name, squad, sim, channel):
        self.max_hp = 4
        super().__init__(pos, name, squad, sim, "Engineer", 1, self.max_hp, 1, channel)
        self.place_door_tool = action_tools.create_place_door_tool(self, self.squad, self.sim.map)
        self.place_cover_tool = action_tools.create_place_cover_tool(self, self.squad, self.sim.map)

    async def make_decision(self):
        await asyncio.sleep(0)
        self.squad.map.update_from_gamemap(self.sim.map, self, None, self.sim.squads, self.sim.step_num)
        self.channel.send_report(
            self,
            f"Позиция: {self.pos}, HP: {self.hp}/{self.max_hp}",
            False
        )

        if self.hp <= 2:
            if not self.retreated:
                nxt = self.get_safest_neighbor()
                if nxt is not None:
                    result = self.move_tool.invoke({"x": nxt[0], "y": nxt[1]})
                    if result == "Успешный шаг.":
                        self.action_taken = True
                        self.report("Отступил из-за низкого HP", False)
                self.retreated = True
            self.squad.metrics_collector.true_response += 1
            return

        instruction = self.get_instruction()
        if instruction is not None:
            self.execute_instruction(instruction)
        else:
            self.action_taken = True
        self.squad.metrics_collector.true_response += 1

