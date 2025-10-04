"""
Methodical Solver Agent  
Step-by-step mathematical problem solving with detailed working
"""

from langchain_core.prompts import ChatPromptTemplate
from typing import Dict, Any


class MethodicalSolver:
    def __init__(self, llm, tracer=None):
        self.llm = llm
        self.tracer = tracer
        
    def solve(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute methodical step-by-step problem solving"""
        prompt = ChatPromptTemplate.from_template("""
        You are a mathematical problem solver. Execute a complete solution.
        
        Problem: {problem}
        
        Strategic Guidance: {guidance}
        
        Expert Analysis: {analysis}
        
        Now solve this problem step-by-step with:
        
        1. **Setup**: Clearly state what needs to be found and define variables
        2. **Method Selection**: Choose the most appropriate mathematical approach
        3. **Step-by-Step Work**: Show detailed calculations and reasoning
        4. **Intermediate Results**: Clearly state progress at each major step
        5. **Final Calculation**: Complete the solution with final numerical/algebraic work
        6. **Answer Statement**: Clearly state the final answer
        
        Be thorough, show all work, and explain your reasoning at each step.
        Ensure mathematical accuracy and logical flow.
        """)
        
        messages = prompt.format_messages(
            problem=state["problem"],
            guidance=state["orchestrator_guidance"],
            analysis=state["conceptual_analysis"]
        )
        response = self.llm.invoke(messages)
        solution = response.content
        
        if self.tracer:
            self.tracer.log_agent_step(
                state.get("problem_id", "unknown"),
                state.get("iteration_count", 0),
                "methodical_solver",
                "solving",
                f"Problem + Analysis",
                solution[:700],
                0.85
            )
        
        state["methodical_solution"] = solution
        return state