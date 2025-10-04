"""
Validation Checker Agent
Rigorous verification and quality assessment of mathematical solutions
"""

from langchain_core.prompts import ChatPromptTemplate
from typing import Dict, Any
import re


class ValidationChecker:
    def __init__(self, llm, tracer=None):
        self.llm = llm
        self.tracer = tracer
        
    def validate(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Perform comprehensive solution validation"""
        prompt = ChatPromptTemplate.from_template("""
        You are a mathematical validation expert. Rigorously check this solution.
        
        Problem: {problem}
        
        Expert Analysis: {analysis}
        
        Proposed Solution: {solution}
        
        Validate the solution by checking:
        
        1. **Mathematical Correctness**: Are all calculations accurate?
        2. **Logical Flow**: Does each step follow logically from the previous?
        3. **Method Appropriateness**: Is the chosen approach suitable for this problem?
        4. **Completeness**: Does the solution fully address all parts of the problem?
        5. **Answer Format**: Is the final answer in the correct format?
        6. **Common Errors**: Check for typical mistakes in this type of problem
        
        Based on your analysis, provide:
        
        VALIDATION: [Detailed assessment of the solution quality and correctness]
        CONFIDENCE: [Rate 0.0-1.0 how confident you are in this solution]
        NEEDS_REVISION: [true if solution needs major revision, false if acceptable]
        
        Be thorough but decisive in your assessment.
        """)
        
        messages = prompt.format_messages(
            problem=state["problem"],
            analysis=state["conceptual_analysis"],
            solution=state["methodical_solution"]
        )
        response = self.llm.invoke(messages)
        validation = response.content
        
        # Extract confidence and revision flag with better parsing
        confidence_match = re.search(r'CONFIDENCE:\s*([0-9]*\.?[0-9]+)', validation)
        revision_match = re.search(r'NEEDS_REVISION:\s*(true|false)', validation, re.IGNORECASE)
        
        confidence = float(confidence_match.group(1)) if confidence_match else 0.75
        needs_revision = revision_match.group(1).lower() == 'true' if revision_match else False
        
        # Apply iteration limits - force acceptance after max iterations
        if state.get("iteration_count", 0) >= state.get("max_iterations", 4) - 1:
            needs_revision = False
            confidence = max(confidence, 0.65)  # Minimum acceptable confidence
        
        if self.tracer:
            self.tracer.log_agent_step(
                state.get("problem_id", "unknown"),
                state.get("iteration_count", 0),
                "validation_checker",
                "validation",
                f"Solution verification",
                validation[:600],
                confidence
            )
        
        state["validation_report"] = validation
        state["confidence"] = confidence
        state["needs_revision"] = needs_revision
        
        return state