import asyncio
import time
from map import maptools
from agents import action_tools


STATE_IDLE = "idle"
STATE_MOVING = "moving"
STATE_ATTACKING = "attacking"
STATE_HEALING = "healing"
STATE_RETREATING = "retreating"
STATE_EXPLORING = "exploring"
STATE_BUILDING = "building"


class AgentFSMBase:
    def __init__(self, pos, name, squad, sim, agent_class, shoot_max_radius, max_hp, move_range):
        self.pos = pos
        self.name = name
        self.agent_class = agent_class
        self.squad = squad
        self.sim = sim
        self.max_hp = max_hp
        self.hp = max_hp
        self.move_range = move_range
        self.shoot_max_radius = shoot_max_radius
        self.action_taken = False
        self.retreated = False

        self.state = STATE_IDLE
        self.state_data = {}

        self.game_map = sim.map

        self.move_tool = action_tools.create_move_tool(self, squad, self.game_map, self.move_range)
        self.open_door_tool = action_tools.create_open_door_tool(self, squad, self.game_map)

        if shoot_max_radius > 0:
            self.shoot_enemy = action_tools.create_shoot_enemy_tool(self, squad, sim, self.shoot_max_radius)
        else:
            self.shoot_enemy = None

        self.heal_agent_tool = None
        self.place_door_tool = None
        self.place_cover_tool = None

    def transition_to(self, new_state, data=None):
        self.state = new_state
        self.state_data = data or {}
        self.action_taken = False
        self.squad.metrics_collector.record_fsm_transition()

    def get_all_enemies(self):
        result = []
        for sq_name, sq in self.sim.squads.items():
            if sq_name == self.squad.squad_name:
                continue
            for ag in sq.agents:
                result.append((ag.name, ag.pos))
        return result

    def get_enemies_in_radius(self, pos=None, radius=None):
        if pos is None:
            pos = self.pos
        if radius is None:
            radius = max(self.game_map.height, self.game_map.width)
        r, c = pos
        enemies = []
        for sq_name, sq in self.sim.squads.items():
            if sq_name == self.squad.squad_name:
                continue
            for ag in sq.agents:
                er, ec = ag.pos
                if abs(er - r) + abs(ec - c) <= radius:
                    enemies.append((ag.name, (er, ec)))
        return enemies

    def find_dangerous_cells(self, pos=None, radius=None):
        if pos is None:
            pos = self.pos
        if radius is None:
            radius = max(self.game_map.height, self.game_map.width)
        r, c = pos
        enemies = self.get_enemies_in_radius(pos, radius)
        dangerous = {}
        for dr in range(-radius, radius + 1):
            for dc in range(-radius, radius + 1):
                nr, nc = r + dr, c + dc
                if not self.game_map.is_in_bounds(nr, nc):
                    continue
                cell = self.game_map.get_cell(nr, nc)
                if cell in ("WALL", "?"):
                    continue
                dg = 0
                for en_name, (er, ec) in enemies:
                    if self.sim.map.has_line_of_sight(nr, nc, er, ec):
                        dist = abs(nr - er) + abs(nc - ec)
                        dg += 1 / (dist + 1)
                dangerous[f"[{nr},{nc}]"] = dg
        return dangerous

    def get_safest_neighbor(self, prefer_cover=True):
        danger_map = self.find_dangerous_cells(self.pos)
        r, c = self.pos
        candidates = []
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if not self.game_map.is_in_bounds(nr, nc):
                continue
            cell = self.game_map.get_cell(nr, nc)
            if cell in ("WALL", "DOOR"):
                continue
            enemy_here = any(
                ag.pos == (nr, nc)
                for sq_name, sq in self.sim.squads.items()
                if sq_name != self.squad.squad_name
                for ag in sq.agents
            )
            if enemy_here:
                continue
            key = f"[{nr},{nc}]"
            danger = danger_map.get(key, 0)
            cover_bonus = -1 if (prefer_cover and cell == "COVER") else 0
            candidates.append((danger + cover_bonus, (nr, nc)))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0])
        return candidates[0][1]

    def shoot_enemies(self, enemies):
        candidates = []
        for e in enemies:
            enemy_pos = e[1] if isinstance(e, tuple) else e
            dist = abs(enemy_pos[0] - self.pos[0]) + abs(enemy_pos[1] - self.pos[1])
            if dist > self.shoot_max_radius:
                continue
            if self.sim.map.has_line_of_sight(self.pos[0], self.pos[1], enemy_pos[0], enemy_pos[1]):
                candidates.append((enemy_pos, dist))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[1])
        return self.shoot_enemy.invoke({"x": candidates[0][0][0], "y": candidates[0][0][1]})

    def _get_blocked_cells(self):
        blocked = set()
        for sq_name, sq in self.sim.squads.items():
            for ag in sq.agents:
                if ag is not self:
                    blocked.add(ag.pos)
        return blocked

    async def _handle_idle(self):
        pass

    async def _handle_moving(self):
        pass

    async def _handle_attacking(self):
        pass

    async def _handle_healing(self):
        pass

    async def _handle_retreating(self):
        pass

    async def _handle_exploring(self):
        pass

    async def _handle_building(self):
        pass

    async def make_decision(self):
        start_plan = time.perf_counter()
        await asyncio.sleep(0)

        if self.hp <= 2 and self.state != STATE_RETREATING:
            self.transition_to(STATE_RETREATING, {})

        self.squad.metrics_collector.record_state_step(self.state)

        if self.state == STATE_IDLE:
            await self._handle_idle()
        elif self.state == STATE_MOVING:
            await self._handle_moving()
        elif self.state == STATE_ATTACKING:
            await self._handle_attacking()
        elif self.state == STATE_HEALING:
            await self._handle_healing()
        elif self.state == STATE_RETREATING:
            await self._handle_retreating()
        elif self.state == STATE_EXPLORING:
            await self._handle_exploring()
        elif self.state == STATE_BUILDING:
            await self._handle_building()

        plan_ms = (time.perf_counter() - start_plan) * 1000.0
        self.squad.metrics_collector.record_planning_time(plan_ms)

        if self.action_taken:
            self.squad.metrics_collector.true_response += 1
        else:
            self.squad.metrics_collector.false_response += 1


class AgentCommander(AgentFSMBase):
    def __init__(self, pos, name, squad, sim):
        super().__init__(pos, name, squad, sim, "Commander", 1, 4, 1)

    async def _handle_idle(self):
        target = self.game_map.find_target()
        if target and self.pos != target:
            self.transition_to(STATE_MOVING, {"target": target})
        else:
            self.action_taken = True

    async def _handle_moving(self):
        target = self.state_data.get("target")
        if not target:
            self.transition_to(STATE_IDLE, {})
            return
        path = maptools.bfs_path(self.game_map.grid, self.pos, target, self._get_blocked_cells())
        if path:
            nr, nc = path[0]
            result = self.move_tool.invoke({"x": nr, "y": nc})
            self.action_taken = True
            if result == "Успешный шаг.":
                self.state_data["path"] = path[1:]
                if len(self.state_data["path"]) == 0:
                    self.transition_to(STATE_IDLE, {})
            else:
                if self.sim.map.is_door(nr, nc):
                    self.open_door_tool.invoke({"x": nr, "y": nc})
        else:
            self.transition_to(STATE_IDLE, {})

    async def _handle_retreating(self):
        nxt = self.get_safest_neighbor(prefer_cover=True)
        if nxt is None:
            self.action_taken = True
            self.transition_to(STATE_IDLE, {})
            return
        result = self.move_tool.invoke({"x": nxt[0], "y": nxt[1]})
        self.action_taken = True
        if result == "Успешный шаг.":
            enemies = self.get_enemies_in_radius()
            if len(enemies) == 0:
                self.transition_to(STATE_IDLE, {})
        else:
            if self.sim.map.is_door(nxt[0], nxt[1]):
                self.open_door_tool.invoke({"x": nxt[0], "y": nxt[1]})
            self.transition_to(STATE_IDLE, {})


class AgentRecon(AgentFSMBase):
    def __init__(self, pos, name, squad, sim):
        super().__init__(pos, name, squad, sim, "Recon", 1, 4, 2)

    async def _handle_idle(self):
        enemies = self.get_enemies_in_radius()
        if len(enemies) > 0:
            self.transition_to(STATE_RETREATING, {})
            return
        target = self.game_map.find_target()
        if target:
            self.transition_to(STATE_EXPLORING, {"target": target})
        else:
            self.action_taken = True

    async def _handle_exploring(self):
        target = self.state_data.get("target")
        if not target:
            self.transition_to(STATE_IDLE, {})
            return
        path = maptools.bfs_path(self.game_map.grid, self.pos, target, self._get_blocked_cells())
        if path:
            self.transition_to(STATE_MOVING, {"target": target})
        else:
            self.action_taken = True
            self.transition_to(STATE_IDLE, {})

    async def _handle_moving(self):
        target = self.state_data.get("target")
        if not target:
            self.transition_to(STATE_IDLE, {})
            return
        path = maptools.bfs_path(self.game_map.grid, self.pos, target, self._get_blocked_cells())
        if path:
            nr, nc = path[0]
            result = self.move_tool.invoke({"x": nr, "y": nc})
            self.action_taken = True
            if result == "Успешный шаг.":
                self.state_data["path"] = path[1:]
                if len(self.state_data["path"]) == 0:
                    self.transition_to(STATE_IDLE, {})
            else:
                if self.sim.map.is_door(nr, nc):
                    self.open_door_tool.invoke({"x": nr, "y": nc})
        else:
            self.transition_to(STATE_IDLE, {})

    async def _handle_retreating(self):
        nxt = self.get_safest_neighbor(prefer_cover=True)
        if nxt is None:
            self.action_taken = True
            self.transition_to(STATE_IDLE, {})
            return
        result = self.move_tool.invoke({"x": nxt[0], "y": nxt[1]})
        self.action_taken = True
        if result == "Успешный шаг.":
            enemies = self.get_enemies_in_radius()
            if len(enemies) == 0:
                self.transition_to(STATE_IDLE, {})
        else:
            if self.sim.map.is_door(nxt[0], nxt[1]):
                self.open_door_tool.invoke({"x": nxt[0], "y": nxt[1]})
            self.transition_to(STATE_IDLE, {})


class AgentAssault(AgentFSMBase):
    def __init__(self, pos, name, squad, sim):
        super().__init__(pos, name, squad, sim, "Assault", 3, 4, 1)

    async def _handle_idle(self):
        enemies = self.get_enemies_in_radius()
        if len(enemies) > 0:
            self.transition_to(STATE_ATTACKING, {"target": enemies[0][1]})
        else:
            target = self.game_map.find_target()
            if target:
                self.transition_to(STATE_MOVING, {"target": target})
            else:
                self.action_taken = True

    async def _handle_attacking(self):
        target = self.state_data.get("target")
        enemies = self.get_enemies_in_radius()
        if target:
            target_near = [e for e in enemies if e[1] == target]
            if target_near:
                fb = self.shoot_enemies([target_near[0]])
                self.action_taken = True
                if fb:
                    self.transition_to(STATE_IDLE, {})
                else:
                    self.transition_to(STATE_IDLE, {})
            else:
                path = maptools.bfs_path(self.game_map.grid, self.pos, target, self._get_blocked_cells())
                if path:
                    self.transition_to(STATE_MOVING, {"target": target})
                else:
                    self.transition_to(STATE_IDLE, {})
        elif len(enemies) > 0:
            fb = self.shoot_enemies(enemies)
            self.action_taken = True
            if fb:
                self.transition_to(STATE_IDLE, {})
            else:
                self.transition_to(STATE_IDLE, {})
        else:
            self.transition_to(STATE_IDLE, {})

    async def _handle_moving(self):
        target = self.state_data.get("target")
        if not target:
            self.transition_to(STATE_IDLE, {})
            return
        path = maptools.bfs_path(self.game_map.grid, self.pos, target, self._get_blocked_cells())
        if path:
            nr, nc = path[0]
            result = self.move_tool.invoke({"x": nr, "y": nc})
            self.action_taken = True
            if result == "Успешный шаг.":
                self.state_data["path"] = path[1:]
                if len(self.state_data["path"]) == 0:
                    self.transition_to(STATE_IDLE, {})
            else:
                if self.sim.map.is_door(nr, nc):
                    self.open_door_tool.invoke({"x": nr, "y": nc})
        else:
            self.transition_to(STATE_IDLE, {})

    async def _handle_retreating(self):
        nxt = self.get_safest_neighbor(prefer_cover=True)
        if nxt is None:
            self.action_taken = True
            self.transition_to(STATE_IDLE, {})
            return
        result = self.move_tool.invoke({"x": nxt[0], "y": nxt[1]})
        self.action_taken = True
        if result == "Успешный шаг.":
            enemies = self.get_enemies_in_radius()
            if len(enemies) == 0:
                self.transition_to(STATE_IDLE, {})
        else:
            if self.sim.map.is_door(nxt[0], nxt[1]):
                self.open_door_tool.invoke({"x": nxt[0], "y": nxt[1]})
            self.transition_to(STATE_IDLE, {})


class AgentMedic(AgentFSMBase):
    def __init__(self, pos, name, squad, sim):
        super().__init__(pos, name, squad, sim, "Medic", 0, 4, 1)
        self.heal_agent_tool = action_tools.create_heal_agent_tool(self, self.squad)

    async def _handle_idle(self):
        wounded = None
        for ag in self.squad.agents:
            if ag is not self and ag.hp < ag.max_hp:
                dist = abs(ag.pos[0] - self.pos[0]) + abs(ag.pos[1] - self.pos[1])
                if dist <= 1:
                    self.transition_to(STATE_HEALING, {"target": ag.pos})
                    return
                if dist <= 3 and (wounded is None or dist < abs(wounded.pos[0] - self.pos[0]) + abs(wounded.pos[1] - self.pos[1])):
                    wounded = ag
        if wounded:
            path = maptools.bfs_path(self.game_map.grid, self.pos, wounded.pos, self._get_blocked_cells())
            if path:
                self.transition_to(STATE_MOVING, {"target": wounded.pos})
                return
        target = self.game_map.find_target()
        if target and self.pos != target:
            self.transition_to(STATE_MOVING, {"target": target})
        else:
            self.action_taken = True

    async def _handle_healing(self):
        target = self.state_data.get("target")
        if not target:
            self.transition_to(STATE_IDLE, {})
            return
        for ag in self.squad.agents:
            if ag.pos == target and ag.hp < ag.max_hp:
                result = self.heal_agent_tool.invoke({"x": ag.pos[0], "y": ag.pos[1]})
                self.action_taken = True
                self.transition_to(STATE_IDLE, {})
                return
        self.transition_to(STATE_IDLE, {})

    async def _handle_moving(self):
        target = self.state_data.get("target")
        if not target:
            self.transition_to(STATE_IDLE, {})
            return
        path = maptools.bfs_path(self.game_map.grid, self.pos, target, self._get_blocked_cells())
        if path:
            nr, nc = path[0]
            result = self.move_tool.invoke({"x": nr, "y": nc})
            self.action_taken = True
            if result == "Успешный шаг.":
                self.state_data["path"] = path[1:]
                if len(self.state_data["path"]) == 0:
                    self.transition_to(STATE_IDLE, {})
            else:
                if self.sim.map.is_door(nr, nc):
                    self.open_door_tool.invoke({"x": nr, "y": nc})
        else:
            self.transition_to(STATE_IDLE, {})

    async def _handle_retreating(self):
        nxt = self.get_safest_neighbor(prefer_cover=True)
        if nxt is None:
            self.action_taken = True
            self.transition_to(STATE_IDLE, {})
            return
        result = self.move_tool.invoke({"x": nxt[0], "y": nxt[1]})
        self.action_taken = True
        if result == "Успешный шаг.":
            enemies = self.get_enemies_in_radius()
            if len(enemies) == 0:
                self.transition_to(STATE_IDLE, {})
        else:
            if self.sim.map.is_door(nxt[0], nxt[1]):
                self.open_door_tool.invoke({"x": nxt[0], "y": nxt[1]})
            self.transition_to(STATE_IDLE, {})


class AgentEngineer(AgentFSMBase):
    def __init__(self, pos, name, squad, sim):
        super().__init__(pos, name, squad, sim, "Engineer", 1, 4, 1)
        self.place_door_tool = action_tools.create_place_door_tool(self, self.squad, self.game_map)
        self.place_cover_tool = action_tools.create_place_cover_tool(self, self.squad, self.game_map)

    async def _handle_idle(self):
        r, c = self.pos
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if not self.game_map.is_in_bounds(nr, nc):
                continue
            cell = self.game_map.get_cell(nr, nc)
            if cell == "EMPTY":
                self.transition_to(STATE_BUILDING, {"action": "cover", "pos": (nr, nc)})
                return
            if cell == "DOOR":
                self.transition_to(STATE_BUILDING, {"action": "door", "pos": (nr, nc)})
                return
        target = self.game_map.find_target()
        if target and self.pos != target:
            self.transition_to(STATE_MOVING, {"target": target})
        else:
            self.action_taken = True

    async def _handle_building(self):
        action = self.state_data.get("action")
        pos = self.state_data.get("pos")
        if not pos:
            self.transition_to(STATE_IDLE, {})
            return
        if action == "cover":
            result = self.place_cover_tool.invoke({"x": pos[0], "y": pos[1]})
            self.action_taken = True
        elif action == "door":
            result = self.place_door_tool.invoke({"x": pos[0], "y": pos[1]})
            self.action_taken = True
        self.transition_to(STATE_IDLE, {})

    async def _handle_moving(self):
        target = self.state_data.get("target")
        if not target:
            self.transition_to(STATE_IDLE, {})
            return
        path = maptools.bfs_path(self.game_map.grid, self.pos, target, self._get_blocked_cells())
        if path:
            nr, nc = path[0]
            result = self.move_tool.invoke({"x": nr, "y": nc})
            self.action_taken = True
            if result == "Успешный шаг.":
                self.state_data["path"] = path[1:]
                if len(self.state_data["path"]) == 0:
                    self.transition_to(STATE_IDLE, {})
            else:
                if self.sim.map.is_door(nr, nc):
                    self.open_door_tool.invoke({"x": nr, "y": nc})
        else:
            self.transition_to(STATE_IDLE, {})

    async def _handle_retreating(self):
        nxt = self.get_safest_neighbor(prefer_cover=True)
        if nxt is None:
            self.action_taken = True
            self.transition_to(STATE_IDLE, {})
            return
        result = self.move_tool.invoke({"x": nxt[0], "y": nxt[1]})
        self.action_taken = True
        if result == "Успешный шаг.":
            enemies = self.get_enemies_in_radius()
            if len(enemies) == 0:
                self.transition_to(STATE_IDLE, {})
        else:
            if self.sim.map.is_door(nxt[0], nxt[1]):
                self.open_door_tool.invoke({"x": nxt[0], "y": nxt[1]})
            self.transition_to(STATE_IDLE, {})
