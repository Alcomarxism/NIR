import os
import squad
from map.field import Field
from langchain_google_genai import ChatGoogleGenerativeAI

API_KEY = os.environ.get("GOOGLE_API_KEY", "")

LLM_RED = LLM_BLUE = ChatGoogleGenerativeAI(
            model="gemini-3.5-flash-lite",
            api_key=API_KEY,
        )
MAX_CONTEXT_RED = 2         
MAX_CONTEXT_BLUE = 3

class Simulation():
    def __init__(self):
        self.map = Field()
        self.map[7][7] = "TARGET"
        self.step_num = 0
        self.is_finished = False
        self.squads={
            "RED":squad.SquadAI(self,"RED", [(1,3),(3,1)], [(1,1),(3,3)], [(2,1)], [(2,2)], LLM_RED,MAX_CONTEXT_RED),
            "BLUE": squad.SquadAlg(self,"BLUE",[(13,11),(11,13)], [(13,13),(11,11)], [(12,13)], [(13,12)])
        }
    
    async def step(self,step_num):
        self.step_num = step_num
        print(f"\n[Шаг {step_num}]")
        for sq in self.squads:
            await self.squads[sq].step()

    async def run_async_simulation(self):
        try:
            for step_num in range(1, 50):  
                    await self.step(step_num)
        finally:
            self.is_finished = True
