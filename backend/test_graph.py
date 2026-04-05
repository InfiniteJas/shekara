import asyncio
import uuid
from app.agents.assistant import graph

async def main():
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    
    print("Sending message...")
    async for event in graph.astream({"messages": [("human", "What's on my calendar today?")]}, config=config, stream_mode="values"):
        messages = event["messages"]
        last_msg = messages[-1]
        print(f"Step -> Last message type: {last_msg.type}, tool_calls: {getattr(last_msg, 'tool_calls', [])}")
        
    state = graph.get_state(config)
    print(f"Next to execute: {state.next}")
    if state.tasks:
        print(f"Tasks: {state.tasks[0].error if state.tasks else 'none'}")
        
if __name__ == "__main__":
    asyncio.run(main())
