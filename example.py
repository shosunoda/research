from langgraph.prebuilt import create_react_agent
import getpass
import os
from typing import Annotated
from langchain_tavily import TavilySearch
from langchain_core.tools import tool
from langchain_experimental.utilities import PythonREPL
from typing import Literal
from langchain_core.messages import BaseMessage, HumanMessage
from langchain_anthropic import ChatAnthropic
from langgraph.prebuilt import create_react_agent
from langgraph.graph import MessagesState, END
from langgraph.types import Command
from langgraph.graph import StateGraph, START
from datasets import load_dataset
from langchain_core.messages import AIMessage
from langchain_core.prompts import ChatPromptTemplate
from typing import Dict

import json


tavilty_api_key = os.environ.get("TAVILY_API_KEY")
anthropic_api_key = os.environ.get("ANTHROPIC_API_KEY")


def _set_if_undefined(var: str):
    if not os.environ.get(var):
        os.environ[var] = getpass.getpass(f"Please provide your {var}")


_set_if_undefined("ANTHROPIC_API_KEY")
_set_if_undefined("TAVILY_API_KEY")

tavily_tool = TavilySearch(max_results=3)

# Warning: This executes code locally, which can be unsafe when not sandboxed

repl = PythonREPL()

@tool
def dataset_search(query: str, context: dict) -> str:
    """Efficiently search HotpotQA context for sentences containing the query term(s)."""
    query_terms = set(query.lower().split())
    results = []

    for title, sentences in zip(context["title"][:5], context["sentences"][:5]):  # limit titles
        matches = 0
        for s in sentences:
            s_lower = s.lower()
            if any(term in s_lower for term in query_terms):
                results.append(f"{title}: {s}")
                matches += 1
                if matches >= 2:  # limit per title
                    break
        if len(results) >= 5:  # stop early
            break

    return "\n".join(results) if results else "No relevant results found."

@tool
def python_repl_tool(
    code: Annotated[str, "The python code to execute to generate your chart."],
):
    """Use this to execute python code. If you want to see the output of a value,
    you should print it out with `print(...)`. This is visible to the user."""
    try:
        result = repl.run(code)
    except BaseException as e:
        return f"Failed to execute. Error: {repr(e)}"
    result_str = f"Successfully executed:\n```python\n{code}\n```\nStdout: {result}"
    return (
        result_str + "\n\nIf you have completed all tasks, respond with FINAL ANSWER."
    )

def make_system_prompt(suffix: str) -> str:
    return (
        "You are a helpful AI assistant, collaborating with other assistants."
        " Use the provided tools to progress towards answering the question."
        " If you are unable to fully answer, that's OK, another assistant with different tools "
        " will help where you left off. Execute what you can to make progress."
        " If you or any of the other assistants have the final answer or deliverable,"
        " prefix your response with FINAL ANSWER so the team knows to stop."
        f"\n{suffix}"
    )

llm = ChatAnthropic(model="claude-3-7-sonnet-20250219")


def get_next_node(last_message: BaseMessage, goto: str):
    if "FINAL ANSWER" in last_message.content or "CONFIRMED" in last_message.content:
        # Any agent decided the work is done
        return END
    return goto

class QAState(MessagesState):
    next_agent: str = ""
    context: str = ""
    reasoning: str = ""
    verification: str = ""
    final_answer: str = ""
    task_complete: bool = False
    current_question: str = ""






def create_supervisor_chain():
    supervisor_prompt = ChatPromptTemplate.from_messages([
        ("system", """You are a supervisor managing a QA pipeline:
        
1. Retriever - extracts relevant passages
2. Reasoner - proposes an answer with reasoning
3. Verifier - checks reasoning and confirms or requests corrections

Based on the current state:
- Has context: {has_context}
- Has reasoning: {has_reasoning}
- Has verification: {has_verification}
- Has final answer: {has_final_answer}

Respond with ONLY: retriever / reasoner / verifier / DONE
"""),
        ("human", "{task}")
    ])
    return supervisor_prompt | llm



def supervisor_agent(state: QAState) -> Dict:
    task = state["messages"][-1].content if state["messages"] else "No question"
    chain = create_supervisor_chain()
    decision = chain.invoke({
        "task": task,
        "has_context": bool(state.get("context")),
        "has_reasoning": bool(state.get("reasoning")),
        "has_verification": bool(state.get("verification")),
        "has_final_answer": bool(state.get("final_answer"))
    })
    decision_text = decision.content.strip().lower()

    if "done" in decision_text or state.get("final_answer"):
        next_agent = "end"
        msg = "✅ Supervisor: Task complete!"
    elif "retriever" in decision_text or not state.get("context"):
        next_agent = "retriever"
        msg = "📋 Supervisor: Assigning to Retriever..."
    elif "reasoner" in decision_text or (state.get("context") and not state.get("reasoning")):
        next_agent = "reasoner"
        msg = "📋 Supervisor: Assigning to Reasoner..."
    elif "verifier" in decision_text or (state.get("reasoning") and not state.get("verification")):
        next_agent = "verifier"
        msg = "📋 Supervisor: Assigning to Verifier..."
    else:
        next_agent = "end"
        msg = "✅ Supervisor: Stopping."
    
    return {"messages": [AIMessage(content=msg)], "next_agent": next_agent, "current_question": task}








def retriever_agent(state: QAState) -> Dict:
    q = state.get("current_question", "")
    
    # Call the retriever agent with Tavily tool available
    retr = retriever.invoke({
        "messages": [HumanMessage(content=f"Search for relevant info: {q}")]
    })
    
    context = retr["messages"][-1].content
    print("Retriever context:", context)  # Debug print

    return {
        "messages": [AIMessage(content=f"🔍 Retriever: used Tavily to gather context for '{q}'.\n\n{context}")],
        "context": context,
        "next_agent": "supervisor"
    }


def reasoner_agent(state: QAState) -> Dict:
    q = state.get("current_question", "")
    ctx = state.get("context", "")
    res = reasoner.invoke(state)
    reasoning = res["messages"][-1].content
    return {
        "messages": [AIMessage(content=f"🤔 Reasoner: proposed answer for '{q}'")],
        "reasoning": reasoning,
        "next_agent": "supervisor"
    }




def verifier_agent(state: QAState) -> Dict:
    res = verifier.invoke(state)
    verification = res["messages"][-1].content
    final_answer = None
    next_agent = "supervisor"

    if "CONFIRMED" in verification or "FINAL ANSWER" in verification:
        final_answer = state.get("reasoning")
    elif "NOT ENOUGH INFO" in verification or "INCORRECT" in verification:
        next_agent = "retriever"

    return {
        "messages": [AIMessage(content=f"🔎 Verifier: checked reasoning. Result: {verification[:80]}...")],
        "verification": verification,
        "final_answer": final_answer,
        "task_complete": bool(final_answer),
        "next_agent": next_agent
    }



def router(state: QAState) -> Literal["supervisor", "retriever", "reasoner", "verifier", "__end__"]:
    if state.get("next_agent") == "end" or state.get("task_complete"):
        return END
    return state.get("next_agent", "supervisor")






retriever = create_react_agent(
    llm,
    tools=[tavily_tool],
    prompt=make_system_prompt("You are a retriever. Extract the most relevant passages from the given context.")
)

reasoner = create_react_agent(
    model=llm,
    tools=[],
    prompt="You are a reasoning agent. Given a question and some documents, propose an answer with reasoning."
)


verifier = create_react_agent(
    model=llm,
    tools=[],
    prompt="You are a verifier. Review the reasoning and answer. If correct, say CONFIRMED. If not, point out errors and write NOT ENOUGH INFO."
)




workflow = StateGraph(QAState)

workflow.add_node("supervisor", supervisor_agent)
workflow.add_node("retriever", retriever_agent)
workflow.add_node("reasoner", reasoner_agent)
workflow.add_node("verifier", verifier_agent)

workflow.set_entry_point("supervisor")

for node in ["supervisor", "retriever", "reasoner", "verifier"]:
    workflow.add_conditional_edges(
        node,
        router,
        {
            "supervisor": "supervisor",
            "retriever": "retriever",
            "reasoner": "reasoner",
            "verifier": "verifier",
            END: END,
        }
    )
graph = workflow.compile()
dataset = load_dataset("hotpot_qa", "distractor")
sample = dataset["validation"][5235]

def retrieve_context(question: str, context: dict) -> str:
    docs = []
    for t, sents in zip(context["title"], context["sentences"]):
        docs.append(f"Title: {t}\n" + " ".join(sents))
    return "\n\n".join(docs[:3]) 


question = sample["question"]
print("Question:", question)
context = retrieve_context(sample["question"], sample["context"])
trace = []
context_dict = sample["context"]
events = graph.stream(
     {
        "messages": [("user", f"Question: {question}")],
    },
    {"recursion_limit": 19}
)

trace = []
try:
    for s in events:
        for node, data in s.items():
            print(f"Agent: {node} | Data keys: {list(data.keys())}")
            if "messages" in data:
                for msg in data["messages"]:
                    print(f"  {node}: {msg.content[:80]}...")
                    entry = {
                        "agent": node,
                        "role": msg.type,
                        "content": msg.content,
                        "state_snapshot": {
                            "context": data.get("context"),
                            "reasoning": data.get("reasoning"),
                            "verification": data.get("verification"),
                            "final_answer": data.get("final_answer"),
                            "next_agent": data.get("next_agent"),
                        }
                    }
                    trace.append(entry)
finally:
    traces = {
        "task": question,
        "trace": trace,
        "num_agents": 4
    }
    with open("traces.json", "w") as f:
        json.dump(traces, f, indent=2)
    print("Trace dumped to traces.json")