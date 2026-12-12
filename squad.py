import agentsai
import agentsalg
import metrics


class Squad():
    def __init__(self,sim,squad_name,recons_start_pos,assault_start_pos):
        self.squad_name = squad_name
        self.metrics_collector = metrics.MetricsCollector(self)
        self.sim = sim
        self.map = [['?' for _ in range(len(sim.map))] for _ in range(len(sim.map))]
        self.logs=[]
        self.reports={}
        self.markers={}

    def get_logs(self):
            logs=[]
            for ag in self.agents:
                logs.append("Имя: "+ag.name)
                logs.append("Позиция: "+str(ag.pos))
                logs.append("Приказ: "+str(self.orders[ag.name]))
                logs.append("HP:"+str(ag.hp))
                logs.append("Отчет: "+self.reports[ag.name])
                logs.append("")
            logs+=self.logs
            return logs

    def expire_markers(self,step_num,max_age=2):
        for pos in list(self.markers):
            if step_num - self.markers[pos] > max_age:
                r, c = pos
                if self.map[r][c] in ("ENEMY", "ALLY"):
                    self.map[r][c] = "EMPTY"
                del self.markers[pos]
    
    def kill_agent(self,name):
        agent_to_remove = None
        for ag in self.agents:
            if ag.name == name:
                if getattr(ag, "hp", 1)>1:
                    ag.hp = ag.hp-1
                    return False
                agent_to_remove = ag
                break
        if agent_to_remove is None:
            return False
        self.reports[name] = f"Убит в {agent_to_remove.pos}"
        self.agents.remove(agent_to_remove)
        self.orders.pop(name, None)
        self.metrics_collector.dead_agents += 1
        return True

    def print_to_logs(self,text):
        print(text)
        self.logs.append(text)

    def get_agents_pos(self):
        pos = []
        for ag in self.agents:
            pos.append((ag.agent_class,ag.pos))
        return pos
    
class SquadAI(Squad):
    def __init__(self,sim,squad_name,recons_start_pos,assault_start_pos,medic_start_pos,llm,max_context):
        super().__init__(sim,squad_name,recons_start_pos,assault_start_pos)
        self.llm = llm
        recoons = {agentsai.AgentRecon(llm,max_context,recons_start_pos[i],squad_name+" Recon"+str(i),self,sim) for i in range(len(recons_start_pos))}
        assaults = {agentsai.AgentAssault(llm,max_context,assault_start_pos[i],squad_name+" Assault"+str(i),self,sim) for i in range(len(assault_start_pos))}
        medics = {agentsai.AgentMedic(llm,max_context,medic_start_pos[i],squad_name+" Medic"+str(i),self,sim) for i in range(len(medic_start_pos))}
        self.agents= recoons | assaults | medics
        self.orders={ag.name: "Нет приказа" for ag in self.agents}
        self.reports={ag.name: "Нет отчета" for ag in self.agents}
        self.commander=agentsai.AgentCommander(llm,max_context,self)

    async def step(self):
        self.metrics_collector.start_step()
        self.expire_markers(getattr(self.sim, "step_num", 0))
        await self.commander.make_decision()    
        for a in  list(self.agents):
            await a.make_decision()  
        self.metrics_collector.end_step()
    

class SquadAlg(Squad):
    def __init__(self,sim,squad_name,recons_start_pos,assault_start_pos,medic_start_pos):
        super().__init__(sim,squad_name,recons_start_pos,assault_start_pos)
        recoons = {agentsalg.AgentRecon(recons_start_pos[i],squad_name+" Recon"+str(i),self,sim) for i in range(len(recons_start_pos))}
        assaults = {agentsalg.AgentAssault(assault_start_pos[i],squad_name+" Assault"+str(i),self,sim) for i in range(len(assault_start_pos))}
        medics = {agentsalg.AgentMedic(medic_start_pos[i],squad_name+" Medic"+str(i),self,sim) for i in range(len(medic_start_pos))}
        self.agents= recoons | assaults | medics
        self.orders={ag.name: [] for ag in self.agents}
        self.reports={ag.name: "Нет отчета" for ag in self.agents}
        self.commander=agentsalg.AgentCommander(self)
    
    async def step(self):
        self.metrics_collector.start_step()
        self.expire_markers(getattr(self.sim, "step_num", 0))
        await self.commander.make_decision()    
        for a in  list(self.agents):
            await a.make_decision()  
        self.metrics_collector.end_step()