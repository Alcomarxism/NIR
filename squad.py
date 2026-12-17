from agents import agentsai
from agents import agentsalg
from metrics import MetricsCollectorAI, MetricsCollectorAlg
from map.memorymap import MemoryMap
from agents.communication_ai import CommunicationChannelAI


class Squad():
    def __init__(self, sim, squad_name, recons_start_pos, assault_start_pos):
        self.squad_name = squad_name
        self.sim = sim
        self.map = MemoryMap(len(sim.map))
        self.logs = []
        self.communication_channel = CommunicationChannelAI(sim)

    def get_logs(self):
        logs = []
        for ag in self.agents:
            logs.append("Имя: " + ag.name)
            logs.append("Позиция: " + str(ag.pos))
            logs.append("HP: " + str(ag.hp))
            logs.append("")
        logs += self.logs
        return logs

    def expire_markers(self, step_num, max_age=2):
        if hasattr(self.map, "expire_markers"):
            self.map.expire_markers(self.agents, step_num, max_age)

    async def step(self):
        self.metrics_collector.start_step()
        self.expire_markers(getattr(self.sim, "step_num", 0))

        for a in self.agents:
            a.action_taken_env = False
            a.action_taken_comm = False

        if self.communication_channel is not None:
            while True:
                next_agent = self.communication_channel.get_next_agent()
                if next_agent is None:
                    break
                if not next_agent.action_taken_env and not next_agent.action_taken_comm:
                    next_agent.action_taken_env = False
                    next_agent.action_taken_comm = False
                    await next_agent.make_decision()

        max_iterations = len(self.agents) * 5
        iteration = 0
        while iteration < max_iterations:
            iteration += 1
            all_done = True
            for a in list(self.agents):
                if not a.action_taken_env and not a.action_taken_comm:
                    all_done = False
                    await a.make_decision()
            if all_done:
                break

        self.metrics_collector.end_step()

        target = self.map.get_target()
        commander = getattr(self, "commander", None)
        if commander is not None and target is not None:
            if commander.pos == target and commander.hp > 0:
                self.metrics_collector.record_commander_target_hold(True)
                if self.metrics_collector.commander_target_hold_steps >= 5:
                    self.sim.is_finished = True
            else:
                self.metrics_collector.record_commander_target_hold(False)
        if commander is not None and commander.hp <= 0:
            self.sim.is_finished = True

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
        commander = getattr(self, "commander", None)
        if commander is not None and self.communication_channel is not None:
            self.communication_channel.send_message(
                agent_to_remove,
                commander.name,
                f"Убит в {agent_to_remove.pos}",
            )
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
    def __init__(self, sim, squad_name, recons_start_pos, assault_start_pos, medic_start_pos, commander_start_pos, engineer_start_pos, llm, max_context):
        super().__init__(sim, squad_name, recons_start_pos, assault_start_pos)
        self.metrics_collector = MetricsCollectorAI(self)
        self.llm = llm
        self.communication_channel = CommunicationChannelAI(sim)
        self.commander = agentsai.AgentCommander(llm, max_context, commander_start_pos[0], squad_name + " Commander", self, sim, self.communication_channel)
        recons = [agentsai.AgentRecon(llm, max_context, recons_start_pos[i], squad_name + " Recon" + str(i), self, sim, self.communication_channel) for i in range(len(recons_start_pos))]
        assaults = [agentsai.AgentAssault(llm, max_context, assault_start_pos[i], squad_name + " Assault" + str(i), self, sim, self.communication_channel) for i in range(len(assault_start_pos))]
        medics = [agentsai.AgentMedic(llm, max_context, medic_start_pos[i], squad_name + " Medic" + str(i), self, sim, self.communication_channel) for i in range(len(medic_start_pos))]
        engineers = [agentsai.AgentEngineer(llm, max_context, engineer_start_pos[i], squad_name + " Engineer" + str(i), self, sim, self.communication_channel) for i in range(len(engineer_start_pos))]
        self.agents = recons + assaults + medics + engineers + [self.commander]


class SquadAlg(Squad):
    def __init__(self, sim, squad_name, recons_start_pos, assault_start_pos, medic_start_pos, commander_start_pos, engineer_start_pos):
        super().__init__(sim, squad_name, recons_start_pos, assault_start_pos)
        self.metrics_collector = MetricsCollectorAlg(self)
        self.communication_channel = None
        self.map = sim.map
        self.commander = agentsalg.AgentCommander(commander_start_pos[0], squad_name + " Commander", self, sim)
        recons = [agentsalg.AgentRecon(recons_start_pos[i], squad_name + " Recon" + str(i), self, sim) for i in range(len(recons_start_pos))]
        assaults = [agentsalg.AgentAssault(assault_start_pos[i], squad_name + " Assault" + str(i), self, sim) for i in range(len(assault_start_pos))]
        medics = [agentsalg.AgentMedic(medic_start_pos[i], squad_name + " Medic" + str(i), self, sim) for i in range(len(medic_start_pos))]
        engineers = [agentsalg.AgentEngineer(engineer_start_pos[i], squad_name + " Engineer" + str(i), self, sim) for i in range(len(engineer_start_pos))]
        self.agents = recons + assaults + medics + engineers + [self.commander]
