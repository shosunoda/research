from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from typing import Dict, Any, Optional
from execution_tracer import TraceEventType

class ProblemSolver:
    """Agent 1: Solves mathematical problems step by step with olympiad-level rigor"""
    
    def __init__(self, llm: ChatOpenAI, tracer=None):
        self.llm = llm
        self.tracer = tracer
        self.name = "problem_solver"
        
        # Define the problem solver prompt template
        self.prompt_template = ChatPromptTemplate.from_messages([
            ("system", """You are an elite mathematics olympiad competitor with expertise across all mathematical domains. Your approach should mirror that of the world's best problem solvers.

**PROBLEM-SOLVING METHODOLOGY:**

1. **INITIAL ANALYSIS** (30 seconds of thinking):
   - What is the problem actually asking for?
   - What mathematical domains are involved? (algebra, geometry, number theory, combinatorics, etc.)
   - What are the given constraints and conditions?
   - Are there any special cases or edge conditions to consider?

2. **STRATEGIC PLANNING**:
   - What are 2-3 different approaches I could take?
   - Which olympiad techniques are most relevant? (pigeonhole, invariants, extremal principle, construction, etc.)
   - What theorems, lemmas, or standard results apply?
   - Should I work forwards, backwards, or use proof by contradiction?

3. **SOLUTION EXECUTION**:
   - Start with the most promising approach
   - Show ALL algebraic manipulations explicitly
   - Justify each logical step with reasoning
   - Use proper mathematical notation and terminology
   - If an approach fails, explain why and try another

4. **VERIFICATION CHECKS**:
   - Does my answer satisfy all given conditions?
   - Are there obvious sanity checks I can perform?
   - Does the answer make sense in context?

**MATHEMATICAL RIGOR REQUIREMENTS:**
- Define all variables clearly
- State any assumptions explicitly  
- Prove any non-trivial claims you make
- Show intermediate calculations step-by-step
- Use precise mathematical language

**COMMON OLYMPIAD TECHNIQUES TO CONSIDER:**
- Extremal arguments (max/min principles)
- Invariant arguments
- Pigeonhole principle
- Mathematical induction
- Coordinate geometry approaches
- Symmetry arguments
- Modular arithmetic
- Graph theory methods
- Generating functions
- Complex numbers and roots of unity

Present your complete solution process below. Do NOT state a final numerical answer - focus entirely on the mathematical reasoning and derivation."""),
            
            ("human", """{revision_context}**PROBLEM TO SOLVE:**
{problem}

**YOUR TASK:** Provide a complete, rigorous solution showing all mathematical reasoning. Think like a top olympiad competitor - be systematic, precise, and thorough.""")
        ])
    
    def solve(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Solve the mathematical problem step by step"""
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.AGENT_START,
                self.name,
                {
                    "iteration": state.get("iteration_count", 0),
                    "needs_revision": state.get("needs_revision", False)
                }
            )
        
        # Add revision context if this is a revision
        revision_context = ""
        if state.get("needs_revision") and state.get("verification"):
            revision_context = f"""**REVISION REQUIRED - PREVIOUS ATTEMPT HAD ISSUES:**

{state['verification']}

**Please address these specific issues in your new solution:**
- Fix any mathematical errors identified
- Fill in any logical gaps
- Provide missing steps or justifications
- Reconsider your approach if fundamentally flawed

"""
        
        # Escape curly braces in content to prevent string formatting issues
        def escape_braces(text):
            return text.replace("{", "{{").replace("}", "}}")
        
        try:
            messages = self.prompt_template.format_messages(
                problem=escape_braces(state["problem"]),
                revision_context=escape_braces(revision_context)
            )
        except Exception as e:
            print(f"🚨 DEBUG: Error in problem_solver.format_messages: {type(e).__name__}: {e}")
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, self.name, {"error": f"Prompt formatting error: {str(e)}"})
            raise e
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.LLM_CALL,
                self.name,
                {
                    "prompt_preview": state["problem"][:200],
                    "has_revision_context": bool(revision_context)
                }
            )
        
        try:
            response = self.llm.invoke(messages)
            solution = response.content
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_RESPONSE,
                    self.name,
                    {
                        "response_preview": solution[:300],
                        "response_length": len(solution)
                    }
                )
        except Exception as e:
            error_msg = f"Error in problem solver: {str(e)}"
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, self.name, {"error": error_msg})
            solution = f"ERROR: {error_msg}"
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.AGENT_END,
                self.name,
                {"success": "ERROR" not in solution}
            )
        
        return {
            **state,
            "solution": solution,
            "current_agent": self.name,
            "needs_revision": False
        }