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

from execution_tracer import ExecutionTracer, TraceEventType, TraceEvent
from agents import ProblemSolver, SolutionVerifier, AnswerExtractor

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)


class MathProblemState(TypedDict):
    problem: str
    solution: str
    verification: str
    extracted_answer: str
    confidence: float
    needs_revision: bool
    iteration_count: int
    current_agent: str
    problem_id: Optional[str]

class OlympiadBenchEvaluator:
    def __init__(self, api_key: str, enable_tracing: bool = True):
        self.llm = ChatOpenAI(
            model="gpt-4o",
            temperature=0.1,
            api_key=api_key
        )
        
        if enable_tracing:
            self.tracer = ExecutionTracer(output_dir="traces_different_prompts")
            print(f"📝 Tracing enabled. Logs will be saved to: {self.tracer.session_dir}")
        else:
            self.tracer = None
        
        self.problem_solver = ProblemSolver(self.llm, self.tracer)
        self.solution_verifier = SolutionVerifier(self.llm, self.tracer)
        self.answer_extractor = AnswerExtractor(self.llm, self.tracer)
        
        self.graph = self._build_graph()
        self.results = []
        self.enable_tracing = enable_tracing
        
    def load_dataset(self, dataset_path: str, limit: int = 50) -> List[Dict]:
        try:
            problems = []
            with open(dataset_path, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f, 1):
                    if len(problems) >= limit:
                        break
                    
                    line = line.strip()
                    if not line:  # Skip empty lines
                        continue
                    
                    try:
                        problem_data = json.loads(line)
                        problems.append(problem_data)
                    except json.JSONDecodeError as e:
                        print(f"⚠️ Skipping invalid JSON on line {line_num}: {e}")
                        if self.tracer:
                            self.tracer.trace(
                                TraceEventType.ERROR,
                                "dataset_loader",
                                {"error": str(e), "line": line_num}
                            )
                        continue
            
            print(f"Loaded {len(problems)} problems from JSONL dataset")
            return problems
            
        except FileNotFoundError:
            error_msg = f"Dataset file not found: {dataset_path}"
            print(f"ERROR {error_msg}")
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, "dataset_loader", {"error": error_msg})
            return []
        except Exception as e:
            error_msg = f"Error loading dataset: {e}"
            print(f"ERROR {error_msg}")
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, "dataset_loader", {"error": str(e)})
            return []
    
    def _build_graph(self):
        workflow = StateGraph(MathProblemState)
        
        workflow.add_node("problem_solver", self.problem_solver.solve)
        workflow.add_node("solution_verifier", self.solution_verifier.verify) 
        workflow.add_node("answer_extractor", self.answer_extractor.extract)
        
        workflow.set_entry_point("problem_solver")
        workflow.add_edge("problem_solver", "solution_verifier")
        workflow.add_edge("solution_verifier", "answer_extractor")
        workflow.add_conditional_edges(
            "answer_extractor",
            self._should_continue,
            {
                "revise": "problem_solver",
                "end": END
            }
        )
        
        return workflow.compile()
    
    def _should_continue(self, state: MathProblemState) -> str:
        """Determine if we need to revise or are done"""
        decision = "revise" if state.get("needs_revision", False) else "end"
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.DECISION,
                "workflow_controller",
                {
                    "decision": decision,
                    "iteration": state.get("iteration_count", 0),
                    "reason": f"Needs revision: {state.get('needs_revision', False)}"
                }
            )
        
        return decision
    
    def solve_single_problem(self, problem: str, problem_id: str = None) -> Dict[str, Any]:
        """Solve a single mathematical problem using the 3-agent system"""
        
        if self.tracer and problem_id:
            self.tracer.set_problem_context(problem_id, 0)
            self.tracer.trace(
                TraceEventType.PROBLEM_START,
                "evaluator",
                {"problem_id": problem_id, "problem_preview": problem[:200]}
            )
        
        initial_state = MathProblemState(
            problem=problem,
            solution="",
            verification="",
            extracted_answer="",
            confidence=0.0,
            needs_revision=False,
            iteration_count=0,
            current_agent="",
            problem_id=problem_id
        )
        
        try:
            def update_tracer_iteration(state):
                if self.tracer:
                    self.tracer.set_problem_context(problem_id, state.get("iteration_count", 0))
                return state
            
            result = self.graph.invoke(initial_state)
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.PROBLEM_END,
                    "evaluator",
                    {
                        "problem_id": problem_id,
                        "success": True,
                        "final_answer": result["extracted_answer"],
                        "iterations": result["iteration_count"]
                    }
                )
            
            return {
                "solution": result["solution"],
                "verification": result["verification"],
                "final_answer": result["extracted_answer"],
                "confidence": result["confidence"],
                "iterations": result["iteration_count"],
                "success": True
            }
        except Exception as e:
            error_msg = str(e)
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.ERROR,
                    "evaluator",
                    {"problem_id": problem_id, "error": error_msg}
                )
                self.tracer.trace(
                    TraceEventType.PROBLEM_END,
                    "evaluator",
                    {"problem_id": problem_id, "success": False, "error": error_msg}
                )
            
            return {
                "solution": "",
                "verification": f"Error: {error_msg}",
                "final_answer": "ERROR",
                "confidence": 0.0,
                "iterations": 0,
                "success": False
            }
    
    def normalize_answer(self, answer: str) -> str:
        """Normalize answers for comparison"""
        if not answer or answer == "ERROR":
            return "ERROR"
        
        answer = str(answer).strip()
        
        answer = re.sub(r'\$+', '', answer)
    
        answer = re.sub(r'\s+', ' ', answer).strip()
        
        return answer.lower()
    
    def evaluate_dataset(self, dataset_path: str, limit: int = 10) -> Dict[str, Any]:
        """Evaluate the 3-agent system on the olympiad dataset"""
        
        problems = self.load_dataset(dataset_path, limit)
        if not problems:
            return {"error": "Could not load dataset"}
        
        correct = 0
        total = len(problems)
        detailed_results = []
        
        print(f"Starting evaluation with Problem Solver -> Verifier -> Extractor")
        if self.tracer:
            print(f"📝 Trace logs directory: {self.tracer.session_dir}")
        print("=" * 70)
        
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
            
            print(f"\n🔢 Problem {i}/{total} (ID: {problem_id}) - {subfield}")
            print("-" * 50)
            
            start_time = time.time()
            result = self.solve_single_problem(problem_text, problem_id)
            solve_time = time.time() - start_time
        
            predicted_answer = self.normalize_answer(result["final_answer"])
            expected_answer_norm = self.normalize_answer(expected_answer)
            
            is_correct = predicted_answer == expected_answer_norm
            if is_correct:
                correct += 1
                status = " CORRECT"
            else:
                status = "INCORRECT"
            
            print(f"Expected: {expected_answer}")
            print(f"Predicted: {result['final_answer']}")
            print(f"Confidence: {result['confidence']:.2f}")
            print(f"Time: {solve_time:.1f}s")
            print(f"Iterations: {result['iterations']}")
            print(f"Status: {status}")
            
            problem_result = {
                "problem_id": problem_id,
                "subfield": subfield,
                "expected_answer": expected_answer,
                "predicted_answer": result["final_answer"],
                "normalized_predicted": predicted_answer,
                "normalized_expected": expected_answer_norm,
                "is_correct": is_correct,
                "confidence": result["confidence"],
                "solve_time": solve_time,
                "iterations": result["iterations"],
                "verification": result["verification"][:200] if len(result["verification"]) > 200 else result["verification"]
            }
            detailed_results.append(problem_result)
            
            if self.tracer:
                self.tracer.save_problem_trace(problem_id, problem_result)
        
        accuracy = correct / total if total > 0 else 0
        avg_confidence = sum(r["confidence"] for r in detailed_results) / total
        avg_time = sum(r["solve_time"] for r in detailed_results) / total
        avg_iterations = sum(r["iterations"] for r in detailed_results) / total

        subfield_stats = {}
        for result in detailed_results:
            subfield = result["subfield"]
            if subfield not in subfield_stats:
                subfield_stats[subfield] = {"correct": 0, "total": 0}
            subfield_stats[subfield]["total"] += 1
            if result["is_correct"]:
                subfield_stats[subfield]["correct"] += 1
        
        print(f"\n FINAL RESULTS")
        print(f"Overall Accuracy: {correct}/{total} ({accuracy:.2%})")
        print(f"Average Confidence: {avg_confidence:.2f}")
        print(f"Average Solve Time: {avg_time:.1f}s")
        print(f"Average Iterations: {avg_iterations:.1f}")
        
        print(f"\n📊 Results by Subfield:")
        for subfield, stats in subfield_stats.items():
            acc = stats["correct"] / stats["total"]
            print(f"  {subfield}: {stats['correct']}/{stats['total']} ({acc:.2%})")
        
        final_results = {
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
            print(f"\n  traces saved to: {self.tracer.session_dir}")
        
        return final_results

def main():
    print("Starting Olympiad Bench Evaluator...")
    API_KEY = os.getenv("OPENAI_API_KEY", "")  # Get API key from environment variable
    DATASET_PATH = "dataset/olympiadbench_50_seed42.jsonl"  
    NUM_PROBLEMS = 10
    ENABLE_TRACING = True  
    print("🔧 Initializing Olympiad Bench Evaluator...")
    evaluator = OlympiadBenchEvaluator(
        api_key=API_KEY,
        enable_tracing=ENABLE_TRACING
    )
    
    print("Starting evaluation...")
    results = evaluator.evaluate_dataset(
        dataset_path=DATASET_PATH,
        limit=NUM_PROBLEMS
    )
    
    if "error" in results:
        print(f" Evaluation failed: {results['error']}")
        return
    
    print("\n🎉 Evaluation completed successfully!")
    print(f"Final accuracy: {results['accuracy']:.2%}")
if __name__ == "__main__":
    main()