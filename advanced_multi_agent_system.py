import json
import os
from typing import Dict, List, Any, TypedDict, Optional
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import StateGraph, END
import re
from pathlib import Path
import time
from datetime import datetime
import logging
from advanced_agents import (
    AdvancedOrchestrator, ConceptualAnalyzer, MethodicalSolver, 
    ValidationChecker, FeedbackAgent
)

class AdvancedJSONTracer:
    def __init__(self, output_dir: str = "advanced_mult            predicted_answer = result.get("predicted_answer", "")
            if not predicted_answer or predicted_answer == "No answer":
                predicted_answer = result.get("extracted_answer", "ERROR: No answer generated")
            
            confidence = result.get("confidence", 0)
            iterations = result.get("iterations", result.get("iteration_count", 0))
            
            norm_predicted = self.normalize_answer(predicted_answer)
            norm_expected = self.normalize_answer(expected_answer)
            is_correct = norm_predicted == norm_expected if norm_expected else False
            
            if is_correct:
                correct += 1
                print(f"✅ CORRECT - Predicted: {predicted_answer}")
            else:
                print(f"❌ INCORRECT - Predicted: {predicted_answer}")
            
            print(f"⚡ Time: {solve_time:.1f}s | 🔄 Iterations: {iterations} | 🎯 Confidence: {confidence:.2f}"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.traces = []
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.session_dir = self.output_dir / self.session_id
        self.session_dir.mkdir(exist_ok=True)
        print(f"JSON Tracing: {self.session_id}")
    
    def log_agent_step(self, problem_id: str, iteration: int, agent_name: str, 
                      task_type: str, input_data: str, output_data: str, confidence: float = 0.0):
        """Log a single agent step"""
        trace_entry = {
            "problem_id": problem_id,
            "iteration": iteration,
            "agent": agent_name,
            "task_type": task_type,
            "input": input_data[:500] + "..." if len(input_data) > 500 else input_data,
            "output": output_data[:1000] + "..." if len(output_data) > 1000 else output_data,
            "confidence": confidence,
            "timestamp": datetime.now().isoformat()
        }
        self.traces.append(trace_entry)
    
    def save_problem_trace(self, problem_id: str, result: Dict[str, Any]):
        """Save trace for a specific problem"""
        problem_traces = [t for t in self.traces if t["problem_id"] == problem_id]
        
        trace_data = {
            "problem_id": problem_id,
            "result": result,
            "agent_steps": problem_traces
        }
        
        trace_file = self.session_dir / f"problem_{problem_id}_trace.json"
        with open(trace_file, 'w') as f:
            json.dump(trace_data, f, indent=2)
    
    def save_session_summary(self, results: dict):
        """Save session summary"""
        summary_file = self.session_dir / "session_summary.json"
        with open(summary_file, 'w') as f:
            json.dump(results, f, indent=2)


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class AdvancedMathProblemState(TypedDict):
    problem: str
    orchestrator_guidance: str
    conceptual_analysis: str
    methodical_solution: str
    validation_report: str
    synthesized_solution: str
    extracted_answer: str
    feedback_report: str
    confidence: float
    needs_revision: bool
    iteration_count: int
    max_iterations: int
    current_agent: str
    problem_id: Optional[str]
    last_orchestrator_task: Optional[str]

class AdvancedOlympiadBenchEvaluator:
    def __init__(self, api_key: str, enable_tracing: bool = True):
        self.llm = ChatOpenAI(
            model="gpt-4o",
            temperature=0.1,
            api_key=api_key
        )
        
        if enable_tracing:
            self.tracer = AdvancedJSONTracer(output_dir="advanced_multi_agent_traces")
        else:
            self.tracer = None
        
        self.max_iterations = 4  
        
        # Initialize modular agents
        self.orchestrator = AdvancedOrchestrator(self.llm, self.tracer)
        self.analyzer = ConceptualAnalyzer(self.llm, self.tracer)
        self.solver = MethodicalSolver(self.llm, self.tracer)
        self.validator = ValidationChecker(self.llm, self.tracer)
        self.feedback_agent = FeedbackAgent(self.llm, self.tracer)
        
        self.graph = self._build_graph()
        self.results = []
        self.enable_tracing = enable_tracing
        
    def load_dataset(self, dataset_path: str, limit: int = 50) -> List[Dict]:
        """Load problems from JSONL dataset file"""
        try:
            problems = []
            with open(dataset_path, 'r', encoding='utf-8') as f:
                for i, line in enumerate(f):
                    if i >= limit:
                        break
                    try:
                        problem_data = json.loads(line.strip())
                        if problem_data.get("question"):
                            problems.append(problem_data)
                    except json.JSONDecodeError as e:
                        print(f"⚠️ Skipping invalid JSON on line {i+1}: {e}")
                        continue
            
            print(f"Loaded {len(problems)} problems from JSONL dataset")
            return problems
            
        except FileNotFoundError:
            error_msg = f"Dataset file not found: {dataset_path}"
            print(f"ERROR {error_msg}")
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, "evaluator", {"error": error_msg})
            return []
        except Exception as e:
            error_msg = f"Error loading dataset: {e}"
            print(f"ERROR {error_msg}")
            return []
    
    def _build_graph(self):
        """Build the advanced multi-agent workflow"""
        workflow = StateGraph(AdvancedMathProblemState)
        
        workflow.add_node("initial_orchestration", self._initial_orchestration_node)
        workflow.add_node("conceptual_analysis", self._conceptual_analysis_node)
        workflow.add_node("methodical_solving", self._methodical_solving_node)
        workflow.add_node("validation_checking", self._validation_checking_node)
        workflow.add_node("solution_synthesis", self._solution_synthesis_node)
        workflow.add_node("answer_extraction", self._answer_extraction_node)
        workflow.add_node("feedback_evaluation", self._feedback_evaluation_node)
        
        workflow.set_entry_point("initial_orchestration")
        workflow.add_edge("initial_orchestration", "conceptual_analysis")
        workflow.add_edge("conceptual_analysis", "methodical_solving")
        workflow.add_edge("methodical_solving", "validation_checking")
        workflow.add_edge("validation_checking", "solution_synthesis")
        workflow.add_edge("solution_synthesis", "answer_extraction")
        workflow.add_edge("answer_extraction", "feedback_evaluation")
        workflow.add_conditional_edges(
            "feedback_evaluation",
            self._should_continue,
            {
                "revise": "initial_orchestration",
                "end": END
            }
        )
        
        return workflow.compile()
    
    def _initial_orchestration_node(self, state: AdvancedMathProblemState) -> AdvancedMathProblemState:
        return self.orchestrator.provide_guidance(state)
    
    def _conceptual_analysis_node(self, state: AdvancedMathProblemState) -> AdvancedMathProblemState:
        return self.analyzer.analyze(state)
    
    def _methodical_solving_node(self, state: AdvancedMathProblemState) -> AdvancedMathProblemState:
        return self.solver.solve(state)
    
    def _validation_checking_node(self, state: AdvancedMathProblemState) -> AdvancedMathProblemState:
        return self.validator.validate(state)
    
    def _solution_synthesis_node(self, state: AdvancedMathProblemState) -> AdvancedMathProblemState:
        return self.orchestrator.synthesize_solution(state)
    
    def _answer_extraction_node(self, state: AdvancedMathProblemState) -> AdvancedMathProblemState:
        return self.orchestrator.extract_final_answer(state)
    
    def _feedback_evaluation_node(self, state: AdvancedMathProblemState) -> AdvancedMathProblemState:
        return self.feedback_agent.provide_feedback(state)
    
    def _should_continue(self, state: AdvancedMathProblemState) -> str:
        """Determine if we need to revise or are done with recursion control"""
        # Check recursion limit first
        if state.get("iteration_count", 0) >= state.get("max_iterations", self.max_iterations):
            decision = "end"
        else:
            decision = "revise" if state.get("needs_revision", False) else "end"
        
        if self.tracer:
            self.tracer.log_agent_step(
                state.get("problem_id", "unknown"),
                state.get("iteration_count", 0),
                "workflow",
                "decision",
                f"Iteration {state.get('iteration_count', 0)}, needs_revision: {state.get('needs_revision', False)}",
                f"Decision: {decision}",
                state.get("confidence", 0)
            )
        
        return decision
    
    def solve_single_problem(self, problem: str, problem_id: str = None) -> Dict[str, Any]:
        """Solve a single mathematical problem using the advanced multi-agent system"""
        
        if not problem_id:
            problem_id = f"prob_{int(time.time())}"
        
        initial_state = AdvancedMathProblemState(
            problem=problem,
            orchestrator_guidance="",
            conceptual_analysis="",
            methodical_solution="",
            validation_report="",
            synthesized_solution="",
            extracted_answer="",
            feedback_report="",
            confidence=0.0,
            needs_revision=False,
            iteration_count=0,
            max_iterations=self.max_iterations,
            current_agent="",
            problem_id=problem_id,
            last_orchestrator_task=None
        )
        
        try:
            start_time = time.time()
            result = self.graph.invoke(initial_state)
            end_time = time.time()
            
            # Create final result dictionary
            final_result = {
                "problem_id": problem_id,
                "predicted_answer": result.get("extracted_answer", "No answer"),
                "confidence": result.get("confidence", 0),
                "time_taken": end_time - start_time,
                "iterations": result.get("iteration_count", 0),
                "agents_used": ["orchestrator", "conceptual_analyzer", "methodical_solver", "validation_checker", "feedback_agent"]
            }
            
            # Save traces
            if self.tracer:
                self.tracer.save_problem_trace(problem_id, final_result)
            
            return final_result
            
        except Exception as e:
            error_result = {
                "problem_id": problem_id,
                "predicted_answer": f"ERROR: {str(e)}",
                "confidence": 0.0,
                "time_taken": 0.0,
                "iterations": 0,
                "error": str(e)
            }
            if self.tracer:
                self.tracer.save_problem_trace(problem_id, error_result)
            return error_result
    
    def normalize_answer(self, answer: str) -> str:
        """Normalize answers for comparison"""
        if not answer or answer == "ERROR":
            return ""
    
        answer = str(answer).strip()
        
        answer = re.sub(r'\$+', '', answer)
        answer = re.sub(r'\s+', ' ', answer).strip()
        
        return answer.lower()
    
    def evaluate_dataset(self, dataset_path: str, limit: int = 5) -> Dict[str, Any]:
        """Evaluate the advanced multi-agent system on the olympiad dataset"""
        
        problems = self.load_dataset(dataset_path, limit)
        if not problems:
            return {"error": "Could not load dataset"}
        
        correct = 0
        total = len(problems)
        detailed_results = []
        
        print(f" Starting evaluation with Advanced Multi-Agent System")
        print(f"Agents: Orchestrator + ConceptualAnalyzer + MethodicalSolver + ValidationChecker + FeedbackAgent")
        if self.tracer:
            print(f" Advanced Multi-Agent trace logs directory: {self.tracer.session_dir}")
        print("=" * 80)
        
        for i, problem_data in enumerate(problems, 1):
            problem_text = problem_data.get("question", "")
            fa = problem_data.get("final_answer", "")
            if isinstance(fa, list):
                expected_answer = fa[0] if fa else ""
            elif isinstance(fa, str):
                expected_answer = fa
            else:
                expected_answer = ""
            
            problem_id = str(problem_data.get("id", i))
            subfield = problem_data.get("subfield", "Unknown")
            
            print(f"\n Problem {i}/{total} (ID: {problem_id}) - {subfield}")
            print(f"Expected: {expected_answer}")
            
            start_time = time.time()
            result = self.solve_single_problem(problem_text, problem_id)
            solve_time = time.time() - start_time
            
            predicted_answer = result.get("extracted_answer", "")
            confidence = result.get("confidence", 0)
            iterations = result.get("iteration_count", 0)
            
            # Normalize and compare answers
            norm_predicted = self.normalize_answer(predicted_answer)
            norm_expected = self.normalize_answer(expected_answer)
            is_correct = norm_predicted == norm_expected if norm_expected else False
            
            if is_correct:
                correct += 1
                print(f"CORRECT - Predicted: {predicted_answer}")
            else:
                print(f"INCORRECT - Predicted: {predicted_answer}")
            
            print(f"⚡ Time: {solve_time:.1f}s |  Iterations: {iterations} |  Confidence: {confidence:.2f}")
            
            problem_result = {
                "problem_id": problem_id,
                "subfield": subfield,
                "expected_answer": expected_answer,
                "predicted_answer": predicted_answer,
                "is_correct": is_correct,
                "confidence": confidence,
                "solve_time": solve_time,
                "iterations": iterations,
                "synthesized_solution": result.get("synthesized_solution", ""),
                "feedback_report": result.get("feedback_report", "")
            }
            detailed_results.append(problem_result)
            self.results.append(problem_result)
        
        # Calculate final statistics
        accuracy = correct / total if total > 0 else 0
        avg_confidence = sum(r["confidence"] for r in detailed_results) / total
        avg_time = sum(r["solve_time"] for r in detailed_results) / total
        avg_iterations = sum(r["iterations"] for r in detailed_results) / total
        
        # Group by subfield
        subfield_stats = {}
        for result in detailed_results:
            subfield = result["subfield"]
            if subfield not in subfield_stats:
                subfield_stats[subfield] = {"correct": 0, "total": 0}
            subfield_stats[subfield]["total"] += 1
            if result["is_correct"]:
                subfield_stats[subfield]["correct"] += 1
        
        print(f"\n🎯 FINAL RESULTS - Advanced Multi-Agent System")
        print("=" * 80)
        print(f"Overall Accuracy: {correct}/{total} ({accuracy:.2%})")
        print(f"Average Confidence: {avg_confidence:.2f}")
        print(f"Average Solve Time: {avg_time:.1f}s")
        print(f"Average Iterations: {avg_iterations:.1f}")
        
        print(f"\n📊 Results by Subfield:")
        for subfield, stats in subfield_stats.items():
            acc = stats["correct"] / stats["total"] if stats["total"] > 0 else 0
            print(f"  {subfield}: {stats['correct']}/{stats['total']} ({acc:.2%})")
        
        final_results = {
            "system_type": "advanced_multi_agent",
            "accuracy": accuracy,
            "correct": correct,
            "total": total,
            "average_confidence": avg_confidence,
            "average_time": avg_time,
            "average_iterations": avg_iterations,
            "subfield_stats": subfield_stats,
            "detailed_results": detailed_results
        }
        
        if self.tracer:
            self.tracer.save_session_summary(final_results)
            print(f"\n Advanced Multi-Agent session traces saved to: {self.tracer.session_dir}")
        
        return final_results


def main():
    print("Starting Advanced Multi-Agent Olympiad Bench Evaluator...")
    API_KEY = os.getenv("OPENAI_API_KEY", "")  # Get API key from environment variable
    DATASET_PATH = "dataset/olympiadbench_50_seed42.jsonl"  # Path to your JSONL dataset file
    NUM_PROBLEMS = 5  # Evaluate on 10 problems
    ENABLE_TRACING = True  # Set to False to disable tracing
    
    print("🔧 Initializing Advanced Multi-Agent System...")
    print("🤖 Agents: Orchestrator + ConceptualAnalyzer + MethodicalSolver + ValidationChecker + FeedbackAgent")
    
    evaluator = AdvancedOlympiadBenchEvaluator(
        api_key=API_KEY,
        enable_tracing=ENABLE_TRACING
    )
    
    # Run evaluation
    print("🎯 Starting evaluation...")
    results = evaluator.evaluate_dataset(
        dataset_path=DATASET_PATH,
        limit=NUM_PROBLEMS
    )
    
    if "error" in results:
        print(f"❌ Evaluation failed: {results['error']}")
        return
    
    # Print summary
    print("\n🎉 Evaluation completed successfully!")
    print(f"Final accuracy: {results['accuracy']:.2%}")
    print(f"System type: {results['system_type']}")

if __name__ == "__main__":
    main()