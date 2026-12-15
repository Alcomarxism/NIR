from visualization import visualization
import asyncio
import simulation

sim=simulation.Simulation()
vis=visualization.Visualizator(sim)

async def main():
    sim_task = asyncio.create_task(sim.run_async_simulation())
    try:
        await vis.run_async_visualization(sim)
    finally:
        if not sim_task.done():
            sim_task.cancel()
        try:
            await sim_task
        except asyncio.CancelledError:
            pass

if __name__ == "__main__":
    asyncio.run(main())