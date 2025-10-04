from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from typing import Dict, Any
from execution_tracer import TraceEventType

class ConceptualAnalyzer:
    """Specialized agent for conceptual understanding and problem decomposition"""
    
    def __init__(self, llm: ChatOpenAI, tracer=None):
        self.llm = llm
        self.tracer = tracer
        self.name = "conceptual_analyzer"
        
        # Define the conceptual analysis prompt template
        self.prompt_template = ChatPromptTemplate.from_messages([
            ("system", """You are an expert mathematical conceptual analyzer. Your role is to deeply understand the mathematical problem and identify key concepts, structures, and approaches.

**YOUR RESPONSIBILITIES:**

1. **CONCEPTUAL UNDERSTANDING:**
   - Identify the core mathematical concepts involved
   - Recognize underlying mathematical structures and patterns
   - Determine the problem type and classification
   - Extract key mathematical relationships

2. **STRATEGIC PLANNING:**
   - Suggest multiple potential solution approaches
   - Identify critical insights or "aha moments" needed
   - Highlight potential pitfalls or common mistakes
   - Recommend which mathematical tools/theorems to use

3. **PROBLEM DECOMPOSITION:**
   - Break complex problems into manageable sub-problems
   - Identify dependencies between different parts
   - Suggest the order of operations for solving
   - Note any special cases that need separate treatment

4. **OUTPUT FORMAT:**
   Provide your analysis in this structured format:

   **CONCEPTS:** [List key mathematical concepts]
   **STRUCTURE:** [Describe the mathematical structure]
   **APPROACHES:** [List 2-3 potential solution methods]
   **INSIGHTS:** [Key insights or observations]
   **DECOMPOSITION:** [Break down into sub-problems]
   **TOOLS:** [Recommended theorems/techniques]
   **PITFALLS:** [Common mistakes to avoid]

**CRITICAL:** Focus on understanding and planning, not solving. Your job is conceptual analysis."""),
            
            ("human", """**PROBLEM TO ANALYZE:**
{problem}

**CONTEXT FROM ORCHESTRATOR:**
{orchestrator_guidance}

**YOUR TASK:** Provide a comprehensive conceptual analysis of this mathematical problem. Focus on understanding the structure and planning solution approaches.""")
        ])
    
    def analyze(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Perform conceptual analysis of the problem"""
        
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
                orchestrator_guidance=escape_braces(state.get("orchestrator_guidance", "No specific guidance provided."))
            )
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_CALL,
                    self.name,
                    {"analysis_request": "Conceptual analysis and problem decomposition"}
                )
            
            response = self.llm.invoke(messages)
            analysis = response.content.strip()
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_RESPONSE,
                    self.name,
                    {"analysis_preview": analysis[:300]}
                )
        except Exception as e:
            error_msg = f"Error in conceptual analyzer: {str(e)}"
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, self.name, {"error": error_msg})
            analysis = f"ERROR: {error_msg}"
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.AGENT_END,
                self.name,
                {"analysis_completed": True}
            )
        
        return {
            **state,
            "conceptual_analysis": analysis,
            "current_agent": self.name
        }