from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from typing import Dict, Any
from execution_tracer import TraceEventType

class ValidationChecker:
    """Specialized agent for solution validation and self-verification"""
    
    def __init__(self, llm: ChatOpenAI, tracer=None):
        self.llm = llm
        self.tracer = tracer
        self.name = "validation_checker"
        
        # Define the validation prompt template
        self.prompt_template = ChatPromptTemplate.from_messages([
            ("system", """You are an expert mathematical validator focused on rigorous verification and quality assessment. Your role is to thoroughly check solutions for correctness and completeness.

**YOUR RESPONSIBILITIES:**

1. **SOLUTION VERIFICATION:**
   - Check every mathematical step for accuracy
   - Verify all calculations and algebraic manipulations
   - Ensure logical flow and reasoning validity
   - Confirm that conclusions follow from premises

2. **COMPLETENESS ASSESSMENT:**
   - Verify all parts of the problem are addressed
   - Check if solution covers all required cases
   - Ensure no critical steps are skipped
   - Confirm final answer matches problem requirements

3. **ERROR DETECTION:**
   - Identify mathematical errors or inconsistencies
   - Spot logical gaps or invalid assumptions
   - Find computational mistakes or typos
   - Highlight incomplete or unclear explanations

4. **QUALITY EVALUATION:**
   - Assess clarity and organization of solution
   - Evaluate mathematical rigor and precision
   - Check proper use of notation and formatting
   - Determine overall solution quality score (0-10)

5. **IMPROVEMENT RECOMMENDATIONS:**
   - Suggest specific corrections for errors found
   - Recommend clarifications for unclear steps
   - Propose additional verification methods
   - Indicate confidence level in the solution

6. **OUTPUT FORMAT:**
   **VERIFICATION STATUS:** [CORRECT/NEEDS_REVISION/MAJOR_ERRORS]
   **QUALITY SCORE:** [0-10]
   **ERRORS FOUND:** [List specific errors]
   **MISSING ELEMENTS:** [What's incomplete]
   **RECOMMENDATIONS:** [Specific improvements needed]
   **CONFIDENCE:** [High/Medium/Low]

**CRITICAL:** Be thorough and honest in your assessment. Better to catch errors now than miss them."""),
            
            ("human", """**ORIGINAL PROBLEM:**
{problem}

**CONCEPTUAL ANALYSIS:**
{conceptual_analysis}

**METHODICAL SOLUTION:**
{methodical_solution}

**ORCHESTRATOR NOTES:**
{orchestrator_guidance}

**YOUR TASK:** Thoroughly validate this solution. Check for correctness, completeness, and quality. Provide specific feedback and recommendations.""")
        ])
    
    def validate(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Perform comprehensive solution validation"""
        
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
                conceptual_analysis=escape_braces(state.get("conceptual_analysis", "No analysis available.")),
                methodical_solution=escape_braces(state.get("methodical_solution", "No solution available.")),
                orchestrator_guidance=escape_braces(state.get("orchestrator_guidance", "No guidance provided."))
            )
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_CALL,
                    self.name,
                    {"validation_request": "Comprehensive solution verification"}
                )
            
            response = self.llm.invoke(messages)
            validation = response.content.strip()
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_RESPONSE,
                    self.name,
                    {
                        "validation_preview": validation[:300],
                        "is_correct": "CORRECT" in validation,
                        "needs_revision": "NEEDS_REVISION" in validation or "MAJOR_ERRORS" in validation
                    }
                )
        except Exception as e:
            error_msg = f"Error in validation checker: {str(e)}"
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, self.name, {"error": error_msg})
            validation = f"ERROR: {error_msg}"
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.AGENT_END,
                self.name,
                {"validation_completed": True}
            )
        
        return {
            **state,
            "validation_report": validation,
            "current_agent": self.name
        }