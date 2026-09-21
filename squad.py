import agents
import metrics

class Squad():
    def __init__(self,model,max_context,temp, sim,squad_name,recons_start_pos,assault_start_pos):
        self.squad_name = squad_name
        self.metrics_collector = metrics.MetricsCollector(self)
        self.sim = sim
        self.map = [['?' for _ in range(len(sim.map))] for _ in range(len(sim.map))]
        recoons = {agents.AgentRecon(model,max_context,temp,recons_start_pos[i],squad_name+" Recoon"+str(i),self,self.sim) for i in range(len(recons_start_pos))}
        assaults = {agents.AgentAssault(model,max_context,temp,assault_start_pos[i],squad_name+" Assault"+str(i),self,self.sim) for i in range(len(assault_start_pos))}
        self.agents= recoons | assaults
        self.orders={ag.name: "Нет приказа" for ag in self.agents}
        self.reports={ag.name: "Нет отчета" for ag in self.agents}
        self.commander=agents.AgentCommander(model,max_context,temp,self)
        self.logs=[]
        
    def print_to_logs(self,text):
        print(text)
        self.logs.append(text)

    def get_logs(self):
        logs=[]
        for ag in self.agents:
            logs.append("Имя: "+ag.name)
            logs.append("Позиция: "+str(ag.pos))
            logs.append("Приказ: "+self.orders[ag.name])
            logs.append("Отчет: "+self.reports[ag.name])
            logs.append("")
        logs+=self.logs
        return logs

    def kill_agent(self,name):
        agent_to_remove = None
        for ag in self.agents:
            if ag.name == name:
                agent_to_remove = ag
                break
        if agent_to_remove:
            self.reports[name] = f"Убит в {agent_to_remove.pos}"
            self.agents.remove(agent_to_remove)
            self.orders.pop(name, None)
            self.metrics_collector.dead_agents += 1
    
    async def step(self):
        self.metrics_collector.start_step()
        await self.commander.make_decision()    
        for a in  self.agents:
            await a.make_decision()  
        self.metrics_collector.end_step()
 
