from agents import agentsai
from agents import agentsalg
from metrics import MetricsCollectorAI, MetricsCollectorAlg
from map.memorymap import MemoryMap


class Squad():
    def __init__(self, sim, squad_name, recons_start_pos, assault_start_pos):
        self.squad_name = squad_name
        self.sim = sim
        self.map = MemoryMap(len(sim.map))
        self.logs = []
        self.markers = {}

    def get_logs(self):
        logs = []
        for ag in self.agents:
            logs.append("Имя: " + ag.name)
            logs.append("Позиция: " + str(ag.pos))
            logs.append("Приказ: " + str(getattr(ag, "order", "Нет приказа")))
            logs.append("HP: " + str(ag.hp))
            reports = getattr(self.commander, "reports", {})
            logs.append("Отчет: " + str(reports.get(ag.name, "Нет отчета")))
            logs.append("")
        logs += self.logs
        return logs

    def expire_markers(self, step_num, max_age=2):
        self.map.expire_markers(self.agents, step_num, max_age)

    def kill_agent(self, name):
        agent_to_remove = None
        for ag in self.agents:
            if ag.name == name:
                if getattr(ag, "hp", 1) > 1:
                    ag.hp = ag.hp - 1
                    return False
                agent_to_remove = ag
                break
        if agent_to_remove is None:
            return False
        # Отчет о смерти отправляется командиру
        commander = getattr(self, "commander", None)
        if commander is not None and hasattr(commander, "reports"):
            commander.reports[name] = f"Убит в {agent_to_remove.pos}"
        self.agents.remove(agent_to_remove)
        self.metrics_collector.dead_agents += 1
        return True

    def print_to_logs(self, text):
        print(text)
        self.logs.append(text)

    def get_agents_pos(self):
        pos = []
        for ag in self.agents:
            pos.append((ag.agent_class, ag.pos))
        return pos


class SquadAI(Squad):
    def __init__(self, sim, squad_name, recons_start_pos, assault_start_pos, medic_start_pos, commander_start_pos, llm, max_context):
        super().__init__(sim, squad_name, recons_start_pos, assault_start_pos)
        self.metrics_collector = MetricsCollectorAI(self)
        self.llm = llm
        self.commander = None
        self.commander = agentsai.AgentCommander(llm, max_context, commander_start_pos[0], squad_name + " Commander", self, sim)
        recons = [agentsai.AgentRecon(llm, max_context, recons_start_pos[i], squad_name + " Recon" + str(i), self, sim) for i in range(len(recons_start_pos))]
        assaults = [agentsai.AgentAssault(llm, max_context, assault_start_pos[i], squad_name + " Assault" + str(i), self, sim) for i in range(len(assault_start_pos))]
        medics = [agentsai.AgentMedic(llm, max_context, medic_start_pos[i], squad_name + " Medic" + str(i), self, sim) for i in range(len(medic_start_pos))]
        self.agents = recons + assaults + medics + [self.commander]
        self.commander.init_reports()

    async def step(self):
        self.metrics_collector.start_step()
        self.expire_markers(getattr(self.sim, "step_num", 0))
        for a in list(self.agents):
            await a.make_decision()
        self.metrics_collector.end_step()


class SquadAlg(Squad):
    def __init__(self, sim, squad_name, recons_start_pos, assault_start_pos, medic_start_pos, commander_start_pos):
        super().__init__(sim, squad_name, recons_start_pos, assault_start_pos)
        self.metrics_collector = MetricsCollectorAlg(self)
        self.commander = None
        self.commander = agentsalg.AgentCommander(commander_start_pos[0], squad_name + " Commander", self, sim)
        recons = [agentsalg.AgentRecon(recons_start_pos[i], squad_name + " Recon" + str(i), self, sim) for i in range(len(recons_start_pos))]
        assaults = [agentsalg.AgentAssault(assault_start_pos[i], squad_name + " Assault" + str(i), self, sim) for i in range(len(assault_start_pos))]
        medics = [agentsalg.AgentMedic(medic_start_pos[i], squad_name + " Medic" + str(i), self, sim) for i in range(len(medic_start_pos))]
        self.agents = recons + assaults + medics + [self.commander]
        self.commander.init_reports()

    async def step(self):
        self.metrics_collector.start_step()
        self.expire_markers(getattr(self.sim, "step_num", 0))
        for a in list(self.agents):
            await a.make_decision()
        self.metrics_collector.end_step()
