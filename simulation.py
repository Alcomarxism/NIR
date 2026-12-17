import squad
from map.field import Field
from langchain_ollama import ChatOllama

LLM_RED = LLM_BLUE = ChatOllama(
    model="gemma4:31b",
    temperature=1,
)
MAX_CONTEXT_RED = 2
MAX_CONTEXT_BLUE = 2

class Simulation():
    def __init__(self):
        self.map = Field()
        self.step_num = 0
        self.is_finished = False
        self.squads={
            "RED":squad.SquadAI(self,"RED", [(1,4),(4,1)], [(2,1),(1,2)], [(2,2)], [(1,1)], [(3,3)], LLM_RED,MAX_CONTEXT_RED),
            "BLUE": squad.SquadAlg(self,"BLUE",[(16,19),(19,16)], [(18,19),(19,18)], [(18,18)], [(19,19)], [(17,17)])
        }
    
    async def step(self,step_num):
        self.step_num = step_num
        print(f"\n[Шаг {step_num}]")
        for sq in self.squads:
            await self.squads[sq].step()

    async def run_async_simulation(self):
        try:
            for step_num in range(1, 50):  
                if self.is_finished:
                    break
                await self.step(step_num)
        finally:
            self.is_finished = True
