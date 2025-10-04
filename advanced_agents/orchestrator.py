"""
Advanced Orchestrator Agent
Provides strategic guidance and coordinates the multi-agent problem-solving process
"""

from langchain_core.prompts import ChatPromptTemplate
from typing import Dict, Any


class AdvancedOrchestrator:
    def __init__(self, llm, tracer=None):
        self.llm = llm
        self.tracer = tracer
        
    def provide_guidance(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Provide strategic guidance for problem solving"""
        # Check if this is a revision iteration
        context = ""
        if state.get("needs_revision") and state.get("validation_report"):
            context = f"\n\nPrevious feedback: {state['validation_report'][:300]}..."
        
        prompt = ChatPromptTemplate.from_template("""
        You are a mathematical orchestrator coordinating expert problem solvers.
        
        Problem: {problem}{context}
        
        Analyze this problem and provide strategic guidance covering:
        1. Key mathematical concepts and theories involved
        2. Recommended solution approach and methodology  
        3. Common pitfalls to avoid
        4. Validation checkpoints
        
        Be concise but comprehensive. Guide the team toward the correct approach.
        """)
        
        messages = prompt.format_messages(
            problem=state["problem"],
            context=context
        )
        response = self.llm.invoke(messages)
        guidance = response.content
        
        if self.tracer:
            self.tracer.log_agent_step(
                state.get("problem_id", "unknown"),
                state.get("iteration_count", 0),
                "orchestrator",
                "guidance",
                state["problem"][:200],
                guidance[:500],
                0.85
            )
        
        state["orchestrator_guidance"] = guidance
        return state
    
    def synthesize_solution(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Synthesize all agent outputs into a unified solution"""
        prompt = ChatPromptTemplate.from_template("""
        Synthesize a complete solution from the expert analysis and solving:
        
        Problem: {problem}
        
        Expert Analysis: {analysis}
        
        Detailed Solution: {solution}
        
        Validation Notes: {validation}
        
        Create a unified, polished solution that combines the best insights from all experts.
        Ensure mathematical rigor and clarity.
        """)
        
        messages = prompt.format_messages(
            problem=state["problem"],
            analysis=state["conceptual_analysis"],
            solution=state["methodical_solution"],
            validation=state["validation_report"]
        )
        response = self.llm.invoke(messages)
        synthesis = response.content
        
        if self.tracer:
            self.tracer.log_agent_step(
                state.get("problem_id", "unknown"),
                state.get("iteration_count", 0),
                "orchestrator",
                "synthesis",
                "Complete expert outputs",
                synthesis[:500],
                state.get("confidence", 0.8)
            )
        
        state["synthesized_solution"] = synthesis
        return state
    
    def extract_final_answer(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Extract the definitive final answer"""
        prompt = ChatPromptTemplate.from_template("""
        Extract the final answer from this comprehensive solution:
        
        {synthesis}
        
        Provide ONLY the final answer in the most appropriate mathematical format.
        Be precise and concise.
        """)
        
        messages = prompt.format_messages(synthesis=state["synthesized_solution"])
        response = self.llm.invoke(messages)
        final_answer = response.content.strip()
        
        if self.tracer:
            self.tracer.log_agent_step(
                state.get("problem_id", "unknown"),
                state.get("iteration_count", 0),
                "orchestrator",
                "extraction",
                "Final synthesis",
                final_answer,
                state.get("confidence", 0.85)
            )
        
        state["extracted_answer"] = final_answer
        return state