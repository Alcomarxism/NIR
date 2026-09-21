import squad

MODEL_RED = "gemma4:31b-cloud"
MAX_CONTEXT_RED = 2         
TEMP_RED = 1
MODEL_BLUE = "gemma4:31b-cloud"
MAX_CONTEXT_BLUE = 3
TEMP_BLUE = 1

def generate_field():
    field = [
        [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
        [1, 0, 0, 0, 1, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1],
        [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1],
        [1, 0, 1, 0, 1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 1],
        [1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1],
        [1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
        [1, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1],
        [1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
        [1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1],
        [1, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1, 0, 1, 0, 1],
        [1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
        [1, 0, 1, 1, 0, 1, 1, 0, 1, 1, 1, 0, 0, 0, 1],
        [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
    ]
    return field
    
class Simulation():
    def __init__(self):
        self.map = generate_field()
        self.squads={
            "RED":squad.Squad(MODEL_RED,MAX_CONTEXT_RED,TEMP_RED,self,"RED", recons_start_pos=[(1,3),(3,1)], assault_start_pos=[(1,1),(3,3)]),
            "BLUE": squad.Squad(MODEL_BLUE,MAX_CONTEXT_BLUE,TEMP_BLUE,self,"BLUE",recons_start_pos=[(13,11),(11,13)], assault_start_pos=[(13,13),(11,11)])
        }
    
    async def step(self,step_num):
        print(f"\n[Шаг {step_num}]")
        for sq in self.squads:
            await self.squads[sq].step()

    async def run_async_simulation(self):
        for step_num in range(1, 50):  
                await self.step(step_num)


