"""
Conceptual Analyzer Agent
Deep mathematical analysis and problem structure understanding
"""

from langchain_core.prompts import ChatPromptTemplate
from typing import Dict, Any


class ConceptualAnalyzer:
    def __init__(self, llm, tracer=None):
        self.llm = llm
        self.tracer = tracer
        
    def analyze(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Perform deep conceptual analysis of the mathematical problem"""
        prompt = ChatPromptTemplate.from_template("""
        You are a mathematical analysis expert. Perform deep conceptual analysis.
        
        Problem: {problem}
        
        Strategic Guidance: {guidance}
        
        Provide comprehensive analysis covering:
        
        1. **Mathematical Domain**: Identify the specific area(s) of mathematics
        2. **Key Concepts**: List fundamental concepts, theorems, and principles
        3. **Problem Structure**: Break down the problem into logical components
        4. **Mathematical Relationships**: Identify variables, constraints, and relationships
        5. **Solution Strategy**: Recommend the most promising approaches
        6. **Complexity Assessment**: Evaluate difficulty and potential challenges
        
        Focus on understanding WHAT needs to be solved and WHY, not HOW to solve it yet.
        """)
        
        messages = prompt.format_messages(
            problem=state["problem"],
            guidance=state["orchestrator_guidance"]
        )
        response = self.llm.invoke(messages)
        analysis = response.content
        
        if self.tracer:
            self.tracer.log_agent_step(
                state.get("problem_id", "unknown"),
                state.get("iteration_count", 0),
                "conceptual_analyzer",
                "analysis",
                f"Problem + Guidance",
                analysis[:600],
                0.8
            )
        
        state["conceptual_analysis"] = analysis
        return state