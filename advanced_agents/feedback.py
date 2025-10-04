"""
Feedback Agent
Meta-analysis and quality assessment of the entire problem-solving process
"""

from langchain_core.prompts import ChatPromptTemplate
from typing import Dict, Any
import re


class FeedbackAgent:
    def __init__(self, llm, tracer=None):
        self.llm = llm
        self.tracer = tracer
        
    def provide_feedback(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Provide comprehensive feedback on the problem-solving process"""
        prompt = ChatPromptTemplate.from_template("""
        You are a mathematical process evaluator. Assess the entire problem-solving workflow.
        
        Problem: {problem}
        
        Orchestrator Guidance: {guidance}
        
        Conceptual Analysis: {analysis}
        
        Solution Attempt: {solution}
        
        Validation Results: {validation}
        
        Current Confidence: {confidence}
        Iteration: {iteration}
        
        Evaluate the overall process:
        
        1. **Process Quality**: How well did the team coordinate and execute?
        2. **Solution Coherence**: Do all components work together logically?
        3. **Mathematical Rigor**: Is the overall approach mathematically sound?
        4. **Completeness**: Are there any gaps or missing elements?
        5. **Improvement Areas**: What could be enhanced in the next iteration?
        6. **Final Assessment**: Should we accept this solution or refine further?
        
        Provide your assessment:
        
        FEEDBACK: [Comprehensive evaluation of the process and solution quality]
        FINAL_CONFIDENCE: [Updated confidence score 0.0-1.0 based on full assessment]
        NEEDS_REVISION: [true if the team should iterate further, false if ready to finalize]
        
        Consider that extensive revision may not always improve the solution.
        """)
        
        messages = prompt.format_messages(
            problem=state["problem"],
            guidance=state["orchestrator_guidance"],
            analysis=state["conceptual_analysis"],
            solution=state["methodical_solution"],
            validation=state["validation_report"],
            confidence=state.get("confidence", 0.0),
            iteration=state.get("iteration_count", 0)
        )
        response = self.llm.invoke(messages)
        feedback = response.content
        
        # Extract final confidence and revision decision with better parsing
        confidence_match = re.search(r'FINAL_CONFIDENCE:\s*([0-9]*\.?[0-9]+)', feedback)
        revision_match = re.search(r'NEEDS_REVISION:\s*(true|false)', feedback, re.IGNORECASE)
        
        final_confidence = float(confidence_match.group(1)) if confidence_match else state.get("confidence", 0.75)
        needs_revision = revision_match.group(1).lower() == 'true' if revision_match else False
        
        # Apply iteration limits - prevent infinite loops
        if state.get("iteration_count", 0) >= state.get("max_iterations", 4) - 1:
            needs_revision = False
            final_confidence = max(final_confidence, 0.6)  # Force reasonable confidence at end
        
        if self.tracer:
            self.tracer.log_agent_step(
                state.get("problem_id", "unknown"),
                state.get("iteration_count", 0),
                "feedback_agent",
                "feedback",
                f"Complete process assessment",
                feedback[:600],
                final_confidence
            )
        
        state["feedback_report"] = feedback
        state["confidence"] = final_confidence
        state["needs_revision"] = needs_revision
        state["iteration_count"] = state.get("iteration_count", 0) + 1
        
        return state