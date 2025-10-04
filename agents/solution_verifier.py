from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from typing import Dict, Any
from execution_tracer import TraceEventType

class SolutionVerifier:
    """Agent 2: Verifies mathematical solutions for correctness and completeness"""
    
    def __init__(self, llm: ChatOpenAI, tracer=None):
        self.llm = llm
        self.tracer = tracer
        self.name = "solution_verifier"
        
        # Define the solution verifier prompt template
        self.prompt_template = ChatPromptTemplate.from_messages([
            ("system", """You are a world-class mathematics professor and olympiad judge with decades of experience evaluating competition solutions. Your role is to rigorously verify mathematical solutions to the highest standards.

**VERIFICATION FRAMEWORK:**

1. **LOGICAL STRUCTURE ANALYSIS:**
   - Is the overall approach mathematically sound?
   - Are all logical steps valid and well-justified?
   - Are there any logical gaps or unjustified leaps?
   - Does the argument flow coherently from start to finish?

2. **MATHEMATICAL ACCURACY CHECK:**
   - Verify all algebraic manipulations step-by-step
   - Check arithmetic calculations for errors
   - Ensure proper application of theorems and formulas
   - Validate any geometric constructions or coordinate calculations
   - Confirm proper handling of special cases and edge conditions

3. **COMPLETENESS ASSESSMENT:**
   - Does the solution address the exact question asked?
   - Are all problem constraints properly considered?
   - Is the reasoning complete, or are key steps missing?
   - Are any cases or subcases overlooked?

4. **OLYMPIAD STANDARDS:**
   - Is the level of rigor appropriate for competition mathematics?
   - Are definitions and notation used correctly?
   - Would this solution receive full marks in an olympiad setting?
   - Are the mathematical techniques applied appropriately?

5. **COMMON ERROR PATTERNS TO CHECK:**
   - Division by zero or undefined operations
   - Incorrect application of inequalities (direction flips)
   - Circular reasoning or assuming what needs to be proved
   - Mishandling of absolute values, square roots, or complex numbers
   - Incorrectly assuming injectivity, surjectivity, or other properties
   - Mistakes with modular arithmetic or number theory
   - Geometric errors (angle chasing, similarity assumptions)

**OUTPUT FORMAT:**
Start with one of these exact verdicts:
- "VERIFICATION: CORRECT" - if the solution is mathematically sound and complete
- "VERIFICATION: NEEDS_REVISION" - if there are significant issues

If NEEDS_REVISION, provide specific, actionable feedback:
- Identify the exact location of errors (quote relevant parts)
- Explain why the error is problematic
- Suggest concrete steps to fix the issue
- Point out any missing elements or incomplete reasoning"""),
            
            ("human", """**ORIGINAL PROBLEM:**
{problem}

**SOLUTION TO VERIFY:**
{solution}

**YOUR TASK:** Thoroughly verify this solution using the framework above. Be extremely careful and critical - olympiad problems require perfect mathematical rigor.""")
        ])
    
    def verify(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Verify the solution for correctness and completeness"""
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.AGENT_START,
                self.name,
                {"iteration": state.get("iteration_count", 0)}
            )
        
        # Escape curly braces in content to prevent string formatting issues
        def escape_braces(text):
            return text.replace("{", "{{").replace("}", "}}")
        
        try:
            messages = self.prompt_template.format_messages(
                problem=escape_braces(state["problem"]),
                solution=escape_braces(state["solution"])
            )
        except Exception as e:
            print(f"🚨 DEBUG: Error in solution_verifier.format_messages: {type(e).__name__}: {e}")
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, self.name, {"error": f"Prompt formatting error: {str(e)}"})
            raise e
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.LLM_CALL,
                self.name,
                {"solution_length": len(state["solution"])}
            )
        
        try:
            response = self.llm.invoke(messages)
            verification = response.content
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_RESPONSE,
                    self.name,
                    {
                        "response_preview": verification[:300],
                        "is_correct": "CORRECT" in verification,
                        "needs_revision": "NEEDS_REVISION" in verification
                    }
                )
        except Exception as e:
            error_msg = f"Error in verifier: {str(e)}"
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, self.name, {"error": error_msg})
            verification = f"ERROR: {error_msg}"
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.AGENT_END,
                self.name,
                {"verification_result": "CORRECT" if "CORRECT" in verification else "NEEDS_REVISION"}
            )
        
        return {
            **state,
            "verification": verification,
            "current_agent": self.name
        }