import asyncio
import uuid
from app.agents.assistant import graph

async def main():
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    
    result = await graph.ainvoke(
        {"messages": [("human", "What's on my calendar today?")]},
        config=config,
    )
    
    state = graph.get_state(config)
    print("Tasks:", state.tasks)
    if state.tasks and state.tasks[0].interrupts:
        print("Interrupt found!")
        for interrupt in state.tasks[0].interrupts:
            print(f"Interrupt value: {interrupt.value}")

if __name__ == "__main__":
    asyncio.run(main())
