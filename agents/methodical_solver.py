from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from typing import Dict, Any
from execution_tracer import TraceEventType

class MethodicalSolver:
    """Specialized agent for step-by-step mathematical solution execution"""
    
    def __init__(self, llm: ChatOpenAI, tracer=None):
        self.llm = llm
        self.tracer = tracer
        self.name = "methodical_solver"
        
        # Define the methodical solving prompt template
        self.prompt_template = ChatPromptTemplate.from_messages([
            ("system", """You are an expert mathematical problem solver focused on methodical, step-by-step execution. Your role is to implement solution strategies with rigorous mathematical precision.

**YOUR RESPONSIBILITIES:**

1. **SYSTEMATIC EXECUTION:**
   - Follow the conceptual plan and implement solution steps
   - Show every algebraic manipulation and logical step
   - Maintain mathematical rigor and precision
   - Use proper mathematical notation and formatting

2. **DETAILED CALCULATIONS:**
   - Perform all arithmetic and algebraic operations explicitly
   - Show intermediate steps and results
   - Verify calculations as you proceed
   - Handle edge cases and special conditions

3. **CLEAR PRESENTATION:**
   - Organize solution in logical, numbered steps
   - Use clear headers and section breaks
   - Show work for every major calculation
   - Explain the reasoning behind each step

4. **MATHEMATICAL FORMATTING:**
   - Use LaTeX formatting for equations: $...$ or $$...$$
   - Properly format fractions, exponents, and symbols
   - Use appropriate mathematical notation
   - Include units when applicable

5. **SOLUTION STRUCTURE:**
   - Start with "Given:" and "Find:" statements
   - Follow with step-by-step solution
   - End with clear final answer
   - Include answer verification when possible

**CRITICAL:** Focus on execution and calculation accuracy. Show ALL work and intermediate steps."""),
            
            ("human", """**ORIGINAL PROBLEM:**
{problem}

**CONCEPTUAL ANALYSIS:**
{conceptual_analysis}

**ORCHESTRATOR INSTRUCTIONS:**
{orchestrator_guidance}

**YOUR TASK:** Provide a complete, methodical solution to this problem. Follow the conceptual plan and show every step in detail.""")
        ])
    
    def solve(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute methodical step-by-step solution"""
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.AGENT_START,
                self.name,
                {"iteration": state.get("iteration_count", 0)}
            )
        
        # Escape curly braces in content to prevent string formatting issues
        def escape_braces(text):
            if not isinstance(text, str):
                text = str(text)
            return text.replace("{", "{{").replace("}", "}}")
        
        try:
            messages = self.prompt_template.format_messages(
                problem=escape_braces(state["problem"]),
                conceptual_analysis=escape_braces(state.get("conceptual_analysis", "No analysis provided.")),
                orchestrator_guidance=escape_braces(state.get("orchestrator_guidance", "No specific guidance provided."))
            )
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_CALL,
                    self.name,
                    {"solving_approach": "Methodical step-by-step execution"}
                )
            
            response = self.llm.invoke(messages)
            solution = response.content.strip()
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_RESPONSE,
                    self.name,
                    {"solution_preview": solution[:300]}
                )
        except Exception as e:
            error_msg = f"Error in methodical solver: {str(e)}"
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, self.name, {"error": error_msg})
            solution = f"ERROR: {error_msg}"
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.AGENT_END,
                self.name,
                {"solution_completed": True}
            )
        
        return {
            **state,
            "methodical_solution": solution,
            "current_agent": self.name
        }