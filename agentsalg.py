import asyncio
import maptools
import agenttools


class AgentCommander:
    def __init__(self,squad):
        self.squad = squad

    async def make_decision(self):
        frontiers = maptools.get_frontier(self.squad.map)
        enemies = maptools.get_all_enemies(self.squad.map)
        target = maptools.get_target(self.squad.map)
        for ag in self.squad.agents:
            if len(self.squad.orders[ag.name])>0:
                continue
            if ag.agent_class == "Assault":
                if enemies:
                    nearest_enemy = sorted(enemies,key=lambda e: abs(e[0] - ag.pos[0]) + abs(e[1] - ag.pos[1]))[0]
                    path_to_enemy = maptools.bfs_path(self.squad.map, ag.pos, nearest_enemy)
                    self.squad.orders[ag.name] = path_to_enemy
            elif ag.agent_class == "Recon":
                if frontiers:
                    nearest_frontier = sorted(frontiers,key=lambda e:abs(e[0] - ag.pos[0]) + abs(e[1] - ag.pos[1]))[0]
                    path_to_frontier = maptools.bfs_path(self.squad.map,ag.pos,nearest_frontier)
                    self.squad.orders[ag.name] = path_to_frontier
                    frontiers.remove(nearest_frontier)
                     
class AgentSolder():
    def __init__(self,pos,name,squad,sim,agent_class,recognise_radius,view_radius,shoot_max_radius):
        self.recognise_radius=recognise_radius
        self.view_radius=view_radius
        self.shoot_max_radius=shoot_max_radius
        self.agent_class=agent_class
        self.squad=squad
        self.sim=sim
        self.pos=pos
        self.name=name
        self.hp = 1
        self.move_tool = agenttools.create_move_tool(self,self.squad,self.sim.map)
        self.send_report = agenttools.create_send_report_tool(self,self.squad)
        self.shoot_enemy = agenttools.create_shoot_enemy_tool(self,self.squad,self.squad.sim,self.shoot_max_radius)

class AgentRecon(AgentSolder):
    def __init__(self,pos,name,squad,sim):
        super().__init__(pos,name,squad,sim,"Recon",3,1,1)

    async def make_decision(self):
        await asyncio.sleep(0)
        maptools.update_map(self.sim,self.squad,self,self.recognise_radius)
        if len(maptools.get_enemies_in_radius(self.squad.map, self.pos, self.view_radius))>0:
            danger_map = maptools.find_dangerous_cells(self.squad.map, self.pos, self.view_radius)
            r, c = self.pos
            candidates = []
            for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                nr, nc = r + dr, c + dc
                if f"[{nr},{nc}]" in danger_map.keys():
                    candidates.append((danger_map[f"[{nr},{nc}]"], (nr, nc)))
            if candidates:
                candidates.sort(key=lambda item: item[0])
                self.move_tool.invoke({"x": candidates[0][1][0], "y": candidates[0][1][1]})
                self.squad.orders[self.name] = []
        else:
            if len(self.squad.orders[self.name])>0:
                self.move_tool.invoke({"x": self.squad.orders[self.name][0][0], "y": self.squad.orders[self.name][0][1]})
                self.squad.orders[self.name]=self.squad.orders[self.name][:-1]

        

class AgentAssault(AgentSolder):
    def __init__(self,pos,name,squad,sim):
        super().__init__(pos,name,squad,sim,"Assault",1,1,3)

    async def make_decision(self):
        await asyncio.sleep(0)
        maptools.update_map(self.sim,self.squad,self,self.recognise_radius)
        enemies = maptools.get_enemies_in_radius(self.squad.map, self.pos, self.view_radius)
        if len(enemies)>0:
            candidates = []
            for e in enemies:
                if maptools.has_line_of_sight(self.sim.map,self.pos[0],self.pos[1],e[0],e[1]):
                    candidates.append((e,abs(e[0] - self.pos[0]) + abs(e[1] - self.pos[1])))
            if candidates:
                candidates.sort(key=lambda item: item[1])
                self.shoot_enemy.invoke({"x": candidates[0][0][0], "y": candidates[0][0][1]})
                self.squad.orders[self.name] = []
        else:
            if len(self.squad.orders[self.name])>0:
                self.move_tool.invoke({"x": self.squad.orders[self.name][0][0], "y": self.squad.orders[self.name][0][1]})
                self.squad.orders[self.name]=self.squad.orders[self.name][:-1]