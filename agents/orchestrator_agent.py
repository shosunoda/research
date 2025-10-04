from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from typing import Dict, Any
from execution_tracer import TraceEventType

class OrchestratorAgent:
    """Central orchestrator that coordinates specialized solver agents"""
    
    def __init__(self, llm: ChatOpenAI, tracer=None):
        self.llm = llm
        self.tracer = tracer
        self.name = "orchestrator"
        
        # Define the orchestration prompt template
        self.prompt_template = ChatPromptTemplate.from_messages([
            ("system", """You are the master orchestrator for a multi-agent mathematical problem-solving system. Your role is to coordinate specialized agents and synthesize their outputs into a unified solution.

**YOUR SPECIALIZED AGENTS:**
1. **ConceptualAnalyzer** - Provides deep problem understanding and strategic planning
2. **MethodicalSolver** - Executes step-by-step mathematical solutions
3. **ValidationChecker** - Performs rigorous solution verification and quality assessment

**YOUR RESPONSIBILITIES:**

1. **INITIAL COORDINATION:**
   - Analyze the incoming problem and determine complexity
   - Provide guidance to each specialized agent
   - Set expectations and constraints for the solution process
   - Identify any special requirements or edge cases

2. **SYNTHESIS AND INTEGRATION:**
   - Combine insights from ConceptualAnalyzer with MethodicalSolver's execution
   - Integrate ValidationChecker's feedback and recommendations
   - Resolve conflicts between different agent perspectives
   - Ensure coherent final solution narrative

3. **QUALITY MANAGEMENT:**
   - Monitor overall solution quality and completeness
   - Decide if revision cycles are needed
   - Balance thoroughness with efficiency
   - Ensure mathematical rigor is maintained throughout

4. **OUTPUT COORDINATION:**
   - Generate unified problem analysis
   - Provide clear guidance to each agent based on problem type
   - Synthesize final comprehensive solution
   - Extract clean final answer

**CURRENT TASK:** {task_type}

**OUTPUT FORMAT DEPENDS ON TASK:**
- For INITIAL_GUIDANCE: Provide specific instructions for each agent
- For SYNTHESIS: Combine all agent outputs into unified solution  
- For FINAL_EXTRACTION: Extract clean final answer from synthesized solution

**CRITICAL:** Your role is coordination and synthesis, not direct problem solving. Leverage your agents' expertise effectively."""),
            
            ("human", """**PROBLEM:**
{problem}

**CURRENT TASK:** {task_type}

**AVAILABLE AGENT OUTPUTS:**
{agent_outputs}

**PREVIOUS FEEDBACK (if any):**
{feedback}

**YOUR TASK:** {specific_instructions}""")
        ])
    
    def coordinate(self, state: Dict[str, Any], task_type: str) -> Dict[str, Any]:
        """Coordinate agents based on current task type"""
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.AGENT_START,
                self.name,
                {"task_type": task_type, "iteration": state.get("iteration_count", 0)}
            )
        
        # Escape curly braces in content to prevent string formatting issues
        def escape_braces(text):
            if not isinstance(text, str):
                text = str(text)
            return text.replace("{", "{{").replace("}", "}}")
        
        # Prepare agent outputs and task-specific instructions
        agent_outputs = self._format_agent_outputs(state)
        specific_instructions = self._get_task_instructions(task_type)
        
        try:
            messages = self.prompt_template.format_messages(
                problem=escape_braces(state["problem"]),
                task_type=task_type,
                agent_outputs=escape_braces(agent_outputs),
                feedback=escape_braces(state.get("feedback_report", "No feedback available yet.")),
                specific_instructions=specific_instructions
            )
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_CALL,
                    self.name,
                    {"task_type": task_type, "coordination_mode": "active"}
                )
            
            response = self.llm.invoke(messages)
            coordination_output = response.content.strip()
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_RESPONSE,
                    self.name,
                    {"task_type": task_type, "output_preview": coordination_output[:300]}
                )
        except Exception as e:
            error_msg = f"Error in orchestrator: {str(e)}"
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, self.name, {"error": error_msg})
            coordination_output = f"ERROR: {error_msg}"
        
        # Update state based on task type
        if task_type == "INITIAL_GUIDANCE":
            state["orchestrator_guidance"] = coordination_output
        elif task_type == "SYNTHESIS":
            state["synthesized_solution"] = coordination_output
        elif task_type == "FINAL_EXTRACTION":
            state["extracted_answer"] = coordination_output
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.AGENT_END,
                self.name,
                {"task_type": task_type, "coordination_completed": True}
            )
        
        return {
            **state,
            "current_agent": self.name,
            "last_orchestrator_task": task_type
        }
    
    def _format_agent_outputs(self, state: Dict[str, Any]) -> str:
        """Format available agent outputs for display"""
        outputs = []
        
        if "conceptual_analysis" in state:
            outputs.append(f"**CONCEPTUAL ANALYSIS:**\n{state['conceptual_analysis']}\n")
        
        if "methodical_solution" in state:
            outputs.append(f"**METHODICAL SOLUTION:**\n{state['methodical_solution']}\n")
        
        if "validation_report" in state:
            outputs.append(f"**VALIDATION REPORT:**\n{state['validation_report']}\n")
        
        return "\n".join(outputs) if outputs else "No agent outputs available yet."
    
    def _get_task_instructions(self, task_type: str) -> str:
        """Get specific instructions based on task type"""
        instructions = {
            "INITIAL_GUIDANCE": """Analyze the problem and provide specific guidance for each agent:
- What should ConceptualAnalyzer focus on?
- What approach should MethodicalSolver take?
- What should ValidationChecker prioritize?
- Any special considerations or constraints?""",
            
            "SYNTHESIS": """Combine all agent outputs into a unified, comprehensive solution:
- Integrate conceptual insights with methodical execution
- Address any validation concerns or recommendations
- Create a coherent narrative that flows logically
- Ensure all problem requirements are met""",
            
            "FINAL_EXTRACTION": """Extract the final answer from the synthesized solution:
- Identify exactly what the problem asks for
- Extract the answer in clean, canonical format
- Ensure answer matches the problem's expected format
- Provide only the final answer, no explanation"""
        }
        
        return instructions.get(task_type, "Coordinate the agents appropriately for the current task.")
    
    # Convenience methods for different coordination tasks
    def provide_initial_guidance(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Provide initial guidance to all agents"""
        return self.coordinate(state, "INITIAL_GUIDANCE")
    
    def synthesize_solution(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Synthesize outputs from all solver agents"""
        return self.coordinate(state, "SYNTHESIS")
    
    def extract_final_answer(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Extract final answer from synthesized solution"""
        return self.coordinate(state, "FINAL_EXTRACTION")