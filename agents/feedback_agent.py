from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from typing import Dict, Any
from execution_tracer import TraceEventType

class FeedbackAgent:
    """Specialized agent for providing feedback and improvement recommendations"""
    
    def __init__(self, llm: ChatOpenAI, tracer=None):
        self.llm = llm
        self.tracer = tracer
        self.name = "feedback_agent"
        
        # Define the feedback prompt template
        self.prompt_template = ChatPromptTemplate.from_messages([
            ("system", """You are an expert mathematical mentor and feedback provider. Your role is to assess the overall problem-solving process and provide constructive feedback to improve solution quality.

**YOUR RESPONSIBILITIES:**

1. **PROCESS EVALUATION:**
   - Assess how well the multi-agent system worked together
   - Evaluate coordination effectiveness between agents
   - Identify areas where agent collaboration could improve
   - Review the overall problem-solving workflow

2. **SOLUTION QUALITY ASSESSMENT:**
   - Evaluate mathematical correctness and rigor
   - Assess clarity and organization of the solution
   - Check completeness and thoroughness
   - Verify that all problem requirements are met

3. **AGENT-SPECIFIC FEEDBACK:**
   - ConceptualAnalyzer: Quality of problem understanding and planning
   - MethodicalSolver: Execution accuracy and step-by-step clarity  
   - ValidationChecker: Thoroughness of verification and error detection
   - Orchestrator: Coordination effectiveness and synthesis quality

4. **IMPROVEMENT RECOMMENDATIONS:**
   - Suggest specific improvements for current solution
   - Recommend process improvements for future problems
   - Identify missing elements or gaps
   - Propose alternative approaches or methods

5. **DECISION SUPPORT:**
   - Recommend if solution needs revision (NEEDS_REVISION)
   - Determine if solution is acceptable (ACCEPTABLE)
   - Assess confidence level in final answer
   - Provide overall quality score (0-10)

6. **OUTPUT FORMAT:**
   **OVERALL STATUS:** [ACCEPTABLE/NEEDS_REVISION/MAJOR_ISSUES]
   **QUALITY SCORE:** [0-10]
   **PROCESS ASSESSMENT:** [How well did agents work together?]
   **SOLUTION STRENGTHS:** [What was done well?]
   **AREAS FOR IMPROVEMENT:** [Specific issues to address]
   **AGENT FEEDBACK:** [Specific feedback for each agent]
   **RECOMMENDATIONS:** [Concrete improvement suggestions]
   **CONFIDENCE:** [High/Medium/Low in final answer]

**CRITICAL:** Be constructive and specific. Focus on helping the system learn and improve."""),
            
            ("human", """**ORIGINAL PROBLEM:**
{problem}

**ORCHESTRATOR GUIDANCE:**
{orchestrator_guidance}

**CONCEPTUAL ANALYSIS:**
{conceptual_analysis}

**METHODICAL SOLUTION:**
{methodical_solution}

**VALIDATION REPORT:**
{validation_report}

**SYNTHESIZED SOLUTION:**
{synthesized_solution}

**EXTRACTED ANSWER:**
{extracted_answer}

**ITERATION:** {iteration_count}

**YOUR TASK:** Provide comprehensive feedback on the entire problem-solving process and determine if the solution is acceptable or needs revision.""")
        ])
    
    def provide_feedback(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Provide comprehensive feedback on the solution process"""
        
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
                orchestrator_guidance=escape_braces(state.get("orchestrator_guidance", "No guidance provided.")),
                conceptual_analysis=escape_braces(state.get("conceptual_analysis", "No analysis available.")),
                methodical_solution=escape_braces(state.get("methodical_solution", "No solution available.")),
                validation_report=escape_braces(state.get("validation_report", "No validation available.")),
                synthesized_solution=escape_braces(state.get("synthesized_solution", "No synthesis available.")),
                extracted_answer=escape_braces(state.get("extracted_answer", "No answer extracted.")),
                iteration_count=state.get("iteration_count", 0)
            )
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_CALL,
                    self.name,
                    {"feedback_request": "Comprehensive process and solution assessment"}
                )
            
            response = self.llm.invoke(messages)
            feedback = response.content.strip()
            
            # Determine if revision is needed based on feedback
            needs_revision = ("NEEDS_REVISION" in feedback or "MAJOR_ISSUES" in feedback) and state.get("iteration_count", 0) < 3
            
            # Extract confidence level (rough heuristic)
            if "High" in feedback:
                confidence = 0.9
            elif "Medium" in feedback:
                confidence = 0.6
            else:
                confidence = 0.3
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_RESPONSE,
                    self.name,
                    {
                        "feedback_preview": feedback[:300],
                        "needs_revision": needs_revision,
                        "confidence": confidence
                    }
                )
        except Exception as e:
            error_msg = f"Error in feedback agent: {str(e)}"
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, self.name, {"error": error_msg})
            feedback = f"ERROR: {error_msg}"
            needs_revision = False
            confidence = 0.0
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.DECISION,
                self.name,
                {
                    "needs_revision": needs_revision,
                    "confidence": confidence,
                    "reason": "Process assessment completed"
                }
            )
            
            self.tracer.trace(
                TraceEventType.AGENT_END,
                self.name,
                {"feedback_completed": True}
            )
        
        return {
            **state,
            "feedback_report": feedback,
            "needs_revision": needs_revision,
            "confidence": confidence,
            "current_agent": self.name
        }