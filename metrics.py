import time


class MetricsCollectorBase:
    def __init__(self, squad):
        self.squad = squad
        self.enemies_killed = 0
        self.dead_agents = 0
        self.true_move = 0
        self.false_move = 0
        self.num_steps = 0
        self.true_shoot = 0
        self.false_shoot = 0
        self.true_orders = 0
        self.false_orders = 0
        self.true_heal = 0
        self.false_heal = 0
        self.total_steps_time = 0
        self.start_time = 0
        self.map_pr = 0
        self.true_response = 0
        self.false_response = 0

    def update_map_pr(self):
        dsc = 0
        for r in self.squad.map:
            for ceil in r:
                if ceil != '?':
                    dsc += 1
        self.map_pr = dsc / (len(self.squad.map) * len(self.squad.map))

    def start_step(self):
        self.start_time = time.perf_counter()

    def end_step(self):
        end_time = time.perf_counter()
        self.total_steps_time += end_time - self.start_time
        self.update_map_pr()
        self.num_steps += 1

    def get_text_metrics(self):
        tm = []
        tm.append("Шаг моделирования: %i" % self.num_steps)
        tm.append("Среднее время, затраченное на шаг моделирования: %.2f с" % (0 if self.num_steps == 0 else self.total_steps_time / self.num_steps))
        tm.append("Процент корректно составленных ответов: %.2f%%" % (0 if self.true_response + self.false_response == 0 else self.true_response / (self.true_response + self.false_response) * 100))
        tm.append("Процент корректных перемещений: %.2f%%" % (0 if self.true_move + self.false_move == 0 else self.true_move / (self.true_move + self.false_move) * 100))
        tm.append("Процент корректных выстрелов: %.2f%%" % (0 if self.true_shoot + self.false_shoot == 0 else self.true_shoot / (self.true_shoot + self.false_shoot) * 100))
        tm.append("Процент успешно выполненных приказов: %.2f%%" % (0 if self.true_orders + self.false_orders == 0 else self.true_orders / (self.true_orders + self.false_orders) * 100))
        tm.append("Процент успешного лечения: %.2f%%" % (0 if self.true_heal + self.false_heal == 0 else self.true_heal / (self.true_heal + self.false_heal) * 100))
        tm.append("Процент исследованной карты: %.2f%%" % (self.map_pr * 100))
        tm.append("Потеряно агентов: %i" % self.dead_agents)
        tm.append("Противников ликвидировано: %i" % self.enemies_killed)
        return tm


class MetricsCollectorAI(MetricsCollectorBase):
    def __init__(self, squad):
        super().__init__(squad)
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.total_tokens = 0
        self.total_llm_calls = 0

    def record_tokens(self, info):
        if not isinstance(info, dict):
            info = {}
        prompt_tokens = info.get("prompt_eval_count", info.get("input_tokens", 0))
        completion_tokens = info.get("eval_count", info.get("output_tokens", 0))
        total_tokens = prompt_tokens + completion_tokens
        self.total_prompt_tokens += prompt_tokens
        self.total_completion_tokens += completion_tokens
        self.total_tokens += total_tokens
        self.total_llm_calls += 1

    def get_text_metrics(self):
        tm = super().get_text_metrics()
        tm.insert(1, "Среднее количество токенов, затраченное на шаг:  %.2f" % (0 if self.num_steps == 0 else self.total_tokens / self.num_steps))
        return tm


class MetricsCollectorAlg(MetricsCollectorBase):
    pass
