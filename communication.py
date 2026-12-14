class CommunicationChannel:
    def __init__(self, sim=None):
        self.sim = sim
        self.orders = {}
        self.reports = {}
        self.message_history = []
        self.delivery_delay = 0

    def send_order(self, from_agent, to_agent_name, order):
        if not hasattr(from_agent, "agent_class") or from_agent.agent_class != "Commander":
            return "Только командир может отдавать приказы."
        self.orders[to_agent_name] = order
        self.message_history.append({
            "type": "order",
            "from": from_agent.name,
            "to": to_agent_name,
            "content": order,
            "step": getattr(from_agent, "sim", None).step_num if hasattr(from_agent, "sim") else 0,
        })
        return f"Приказ для {to_agent_name} передан через канал связи."

    def send_report(self, from_agent, report_text, is_completed):
        self.reports[from_agent.name] = report_text
        self.message_history.append({
            "type": "report",
            "from": from_agent.name,
            "to": "Commander",
            "content": report_text,
            "completed": is_completed,
            "step": getattr(from_agent, "sim", None).step_num if hasattr(from_agent, "sim") else 0,
        })
        return "Отчет передан через канал связи."

    def get_order(self, agent_name):
        return self.orders.get(agent_name, "Нет приказа")

    def get_report(self, agent_name):
        return self.reports.get(agent_name, "Нет отчета")

    def clear_order(self, agent_name):
        if agent_name in self.orders:
            del self.orders[agent_name]

    def clear_report(self, agent_name):
        if agent_name in self.reports:
            del self.reports[agent_name]

    def get_history(self):
        return list(self.message_history)

    def get_orders_for_commander(self):
        return dict(self.orders)

    def get_reports_for_commander(self):
        return dict(self.reports)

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
                        "order": self.get_order(ag.name),
                        "report": self.get_report(ag.name),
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
                    "order": self.get_order(ag.name),
                    "report": self.get_report(ag.name),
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


class AlgCommunicationChannel:
    def __init__(self, sim=None):
        self.sim = sim
        self.instructions = {}
        self.reports = {}
        self.message_history = []

    def send_instruction(self, from_agent, to_agent_name, instruction):
        if not hasattr(from_agent, "agent_class") or from_agent.agent_class != "Commander":
            return "Только командир может отдавать инструкции."
        self.instructions[to_agent_name] = instruction
        self.message_history.append({
            "type": "instruction",
            "from": from_agent.name,
            "to": to_agent_name,
            "content": instruction,
            "step": getattr(from_agent, "sim", None).step_num if hasattr(from_agent, "sim") else 0,
        })
        return f"Инструкция для {to_agent_name} передана."

    def send_report(self, from_agent, report_text, is_completed):
        self.reports[from_agent.name] = report_text
        self.message_history.append({
            "type": "report",
            "from": from_agent.name,
            "to": "Commander",
            "content": report_text,
            "completed": is_completed,
            "step": getattr(from_agent, "sim", None).step_num if hasattr(from_agent, "sim") else 0,
        })
        return "Отчет передан через канал связи."

    def get_instruction(self, agent_name):
        return self.instructions.get(agent_name, None)

    def get_report(self, agent_name):
        return self.reports.get(agent_name, "Нет отчета")

    def clear_instruction(self, agent_name):
        if agent_name in self.instructions:
            del self.instructions[agent_name]

    def clear_report(self, agent_name):
        if agent_name in self.reports:
            del self.reports[agent_name]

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
                        "instruction": self.get_instruction(ag.name),
                        "report": self.get_report(ag.name),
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
                    "instruction": self.get_instruction(ag.name),
                    "report": self.get_report(ag.name),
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
