class CommunicationChannelAI:
    def __init__(self, sim=None):
        self.sim = sim
        self.message_history = []
        self.inboxes = {}
        self.next_agent_queue = []

    def send_message(self, from_agent, to_agent_name, message):
        target_agent = None
        if self.sim is not None:
            for sq in self.sim.squads.values():
                for ag in sq.agents:
                    if ag.name == to_agent_name:
                        target_agent = ag
                        break
        if target_agent is None:
            return f"Агент {to_agent_name} не найден."
        msg = {
            "type": "message",
            "from": from_agent.name,
            "to": to_agent_name,
            "content": message,
            "step": getattr(from_agent, "sim", None).step_num if hasattr(from_agent, "sim") else 0,
        }
        self.message_history.append(msg)
        self.inboxes.setdefault(to_agent_name, []).append(msg)
        self.next_agent_queue.append(target_agent)
        return f"Сообщение отправлено {to_agent_name}."

    def send_order(self, from_agent, to_agent_name, order):
        return self.send_message(from_agent, to_agent_name, order)

    def send_message_broadcast(self, from_agent, message):
        targets = []
        if self.sim is not None:
            for sq in self.sim.squads.values():
                for ag in sq.agents:
                    if ag.name != from_agent.name:
                        targets.append(ag)
        msg = {
            "type": "broadcast",
            "from": from_agent.name,
            "to": "all",
            "content": message,
            "step": getattr(from_agent, "sim", None).step_num if hasattr(from_agent, "sim") else 0,
        }
        self.message_history.append(msg)
        for ag in targets:
            self.inboxes.setdefault(ag.name, []).append(msg)
            self.next_agent_queue.append(ag)
        return f"Сообщение отправлено всем ({len(targets)} агентов)."

    def get_inbox(self, agent_name):
        return list(self.inboxes.get(agent_name, []))

    def clear_inbox(self, agent_name):
        if agent_name in self.inboxes:
            del self.inboxes[agent_name]

    def get_next_agent(self):
        if self.next_agent_queue:
            return self.next_agent_queue.pop(0)
        return None

    def get_history(self):
        return list(self.message_history)

    def get_agent_state(self, agent_name):
        if self.sim is None:
            return None
        for sq in self.sim.squads.values():
            for ag in sq.agents:
                if ag.name == agent_name:
                    return {
                        "name": ag.name,
                        "pos": ag.pos,
                        "hp": ag.hp,
                        "max_hp": ag.max_hp,
                        "agent_class": ag.agent_class,
                    }
        return None

    def get_all_agents_state(self):
        if self.sim is None:
            return {}
        result = {}
        for sq_name, sq in self.sim.squads.items():
            result[sq_name] = {}
            for ag in sq.agents:
                result[sq_name][ag.name] = {
                    "pos": ag.pos,
                    "hp": ag.hp,
                    "max_hp": ag.max_hp,
                    "agent_class": ag.agent_class,
                }
        return result

    def get_map_state(self):
        if self.sim is None:
            return None
        return self.sim.map

    def get_step_num(self):
        if self.sim is None:
            return 0
        return self.sim.step_num

    def get_target_pos(self):
        if self.sim is None:
            return None
        return self.sim.map.find_target()
