"""
Agents module for the multi-agent mathematical problem solving system.

This module contains individual agent classes that handle specific parts
of the problem-solving pipeline:

ORIGINAL AGENTS:
- ProblemSolver: Analyzes and solves mathematical problems
- SolutionVerifier: Verifies solutions for correctness and completeness
- AnswerExtractor: Extracts final answers from verified solutions

ADVANCED MULTI-AGENT SYSTEM:
- OrchestratorAgent: Coordinates specialized solver agents and synthesizes results
- ConceptualAnalyzer: Provides deep problem understanding and strategic planning
- MethodicalSolver: Executes step-by-step mathematical solutions
- ValidationChecker: Performs rigorous solution verification
- FeedbackAgent: Provides quality assessment and improvement recommendations
"""

from .problem_solver import ProblemSolver
from .solution_verifier import SolutionVerifier
from .answer_extractor import AnswerExtractor
from .orchestrator_agent import OrchestratorAgent
from .conceptual_analyzer import ConceptualAnalyzer
from .methodical_solver import MethodicalSolver
from .validation_checker import ValidationChecker
from .feedback_agent import FeedbackAgent

__all__ = [
    'ProblemSolver', 'SolutionVerifier', 'AnswerExtractor',
    'OrchestratorAgent', 'ConceptualAnalyzer', 'MethodicalSolver', 
    'ValidationChecker', 'FeedbackAgent'
]