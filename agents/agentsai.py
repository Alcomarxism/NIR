from langchain_core.prompts import PromptTemplate
from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.messages import SystemMessage, HumanMessage, ToolMessage
import json
from agents import action_tools


class AgentBase():
    def __init__(self, llm, max_context, metrics_collector, prompt, max_messages_multiplier: int = 2):
        self.metrics_collector = metrics_collector
        self.max_context = max_context
        self.max_messages_multiplier = max_messages_multiplier
        self.llm = llm
        self.prompt = prompt
        self.chat_history = InMemoryChatMessageHistory()

    def _build_messages(self, current_human_msg: HumanMessage):
        prompt_str = self.prompt.format()
        system_msg = SystemMessage(content=prompt_str)
        MAX_MESSAGES = self.max_context * self.max_messages_multiplier
        if len(self.chat_history.messages) > MAX_MESSAGES:
            self.chat_history.messages = self.chat_history.messages[-MAX_MESSAGES:]
        return [system_msg] + self.chat_history.messages + [current_human_msg]

    async def _call_llm(self, messages):
        response = None
        for attempt in range(3):
            try:
                response = await self.llm.ainvoke(messages)
                break
            except Exception as e:
                print(f"Ошибка при запросе к LLM (попытка {attempt+1}): {e}")
                self.metrics_collector.record_llm_retry()
        return response

    def _record_tokens(self, response):
        meta = getattr(response, "response_metadata", None) or {}
        info = getattr(response, "usage_metadata", None) or meta.get("info", meta)
        if not isinstance(info, dict):
            info = {}
        self.metrics_collector.record_tokens(info)

    async def make_decision(self):
        self.action_taken_env = False
        self.action_taken_comm = False
        self.messages_sent_this_step = 0
        if self.action_taken_env or self.action_taken_comm:
            return
        current_human_msg = self._build_current_human_msg()
        messages = self._build_messages(current_human_msg)
        response = await self._call_llm(messages)
        if response is None:
            self.metrics_collector.false_response += 1
            return
        self._record_tokens(response)
        self.chat_history.add_message(current_human_msg)
        self.chat_history.add_message(response)
        self._handle_response(response)
        self._post_handle_response()

    def _build_current_human_msg(self) -> HumanMessage:
        raise NotImplementedError

    def _get_tool(self, name: str):
        return None

    def _handle_response(self, response):
        try:
            if response.tool_calls:
                for tool_call in response.tool_calls:
                    tool = self._get_tool(tool_call["name"])
                    if tool is None:
                        tool_result = f"Неизвестный инструмент или лимит исчерпан: {tool_call['name']}"
                    else:
                        tool_result = tool.invoke(tool_call["args"])
                        if tool_call["name"] in ("send_message", "send_message_broadcast", "give_order"):
                            self.action_taken_comm = True
                            self.messages_sent_this_step += 1
                        else:
                            self.action_taken_env = True
                    self.chat_history.add_message(ToolMessage(content=str(tool_result), tool_call_id=tool_call["id"]))
            self.metrics_collector.true_response += 1
        except Exception as e:
            print(f"Ошибка выполнения инструментов: {e}")
            self.metrics_collector.false_response += 1

    def _post_handle_response(self):
        pass


class AgentSolder(AgentBase):
    def __init__(self, llm, max_context, pos, name, squad, sim, prompt, agent_class, max_hp, move_range, channel, tools=None, max_messages_multiplier=3):
        self.agent_class = agent_class
        self.squad = squad
        self.sim = sim
        self.pos = pos
        self.name = name
        self.max_hp = max_hp
        self.hp = max_hp
        self.order = "Нет приказа"
        self.channel = channel
        self.move_range = move_range
        self.action_taken_env = False
        self.action_taken_comm = False
        self.messages_sent_this_step = 0
        self.max_messages_per_step = 5 if agent_class == "Commander" else 1
        llm = llm.bind_tools(tools)
        super().__init__(llm, max_context, squad.metrics_collector, prompt, max_messages_multiplier=max_messages_multiplier)

    def _get_tool(self, name: str):
        if name == "move_to_cell":
            if self.action_taken_env:
                return None
            return self.move_tool
        if name == "send_message":
            if self.action_taken_comm or self.messages_sent_this_step >= self.max_messages_per_step:
                return None
            return self.send_message
        if name == "send_message_broadcast":
            if self.action_taken_comm or self.messages_sent_this_step >= self.max_messages_per_step:
                return None
            return self.send_message_broadcast
        if name == "wait":
            if self.action_taken_env:
                return None
            return self.wait_tool
        if name == "shoot_enemy" and hasattr(self, "shoot_enemy"):
            if self.action_taken_env:
                return None
            return self.shoot_enemy
        if name == "heal_agent" and hasattr(self, "heal_agent_tool"):
            if self.action_taken_env:
                return None
            return self.heal_agent_tool
        if name == "give_order" and hasattr(self, "give_order_tool"):
            if self.action_taken_comm or self.messages_sent_this_step >= self.max_messages_per_step:
                return None
            return self.give_order_tool
        if name == "open_door" and hasattr(self, "open_door_tool"):
            if self.action_taken_env:
                return None
            return self.open_door_tool
        if name == "place_door" and hasattr(self, "place_door_tool"):
            if self.action_taken_env:
                return None
            return self.place_door_tool
        if name == "place_cover" and hasattr(self, "place_cover_tool"):
            if self.action_taken_env:
                return None
            return self.place_cover_tool
        return None

    def _build_current_human_msg(self) -> HumanMessage:
        self.squad.map.update_from_gamemap(self.sim.map, self, None, self.sim.squads, self.sim.step_num)
        all_agents = self.channel.get_all_agents_state()
        inbox = self.channel.get_inbox(self.name)
        return HumanMessage(f"""Текущее состояние на ходу:
        - Текущая позиция: {self.pos}
        - Поле зрения: {json.dumps(self.squad.map.get_view(self.pos))}
        - Враги в поле зрения: {json.dumps(self.squad.map.get_enemies_in_radius(self.pos))}
        - Уровень опасности клеток: {json.dumps(self.squad.map.find_dangerous_cells(self.pos))}
        - Текущие сообщения от командира: {json.dumps(self.channel.get_inbox(self.name))}
        - HP: {self.hp}
        - Состояние всех агентов (через канал связи): {json.dumps(all_agents)}
        - Входящие сообщения: {json.dumps(inbox)}
        Оцени обстановку и выполни подходящее действие.""")

    def _post_handle_response(self):
        self.squad.map.update_from_gamemap(self.sim.map, self, None, self.sim.squads, self.sim.step_num)
        self.channel.clear_inbox(self.name)


class AgentCommander(AgentSolder):
    def __init__(self, llm, max_context, pos, name, squad, sim, channel):
        self.give_order_tool = action_tools.create_give_order_tool(self, squad, channel)
        self.move_tool = action_tools.create_move_tool(self, squad, sim.map, 1)
        self.send_message = action_tools.create_send_message_tool(self, squad, channel)
        self.send_message_broadcast = action_tools.create_send_message_broadcast_tool(self, squad, channel)
        self.wait_tool = action_tools.create_wait_tool(self)
        self.max_hp = 4
        self.hp = self.max_hp
        self.prompt = PromptTemplate(
            template="""Ты - командир отряда. Твоя цель - найти цель TARGET на карте и удерживать её.

Типы клеток на карте:
- EMPTY - пустая клетка, можно проходить.
- WALL - стена, нельзя проходить и стрелять сквозь неё.
- DOOR - закрытая дверь, нельзя проходить пока не открыта.
- COVER - укрытие, агент на такой клетке получает двойную защиту от стрельбы.
- TARGET - цель, которую нужно найти и удерживать.
- ENEMY - вражеский агент.

В твоем распоряжении 4 класса агентов:
- Recon (разведчик) - может пройти до 3 клеток за ход, исследует карту, отступает при встрече с врагом.
- Assault (штурмовик) - ходит на 1 клетку за ход, стреляет по врагам на расстоянии до 4 клеток.
- Medic (медик) - ходит на 1 клетку за ход, лечит союзников с HP < {max_hp} на расстоянии 1 клетки.
- Commander (ты) - ходит на 1 клетку за ход, координирует отряд.

Правила действий:
1. Разведчики исследуют границы неизвестной территории (фронтир). Если разведчик видит врага, он должен отступить на безопасную клетку, preferably на укрытие (COVER).
2. Штурмовики ищут и устраняют вражеских агентов. Старайся отправить нескольких штурмовиков на одного врага для численного перевеса. Штурмовики должны занимать укрытия (COVER) во время стрельбы.
3. Медик лечит раненых союзников (HP < {max_hp}) рядом с собой. Если раненых нет, медик выполняет обычные приказы и тоже стоит на укрытии если возможно.
4. Каждый агент может получить только одно сообщение за ход. Пока агент не отчитался о выполнении или несостоятельности приказа, не давай ему нового.
5. Для построения маршрута используй изученную карту.
6. Избегай столкновений агентов - не отправляй двух агентов на одну клетку.
7. Старайся positioning агентов на клетках укрытия (COVER) для защиты от вражеской стрельбы.

Используй send_message(name, message) для отправки сообщения конкретному агенту.
Используй send_message_broadcast(message) для отправки сообщения всем агентам сразу.
Используй wait() если хочешь пропустить ход.
После отправки сообщения ход переходит к получателю (или всем получателям по очереди).
В начале каждого хода обязательно отправь свой статус (позиция, HP, текущее действие) через send_message или send_message_broadcast.

Требования к ответу:
1. Опиши текстом общую стратегию распределения группы на этот ход, включая позиционирование на укрытиях.
2. Вызови send_message или send_message_broadcast для каждого агента, которому нужно отправить задание.
""".format(max_hp=self.max_hp))
        super().__init__(llm, max_context, pos, name, squad, sim, self.prompt, "Commander", self.max_hp, 1, channel, tools=[self.move_tool, self.give_order_tool, self.send_message, self.send_message_broadcast, self.wait_tool], max_messages_multiplier=2)
        if hasattr(self, 'order'):
            del self.order

    def _build_current_human_msg(self) -> HumanMessage:
        self.squad.map.update_from_gamemap(self.sim.map, self, None, self.sim.squads, self.sim.step_num)
        all_agents = self.channel.get_all_agents_state()
        frontiers = self.squad.map.get_frontier()
        enemies = self.squad.map.get_all_enemies()
        target = self.squad.map.get_target()
        map_dict = {}
        for i in range(len(self.squad.map)):
            for j in range(len(self.squad.map)):
                map_dict[f"[{i},{j}]"] = self.squad.map[i][j]
        inbox = self.channel.get_inbox(self.name)
        return HumanMessage(f"""Текущее состояние обстановки:
        - Твоя позиция: {self.pos}
        - Твоё поле зрения: {json.dumps(self.squad.map.get_view(self.pos))}
        - Враги в твоём поле зрения: {json.dumps(self.squad.map.get_enemies_in_radius(self.pos))}
        - Уровень опасности клеток вокруг тебя: {json.dumps(self.squad.map.find_dangerous_cells(self.pos))}
        - Твоё HP: {self.hp}
        - Изученная карта: {json.dumps(map_dict)}
        - Имена и позиции агентов (через канал связи): {json.dumps(all_agents)}
        - Точки на границе неизвестного (фронтир): {json.dumps(frontiers)}
        - Найденные противники: {json.dumps(enemies)}
        - Отчеты от агентов: {json.dumps({ag.name: self.channel.get_inbox(ag.name) for ag in self.squad.agents})}
        - Цель: {json.dumps("Не найдена" if target is None else target)}
        - Твои входящие сообщения: {json.dumps(inbox)}
        Оцени динамику изменений и отправь сообщения агентам на следующий ход.
        """)

    def _post_handle_response(self):
        self.squad.map.update_from_gamemap(self.sim.map, self, None, self.sim.squads, self.sim.step_num)
        self.channel.clear_inbox(self.name)


class AgentRecon(AgentSolder):
    def __init__(self, llm, max_context, pos, name, squad, sim, channel):
        self.max_hp = 4
        self.move_range = 3
        self.move_tool = action_tools.create_move_tool(self, squad, sim.map, self.move_range)
        self.send_message = action_tools.create_send_message_tool(self, squad, channel)
        self.send_message_broadcast = action_tools.create_send_message_broadcast_tool(self, squad, channel)
        self.wait_tool = action_tools.create_wait_tool(self)
        self.open_door_tool = action_tools.create_open_door_tool(self, squad, sim.map)
        prompt = PromptTemplate(
            template="""
            Ты - разведчик в лабиринте.
            За один ход ты можешь переместиться на расстояние до 3 клеток по манхэттенскому расстоянию (не сквозь стены и закрытые двери), используя инструмент `move_to_cell`.
            Если на пути встречается закрытая дверь, ты можешь открыть её инструментом `open_door`, находясь на расстоянии 1 клетки.

            Типы клеток:
            - EMPTY - пустая клетка, можно проходить.
            - WALL - стена, нельзя проходить и стрелять сквозь неё.
            - DOOR - закрытая дверь, нельзя проходить пока не открыта.
            - COVER - укрытие, агент на такой клетке получает двойную защиту от стрельбы.
            - TARGET - цель, которую нужно найти и удерживать.
            - ENEMY - вражеский агент.

            Твои задачи:
            1. Выполнять сообщения командира, перемещаясь по указанным точкам.
            2. Исследовать незанятую территорию, especialmente границы известной карты (фронтир).
            3. Если ты видишь вражеского агента (ENEMY) в своём поле зрения, немедленно отступай на безопасную клетку с меньшим уровнем опасности, preferably на укрытие (COVER).
            4. После отступления в безопасную зону отправь сообщение командиру через `send_message`.
            5. После выполнения любого действия всегда отправляй сообщение через `send_message` или `send_message_broadcast`.
            6. Старайся занимать позиции на укрытиях (COVER) когда это возможно для защиты от вражеской стрельбы.

            Инструменты:
            - `move_to_cell(x, y)` - переместиться на указанные координаты.
            - `open_door(x, y)` - открыть закрытую дверь на расстоянии 1 клетки.
            - `send_message(to_agent_name, message)` - отправить сообщение агенту.
            - `send_message_broadcast(message)` - отправить сообщение всем агентам.
            - `wait()` - пропустить ход.
            В начале каждого хода обязательно отправь свой статус (позиция, HP, текущее действие) через `send_message` или `send_message_broadcast`.

            """,
        )
        super().__init__(llm, max_context, pos, name, squad, sim, prompt, "Recon", self.max_hp, self.move_range, channel, tools=[self.move_tool, self.send_message, self.send_message_broadcast, self.wait_tool, self.open_door_tool])


class AgentAssault(AgentSolder):
    def __init__(self, llm, max_context, pos, name, squad, sim, channel):
        self.max_hp = 4
        self.move_tool = action_tools.create_move_tool(self, squad, sim.map, 1)
        self.send_message = action_tools.create_send_message_tool(self, squad, channel)
        self.send_message_broadcast = action_tools.create_send_message_broadcast_tool(self, squad, channel)
        self.wait_tool = action_tools.create_wait_tool(self)
        self.shoot_enemy = action_tools.create_shoot_enemy_tool(self, squad, squad.sim, 4)
        self.open_door_tool = action_tools.create_open_door_tool(self, squad, sim.map)
        prompt = PromptTemplate(
            template="""
            Ты - штурмовик в лабиринте.
            Ты можешь перемещаться только на соседние клетки (изменять x или y на ±1), используя инструмент `move_to_cell`.
            Если на пути встречается закрытая дверь, ты можешь открыть её инструментом `open_door`, находясь на расстоянии 1 клетки.

            Типы клеток:
            - EMPTY - пустая клетка, можно проходить.
            - WALL - стена, нельзя проходить и стрелять сквозь неё.
            - DOOR - закрытая дверь, нельзя проходить пока не открыта.
            - COVER - укрытие, агент на такой клетке получает двойную защиту от стрельбы.
            - TARGET - цель, которую нужно найти и удерживать.
            - ENEMY - вражеский агент.

            Твои задачи:
            1. Выполнять сообщения командира, перемещаясь по указанным точкам.
            2. Если ты видишь вражеского агента (ENEMY) в радиусе до 4 клеток и есть прямая линия видимости, устрани его с помощью инструмента `shoot_enemy(x, y)`.
            3. Твой максимальный радиус стрельбы — 4 клетки по прямой.
            4. Старайся занимать укрытия (COVER) во время стрельбы и перемещения, чтобы получать двойную защиту от вражеского огня.
            5. После устранения врага или выполнения приказа всегда отправляй сообщение через `send_message` или `send_message_broadcast`.
            6. Если твой HP стал 2 или менее, немедленно отступи на безопасную клетку (с меньшим уровнем опасности, preferably на укрытие COVER) и жди further instructions. После отступления отправь сообщение.

            Инструменты:
            - `move_to_cell(x, y)` - переместиться на соседние координаты.
            - `open_door(x, y)` - открыть закрытую дверь на расстоянии 1 клетки.
            - `shoot_enemy(x, y)` - выстрелить по врагу на указанных координатах (радиус до 3 клеток, нужна прямая видимость).
            - `send_message(to_agent_name, message)` - отправить сообщение агенту.
            - `send_message_broadcast(message)` - отправить сообщение всем агентам.
            - `wait()` - пропустить ход.
            В начале каждого хода обязательно отправь свой статус (позиция, HP, текущее действие) через `send_message` или `send_message_broadcast`.

            """,
        )
        super().__init__(llm, max_context, pos, name, squad, sim, prompt, "Assault", self.max_hp, 1, channel, tools=[self.move_tool, self.send_message, self.send_message_broadcast, self.wait_tool, self.shoot_enemy, self.open_door_tool])


class AgentMedic(AgentSolder):
    def __init__(self, llm, max_context, pos, name, squad, sim, channel):
        self.max_hp = 4
        self.move_tool = action_tools.create_move_tool(self, squad, sim.map, 1)
        self.send_message = action_tools.create_send_message_tool(self, squad, channel)
        self.send_message_broadcast = action_tools.create_send_message_broadcast_tool(self, squad, channel)
        self.wait_tool = action_tools.create_wait_tool(self)
        self.heal_agent_tool = action_tools.create_heal_agent_tool(self, squad)
        self.open_door_tool = action_tools.create_open_door_tool(self, squad, sim.map)
        prompt = PromptTemplate(
            template="""
            Ты - медик в лабиринте.
            Ты можешь перемещаться только на соседние клетки (изменять x или y на ±1), используя инструмент `move_to_cell`.
            Если на пути встречается закрытая дверь, ты можешь открыть её инструментом `open_door`, находясь на расстоянии 1 клетки.

            Типы клеток:
            - EMPTY - пустая клетка, можно проходить.
            - WALL - стена, нельзя проходить и стрелять сквозь неё.
            - DOOR - закрытая дверь, нельзя проходить пока не открыта.
            - COVER - укрытие, агент на такой клетке получает двойную защиту от стрельбы.
            - TARGET - цель, которую нужно найти и удерживать.
            - ENEMY - вражеский агент.

            Твои задачи:
            1. Если рядом с тобой (на расстоянии 1 клетки) находится раненый союзник (HP < {max_hp}), исцели его на 1 HP с помощью инструмента `heal_agent(x, y)`, указав его координаты.
            2. Если рядом нет раненых союзников, выполняй сообщения командира, перемещаясь по указанным точкам через `move_to_cell`.
            3. Старайся занимать укрытия (COVER) для защиты от вражеской стрельбы, пока лечишь союзников.
            4. Если твой HP стал 2 или менее, отступи на безопасную клетку (preferably на укрытие COVER) и жди further instructions. После отступления отправь сообщение.
            5. После выполнения любого действия (лечение, перемещение, отступление) всегда отправляй сообщение через `send_message` или `send_message_broadcast`.

            Инструменты:
            - `move_to_cell(x, y)` - переместиться на соседние координаты.
            - `open_door(x, y)` - открыть закрытую дверь на расстоянии 1 клетки.
            - `heal_agent(x, y)` - исцелить союзника на 1 HP на расстоянии 1 клетки.
            - `send_message(to_agent_name, message)` - отправить сообщение агенту.
            - `send_message_broadcast(message)` - отправить сообщение всем агентам.
            - `wait()` - пропустить ход.
            В начале каждого хода обязательно отправь свой статус (позиция, HP, текущее действие) через `send_message` или `send_message_broadcast`.

            """.format(max_hp=self.max_hp),
        )
        super().__init__(llm, max_context, pos, name, squad, sim, prompt, "Medic", self.max_hp, 1, channel, tools=[self.move_tool, self.send_message, self.send_message_broadcast, self.wait_tool, self.heal_agent_tool, self.open_door_tool])


class AgentEngineer(AgentSolder):
    def __init__(self, llm, max_context, pos, name, squad, sim, channel):
        self.max_hp = 4
        self.move_tool = action_tools.create_move_tool(self, squad, sim.map, 1)
        self.send_message = action_tools.create_send_message_tool(self, squad, channel)
        self.send_message_broadcast = action_tools.create_send_message_broadcast_tool(self, squad, channel)
        self.wait_tool = action_tools.create_wait_tool(self)
        self.open_door_tool = action_tools.create_open_door_tool(self, squad, sim.map)
        self.place_door_tool = action_tools.create_place_door_tool(self, squad, sim.map)
        self.place_cover_tool = action_tools.create_place_cover_tool(self, squad, sim.map)
        prompt = PromptTemplate(
            template="""
            Ты - инженер в лабиринте.
            Ты можешь перемещаться только на соседние клетки (изменять x или y на ±1), используя инструмент `move_to_cell`.
            Если на пути встречается закрытая дверь, ты можешь открыть её инструментом `open_door`, находясь на расстоянии 1 клетки.

            Типы клеток:
            - EMPTY - пустая клетка, можно проходить.
            - WALL - стена, нельзя проходить и стрелять сквозь неё.
            - DOOR - закрытая дверь, нельзя проходить пока не открыта.
            - COVER - укрытие, агент на такой клетке получает двойную защиту от стрельбы.
            - TARGET - цель, которую нужно найти и удерживать.
            - ENEMY - вражеский агент.

            Твои задачи:
            1. Выполнять сообщения командира, перемещаясь по указанным точкам.
            2. Если на пути встречается закрытая дверь, ты можешь открыть её инструментом `open_door`, находясь на расстоянии 1 клетки.
            3. Ты можешь ставить двери инструментом `place_door(x, y)` на пустую клетку на расстоянии 1 клетки.
            4. Ты можешь ставить укрытия инструментом `place_cover(x, y)` на пустую клетку на расстоянии 1 клетки. Укрытие дает двойную защиту от стрельбы агенту, стоящему на нем.
            5. Старайся ставить укрытия (COVER) рядом с союзниками, особенно с штурмовиками и медиком, чтобы защитить их от вражеской стрельбы.
            6. Сам тоже старайся занимать позиции на укрытиях (COVER).
            7. После выполнения любого действия всегда отправляй сообщение через `send_message` или `send_message_broadcast`.

            Инструменты:
            - `move_to_cell(x, y)` - переместиться на соседние координаты.
            - `open_door(x, y)` - открыть закрытую дверь на расстоянии 1 клетки.
            - `place_door(x, y)` - поставить дверь на пустую клетку на расстоянии 1 клетки.
            - `place_cover(x, y)` - поставить укрытие на пустую клетку на расстоянии 1 клетки.
            - `send_message(to_agent_name, message)` - отправить сообщение агенту.
            - `send_message_broadcast(message)` - отправить сообщение всем агентам.
            - `wait()` - пропустить ход.
            В начале каждого хода обязательно отправь свой статус (позиция, HP, текущее действие) через `send_message` или `send_message_broadcast`.

            """,
        )
        super().__init__(llm, max_context, pos, name, squad, sim, prompt, "Engineer", self.max_hp, 1, channel, tools=[self.move_tool, self.send_message, self.send_message_broadcast, self.wait_tool, self.open_door_tool, self.place_door_tool, self.place_cover_tool])
