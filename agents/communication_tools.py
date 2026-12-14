from langchain_core.tools import tool


def create_send_report_tool(agent, squad, channel):
    @tool
    def send_report(report: str, is_completed: bool):
        """
        Инструмент для отправки отчета командиру через канал связи.
        Принимает отчет в формате строки и булевый флаг, отвечающий за то, был ли выполнен приказ.
        """
        channel.send_report(agent, report, is_completed)
        if is_completed:
            squad.metrics_collector.true_orders += 1
        else:
            squad.metrics_collector.false_orders += 1
        return "Отчет передан через канал связи."
    return send_report


def create_give_order_tool(commander_name, squad, channel):
    @tool
    def give_order(name: str, order: str) -> str:
        """
        Инструмент для выдачи приказа агенту через канал связи.
        Принимает имя агента и текст приказа (целевая точка или маршрут).
        """
        if name == commander_name:
            return "Нельзя отдавать приказ самому себе."
        target_agent = None
        for ag in squad.agents:
            if ag.name == name:
                target_agent = ag
                break
        if target_agent is None:
            return f"Агент {name} не найден в отряде."
        return channel.send_order(target_agent, name, order)
    return give_order
