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
        self.useless_steps = 0
        self.cover_contacts = 0
        self.commander_target_hold_steps = 0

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

    def record_cover_contact(self):
        self.cover_contacts += 1

    def record_useless_step(self):
        self.useless_steps += 1

    def record_commander_target_hold(self, is_holding):
        if is_holding:
            self.commander_target_hold_steps += 1
        else:
            self.commander_target_hold_steps = 0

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
        tm.append("Бесполезных шагов: %i" % self.useless_steps)
        tm.append("Контактов с укрытием (COVER): %i" % self.cover_contacts)
        tm.append("Шаги командира на цели: %i" % self.commander_target_hold_steps)
        survivors = [ag for ag in self.squad.agents if ag.hp > 0]
        avg_hp = sum(ag.hp for ag in survivors) / len(survivors) if survivors else 0
        tm.append("Средний HP выживших: %.2f" % avg_hp)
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
        self.llm_retries = 0
        self.coordination_messages = 0
        self.coordination_effective = 0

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

    def record_llm_retry(self):
        self.llm_retries += 1

    def record_coordination_message(self, effective=False):
        self.coordination_messages += 1
        if effective:
            self.coordination_effective += 1

    def get_text_metrics(self):
        tm = super().get_text_metrics()
        tm.insert(1, "Среднее количество токенов, затраченное на шаг:  %.2f" % (0 if self.num_steps == 0 else self.total_tokens / self.num_steps))
        tm.insert(2, "Вызовов LLM на шаг: %.2f" % (0 if self.num_steps == 0 else self.total_llm_calls / self.num_steps))
        tm.insert(3, "Повторов запроса к LLM: %i" % self.llm_retries)
        tm.append("Сообщений координации: %i" % self.coordination_messages)
        tm.append("Эффективных сообщений координации: %i" % self.coordination_effective)
        return tm


class MetricsCollectorAlg(MetricsCollectorBase):
    def __init__(self, squad):
        super().__init__(squad)
        self.planning_time_ms = 0.0
        self.pathfinding_calls = 0
        self.fsm_transitions = 0
        self.state_steps = {}

    def start_step(self):
        super().start_step()
        from map import maptools
        maptools.reset_pathfinding_calls()

    def end_step(self):
        super().end_step()
        from map import maptools
        self.pathfinding_calls += maptools.get_pathfinding_calls()

    def record_planning_time(self, ms):
        self.planning_time_ms += ms

    def record_pathfinding_call(self):
        self.pathfinding_calls += 1

    def record_fsm_transition(self):
        self.fsm_transitions += 1

    def record_state_step(self, state_name):
        self.state_steps[state_name] = self.state_steps.get(state_name, 0) + 1

    def get_text_metrics(self):
        tm = super().get_text_metrics()
        tm.insert(1, "Время планирования на шаг: %.2f мс" % (0 if self.num_steps == 0 else self.planning_time_ms / self.num_steps))
        tm.insert(2, "Вызовов поиска пути на шаг: %.2f" % (0 if self.num_steps == 0 else self.pathfinding_calls / self.num_steps))
        tm.append("Переходов состояний FSM: %i" % self.fsm_transitions)
        state_info = ", ".join("%s:%i" % (k, v) for k, v in sorted(self.state_steps.items()))
        tm.append("Шаги по состояниям: %s" % state_info)
        return tm
