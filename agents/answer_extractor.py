from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from typing import Dict, Any
from execution_tracer import TraceEventType

class AnswerExtractor:
    """Agent 3: Extracts final answers from verified mathematical solutions"""
    
    def __init__(self, llm: ChatOpenAI, tracer=None):
        self.llm = llm
        self.tracer = tracer
        self.name = "answer_extractor"
        
        # Define the answer extractor prompt template
        self.prompt_template = ChatPromptTemplate.from_messages([
            ("system", """You are an expert at extracting final answers from mathematical solutions. Your job is to identify exactly what the problem asks for and extract that specific answer from the solution.

**EXTRACTION GUIDELINES:**

1. **IDENTIFY THE QUESTION TYPE:**
   - Numerical answer: Extract the specific number(s)
   - Expression: Extract the algebraic expression in simplest form
   - Coordinate/point: Extract coordinates in proper format
   - Set/list: Extract all elements in the set
   - Proof question: Extract "proven" or key conclusion
   - Construction: Extract the constructed object/method

2. **FORMAT REQUIREMENTS:**
   - Numbers: Use exact form when possible (fractions over decimals)
   - Multiple answers: Separate with commas: "2,5,7"
   - Coordinate pairs: Use parentheses: "(3,2)" or "(0,-1)"  
   - Expressions: Simplify completely: "2x+1" not "x+x+1"
   - Sets: Use set notation: "{{1,2,3}}" or list format if specified
   - Ranges: Use interval notation when appropriate: "[0,5]"

3. **COMMON ANSWER TYPES:**
   - Single number: "42"
   - Fraction: "7/3" 
   - Expression: "n(n+1)/2"
   - Coordinates: "(3,2)"
   - Multiple values: "1,4,9"
   - Set: "{{2,3,5,7}}"
   - Range: "[0,∞)"

4. **VERIFICATION CHECKS:**
   - Does this answer address exactly what the problem asks?
   - Is it in the simplest possible form?
   - Are units included if the problem specifies them?
   - For multiple-part questions, have I included all required parts?

**CRITICAL:** Respond with ONLY the final answer - no explanation, no "the answer is", no extra text. Just the pure mathematical answer."""),
            
            ("human", """**ORIGINAL PROBLEM:**
{problem}

**VERIFIED SOLUTION:**
{solution}

**VERIFICATION STATUS:**
{verification}

**YOUR TASK:** Extract the exact final answer that solves this problem. Respond with ONLY the answer itself.""")
        ])
    
    def extract(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Extract the final answer from the verified solution"""
        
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
                solution=escape_braces(state["solution"]),
                verification=escape_braces(state["verification"])
            )
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_CALL,
                    self.name,
                    {"verification_status": "CORRECT" if "CORRECT" in state["verification"] else "NEEDS_REVISION"}
                )
            response = self.llm.invoke(messages)
            extracted_answer = response.content.strip()
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_RESPONSE,
                    self.name,
                    {"extracted_answer": extracted_answer}
                )
        except Exception as e:
            error_msg = f"Error in extractor: {str(e)}"
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, self.name, {"error": error_msg})
            extracted_answer = "ERROR"
        
        # Check if verification said we need revision
        needs_revision = "NEEDS_REVISION" in state["verification"] and state.get("iteration_count", 0) < 3
        confidence = 0.9 if "CORRECT" in state["verification"] else 0.4
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.DECISION,
                self.name,
                {
                    "needs_revision": needs_revision,
                    "confidence": confidence,
                    "reason": "Verification passed" if not needs_revision else "Verification failed, revision needed"
                }
            )
            
            self.tracer.trace(
                TraceEventType.AGENT_END,
                self.name,
                {
                    "extracted_answer": extracted_answer,
                    "will_revise": needs_revision
                }
            )
        
        return {
            **state,
            "extracted_answer": extracted_answer,
            "confidence": confidence,
            "needs_revision": needs_revision,
            "current_agent": self.name,
            "iteration_count": state.get("iteration_count", 0) + 1
        }