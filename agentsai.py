from langchain_core.prompts import PromptTemplate
from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.messages import SystemMessage, HumanMessage, ToolMessage
import json
import maptools
import agenttools
import metrics

class AgentBase():
    def __init__(self, llm, max_context, squad, prompt, max_messages_multiplier: int = 2):
        self.squad = squad
        self.max_context = max_context
        self.max_comtext = max_context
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
        return response

    def _record_tokens(self, response):
        info = getattr(response, "usage_metadata", None) or response.response_metadata.get("info", response.response_metadata)
        self.squad.metrics_collector.record_tokens(info)

    async def make_decision(self):
        current_human_msg = self._build_current_human_msg()
        messages = self._build_messages(current_human_msg)
        response = await self._call_llm(messages)
        if response is None:
            return
        self._record_tokens(response)
        self.chat_history.add_message(current_human_msg)
        self.chat_history.add_message(response)
        self._handle_response(response)
        self._post_handle_response()

    def _build_current_human_msg(self) -> HumanMessage:
        raise NotImplementedError

    def _get_tool(self, name: str):
        """Вернуть инструмент по имени для выполнения tool_calls от LLM."""
        return None

    def _handle_response(self, response):
        try:
            if response.tool_calls:
                for tool_call in response.tool_calls:
                    tool = self._get_tool(tool_call["name"])
                    if tool is None:
                        tool_result = f"Неизвестный инструмент: {tool_call['name']}"
                    else:
                        tool_result = tool.invoke(tool_call["args"])
                    self.chat_history.add_message(ToolMessage(content=str(tool_result), tool_call_id=tool_call["id"]))
            self.squad.metrics_collector.true_response += 1
        except Exception as e:
            print(f"Ошибка выполнения инструментов: {e}")
            self.squad.metrics_collector.false_response += 1

    def _post_handle_response(self):
        pass


class AgentCommander(AgentBase):
    def __init__(self, llm, max_context, squad):
        self.squad = squad
        self.give_order_tool = agenttools.create_give_order_tool(self, squad)
        llm = llm.bind_tools([self.give_order_tool])
        self.prompt = PromptTemplate(
            template="""Ты - командир отряда. Твоя цель - найти цель TARGET и удерживать ее
            В твоем распоряжении 2 класса: Assault (штурмовик) и Recon (Разведчик)
            Каждый агент может ходить ровно на одну клетку за один ход. Разведчик за один ход может пройти до двух клеток, штурмовик - ровно одну клетку.

            Используй разведчиков для исследования карты. В случае, если разведчик натыкается на противника, он отступает.
            Основными клетками для разведки являются границы разведанной карты (фронтир).
            Также важными областями разведки являются области с ранее найденным противником.
            Распределяй разведчиков по разным направлениям.

            Используй штурмовиков для устранения агентов противника.
            Старайся по возможности отправить несколько штурмовиков против одного противника для создания численного перевеса.

            Каждому агенту ты отдаешь приказ в какую точку двигаться и по какому маршруту.
            Для построения маршрута используй изученную карту. В приказе пиши полный путь до целевой точки.
            Пока агент не отчитался о том, что выполнил приказ или приказ невыполним, не давай нового приказа.

            Медик лечит раненых союзников рядом с собой (HP < 4, расстояние до 1 клетки). Если рядом нет раненых, медик выполняет обычные приказы.

            Отдавай приказы, вызывая инструмент give_order(name, order) для каждого агента из отряда, включая медика.
            В аргументе name укажи имя агента, в order — текст маршрута/цели.

            Требования к ответу:
            1. Опиши в тексте сообщения общую стратегию распределения группы.
            2. Вызови give_order для каждого агента, которому нужно отдать приказ (включая медика).
            """)
        super().__init__(llm, max_context, squad, self.prompt, max_messages_multiplier=2)

    def _get_tool(self, name: str):
        if name == "give_order":
            return self.give_order_tool
        return None

    def _build_current_human_msg(self) -> HumanMessage:
        frontiers = maptools.get_frontier(self.squad.map)
        enemies = maptools.get_all_enemies(self.squad.map)
        target = maptools.get_target(self.squad.map)
        map_dict = {}
        for i in range(len(self.squad.map)):
            for j in range(len(self.squad.map)):
                map_dict[f"[{i},{j}]"] = self.squad.map[i][j]
        return HumanMessage(f"""Текущее состояние обстановки:
        - Изученная карта: {json.dumps(map_dict)}
        - Имена и позиции агентов: {json.dumps([{"name": r.name, "pos": r.pos, "class": r.agent_class} for r in self.squad.agents])}
        - Точки на границе неизвестного (фронтир): {json.dumps(frontiers)}
        - Найденные противники: {json.dumps(enemies)}
        - Отданные агентам приказы: {json.dumps(self.squad.orders)}
        - Отчеты от агентов: {json.dumps(self.squad.reports)}
        - Цель: {json.dumps("Не найдена" if target is None else target)}
        Оцени динамику изменений и отдай приказ на следующий ход.
        """)

    def _post_handle_response(self):
        pass


class AgentSolder(AgentBase):
    def __init__(self, llm, max_context, pos, name, squad, sim, prompt, agent_class, recognise_radius, view_radius, shoot_max_radius, hp, move_range):
        self.recognise_radius = recognise_radius
        self.view_radius = view_radius
        self.shoot_max_radius = shoot_max_radius
        self.agent_class = agent_class
        self.squad = squad
        self.sim = sim
        self.pos = pos
        self.name = name
        self.hp = hp
        self.move_range = move_range
        self.move_tool = agenttools.create_move_tool(self, self.squad, self.sim.map, move_range)
        self.send_report = agenttools.create_send_report_tool(self, self.squad)
        llm = llm.bind_tools([self.move_tool, self.send_report])
        super().__init__(llm, max_context, squad, prompt, max_messages_multiplier=3)

    def _get_tool(self, name: str):
        if name == "move_to_cell":
            return self.move_tool
        if name == "send_report":
            return self.send_report
        if name == "shoot_enemy" and hasattr(self, "shoot_enemy"):
            return self.shoot_enemy
        if name == "heal_agent" and hasattr(self, "heal_agent_tool"):
            return self.heal_agent_tool
        return None

    def _build_current_human_msg(self) -> HumanMessage:
        maptools.update_map(self.sim, self.squad, self, self.recognise_radius)
        return HumanMessage(f"""Текущее состояние на ходу:
        - Текущая позиция: {self.pos}
        - Поле зрения: {json.dumps(maptools.get_view(self.squad.map, self.pos, self.view_radius))}
        - Враги в поле зрения: {json.dumps(maptools.get_enemies_in_radius(self.squad.map, self.pos, self.view_radius))}
        - Уровень опасности клеток: {json.dumps(maptools.find_dangerous_cells(self.squad.map, self.pos, self.view_radius))}
        - Текущий приказ от командира: {self.squad.orders.get(self.name, "Нет приказа")}
        - HP: {self.hp}
        Оцени обстановку и выполни подходящее действие.""")

    def _post_handle_response(self):
        maptools.update_map(self.sim, self.squad, self, self.recognise_radius)


class AgentRecon(AgentSolder):
    def __init__(self,llm,max_context,pos,name,squad,sim):
        prompt = PromptTemplate(
            template="""
            Ты - разведчик в лабиринте.
            За один ход ты можешь переместиться на расстояние до двух клеток по манхэттенскому расстоянию (не сквозь стены), используя доступный инструмент `move_to_cell`.

            Твоя задача - выполнять приказы.
            После выполнения приказа ты отправляешь отчет используя `send_report`
            В случае если по каким-либо причинам приказ не может быть выполнен ты также отправляешь отчет используя `send_report`

            Если в ходе разведки ты натыкаешься на вражеского агента (ENEMY), твоя задача - отступить.
            При отступлении перемещайся на клетки с меньшим уровнем опасности. 
            После отступления в безопасную зону отправь отчет командиру. Пока ты находишься в опасности не отправляй отчет.

            """,
        )
        super().__init__(llm,max_context,pos,name,squad,sim,prompt,"Recon",3,1,1,4,2)

class AgentAssault(AgentSolder):
    def __init__(self,llm,max_context,pos,name,squad,sim):
        prompt = PromptTemplate(
            template="""
            Ты - штурмовик в лабиринте.
            Ты можешь перемещаться только на соседние клетки (изменять x или y на ±1), используя доступный инструмент `move_to_cell`.

            Твоя задача - выполнять приказы.
            После выполенеия приказа ты отправляешь отчет используя `send_report`
            В случае если по каким-либо причинам приказ не может быть выполнен ты также отправляешь отчет используя `send_report`

            Если ты натыкаешся на вражеского агента (ENEMY), твоя задача - устранить его, используя `shoot_enemy`.
            Твой максимальный радиус стрельбы - три клетки по прямой.
            После устранения ты должен отправить отчет.

            В случае, если твой HP 2 или менее, твоя задача отступить на безопасную клетку и ожидать там.
            После отступления ты должен отправить отчет.

            """,
        )
        super().__init__(llm,max_context,pos,name,squad,sim,prompt,"Assault",1,1,3,4,1)
        self.shoot_enemy = agenttools.create_shoot_enemy_tool(self, self.squad, self.squad.sim, 3)
        self.llm = llm.bind_tools([self.move_tool, self.send_report, self.shoot_enemy])

class AgentMedic(AgentSolder):
    def __init__(self,llm,max_context,pos,name,squad,sim):
        prompt = PromptTemplate(
            template="""
            Ты - медик в лабиринте.
            Ты можешь перемещаться только на соседние клетки (изменять x или y на ±1), используя доступный инструмент `move_to_cell`.

            Твоя задача - лечить раненых союзников и поддерживать их в строю.
            После выполнения приказа ты отправляешь отчет используя `send_report`
            В случае если по каким-либо причинам приказ не может быть выполнен ты также отправляешь отчет используя `send_report`

            Если рядом с тобой находится раненый союзник (HP ниже максимума 4), ты должен исцелить его на 1 HP с помощью `heal_agent`, указав его координаты (расстояние не более 1 клетки).
            Если рядом нет раненых союзников, выполняй приказы командира.

            В случае, если твой HP 2 или менее, твоя задача отступить на безопасную клетку и ожидать там.
            После отступления ты должен отправить отчет.
            """,
        )
        super().__init__(llm,max_context,pos,name,squad,sim,prompt,"Medic",1,1,1,4,1)
        self.heal_agent_tool = agenttools.create_heal_agent_tool(self, self.squad)
        self.llm = llm.bind_tools([self.move_tool, self.send_report, self.heal_agent_tool])
