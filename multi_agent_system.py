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
from dataclasses import dataclass, asdict
from enum import Enum

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class TraceEventType(Enum):
    AGENT_START = "agent_start"
    AGENT_END = "agent_end"
    LLM_CALL = "llm_call"
    LLM_RESPONSE = "llm_response"
    STATE_UPDATE = "state_update"
    DECISION = "decision"
    ERROR = "error"
    ITERATION = "iteration"
    PROBLEM_START = "problem_start"
    PROBLEM_END = "problem_end"

@dataclass
class TraceEvent:
    """Represents a single trace event in the execution"""
    timestamp: float
    event_type: TraceEventType
    agent_name: str
    data: Dict[str, Any]
    problem_id: Optional[str] = None
    iteration: Optional[int] = None
    
    def to_dict(self):
        return {
            "timestamp": self.timestamp,
            "event_type": self.event_type.value,
            "agent_name": self.agent_name,
            "data": self.data,
            "problem_id": self.problem_id,
            "iteration": self.iteration
        }

class ExecutionTracer:
    """Handles tracing and logging of execution events"""
    
    def __init__(self, output_dir: str = "trace_logs"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.events: List[TraceEvent] = []
        self.current_problem_id: Optional[str] = None
        self.current_iteration: int = 0
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        self.session_dir = self.output_dir / self.session_id
        self.session_dir.mkdir(exist_ok=True)
        
        self.setup_file_logger()
    
    def setup_file_logger(self):
        """Setup a dedicated file logger for this session"""
        log_file = self.session_dir / "execution.log"
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG)
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(formatter)
        
        self.logger = logging.getLogger(f"tracer_{self.session_id}")
        self.logger.addHandler(file_handler)
        self.logger.setLevel(logging.DEBUG)
    
    def trace(self, event_type: TraceEventType, agent_name: str, data: Dict[str, Any]):
        """Record a trace event"""
        event = TraceEvent(
            timestamp=time.time(),
            event_type=event_type,
            agent_name=agent_name,
            data=data,
            problem_id=self.current_problem_id,
            iteration=self.current_iteration
        )
        self.events.append(event)
        
        self.logger.info(f"[{event_type.value}] {agent_name}: {json.dumps(data, indent=2)}")
        
        if event_type == TraceEventType.ERROR:
            logging.error(f"Error in {agent_name}: {data.get('error', 'Unknown error')}")
    
    def set_problem_context(self, problem_id: str, iteration: int = 0):
        self.current_problem_id = problem_id
        self.current_iteration = iteration
    
    def save_problem_trace(self, problem_id: str, result: Dict[str, Any]):
        problem_dir = self.session_dir / f"problem_{problem_id}"
        problem_dir.mkdir(exist_ok=True)
        
        problem_events = [e for e in self.events if e.problem_id == problem_id]
        
        trace_file = problem_dir / "trace.json"
        with open(trace_file, 'w') as f:
            json.dump([e.to_dict() for e in problem_events], f, indent=2)
        
        summary_file = problem_dir / "summary.json"
        with open(summary_file, 'w') as f:
            json.dump(result, f, indent=2)
        
        self._create_readable_trace(problem_dir, problem_events, result)
    
    def _create_readable_trace(self, problem_dir: Path, events: List[TraceEvent], result: Dict[str, Any]):
        trace_file = problem_dir / "trace_readable.md"
        
        with open(trace_file, 'w') as f:
            f.write(f"# Problem Trace: {self.current_problem_id}\n\n")
            f.write(f"**Result**: {'CORRECT' if result.get('is_correct') else ' INCORRECT'}\n")
            f.write(f"**Expected**: {result.get('expected_answer', 'N/A')}\n")
            f.write(f"**Predicted**: {result.get('predicted_answer', 'N/A')}\n")
            f.write(f"**Confidence**: {result.get('confidence', 0):.2f}\n")
            f.write(f"**Iterations**: {result.get('iterations', 0)}\n\n")
            
            f.write("## Execution Timeline\n\n")
            
            current_iteration = -1
            for event in events:
                if event.iteration != current_iteration:
                    current_iteration = event.iteration
                    f.write(f"\n### Iteration {current_iteration}\n\n")
                
                timestamp = datetime.fromtimestamp(event.timestamp).strftime("%H:%M:%S.%f")[:-3]
                f.write(f"**[{timestamp}] {event.event_type.value} - {event.agent_name}**\n")
                
                if event.event_type == TraceEventType.LLM_CALL:
                    f.write(f"- Prompt: {event.data.get('prompt_preview', '')[:200]}...\n")
                elif event.event_type == TraceEventType.LLM_RESPONSE:
                    f.write(f"- Response preview: {event.data.get('response_preview', '')[:300]}...\n")
                elif event.event_type == TraceEventType.DECISION:
                    f.write(f"- Decision: {event.data.get('decision', '')}\n")
                    f.write(f"- Reason: {event.data.get('reason', '')}\n")
                elif event.event_type == TraceEventType.ERROR:
                    f.write(f"- ⚠️ Error: {event.data.get('error', '')}\n")
                
                f.write("\n")
    
    def save_session_summary(self, results: Dict[str, Any]):
        """Save overall session summary"""
        summary_file = self.session_dir / "session_summary.json"
        with open(summary_file, 'w') as f:
            json.dump({
                "session_id": self.session_id,
                "timestamp": datetime.now().isoformat(),
                "results": results,
                "total_events": len(self.events)
            }, f, indent=2)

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
        self.graph = self._build_graph()
        self.results = []
        self.enable_tracing = enable_tracing
        
        if self.enable_tracing:
            self.tracer = ExecutionTracer(output_dir="traces_multi_agent_system")
            print(f"racing enabled. Logs will be saved to: {self.tracer.session_dir}")
        else:
            self.tracer = None
        
    def load_dataset(self, dataset_path: str, limit: int = 50) -> List[Dict]:
        """Load problems from JSONL dataset file"""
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
        """Build the 3-agent workflow: Solver -> Verifier -> Extractor"""
        workflow = StateGraph(MathProblemState)
        
        workflow.add_node("problem_solver", self._problem_solver)
        workflow.add_node("solution_verifier", self._solution_verifier) 
        workflow.add_node("answer_extractor", self._answer_extractor)
        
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
    
    def _problem_solver(self, state: MathProblemState) -> MathProblemState:
        """Agent 1: Solves the mathematical problem step by step"""
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.AGENT_START,
                "problem_solver",
                {
                    "iteration": state.get("iteration_count", 0),
                    "needs_revision": state.get("needs_revision", False)
                }
            )
        
        solver_prompt = ChatPromptTemplate.from_messages([
            ("system", """You are an expert olympiad mathematics problem solver. Your job is to:

1. Carefully analyze the given problem
2. Identify the key mathematical concepts and techniques needed
3. Solve the problem step by step with full mathematical rigor
4. Show ALL work clearly with proper notation
5. Explain your reasoning at each step
6. Work towards a specific final answer

Focus on:
- Clear mathematical reasoning
- Proper use of olympiad-level techniques
- Complete solutions with all necessary steps
- Rigorous proofs when needed

Do NOT state a final answer - just provide the complete solution process."""),
            
            ("human", """Problem: {problem}

{revision_context}

Solve this problem step by step with complete mathematical rigor.""")
        ])
        
        revision_context = ""
        if state.get("needs_revision") and state.get("verification"):
            revision_context = f"\nREVISION NEEDED - Address these issues from verification:\n{state['verification']}\n"
        
        messages = solver_prompt.format_messages(
            problem=state["problem"],
            revision_context=revision_context
        )
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.LLM_CALL,
                "problem_solver",
                {
                    "prompt_preview": state["problem"][:200],
                    "has_revision_context": bool(revision_context)
                }
            )
        
        try:
            response = self.llm.invoke(messages)
            solution = response.content
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_RESPONSE,
                    "problem_solver",
                    {
                        "response_preview": solution[:300],
                        "response_length": len(solution)
                    }
                )
        except Exception as e:
            error_msg = f"Error in problem solver: {str(e)}"
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, "problem_solver", {"error": error_msg})
            solution = f"ERROR: {error_msg}"
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.AGENT_END,
                "problem_solver",
                {"success": "ERROR" not in solution}
            )
        
        return {
            **state,
            "solution": solution,
            "current_agent": "problem_solver",
            "needs_revision": False
        }
    
    def _solution_verifier(self, state: MathProblemState) -> MathProblemState:
        """Agent 2: Verifies the solution for correctness and completeness"""
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.AGENT_START,
                "solution_verifier",
                {"iteration": state.get("iteration_count", 0)}
            )
        
        verifier_prompt = ChatPromptTemplate.from_messages([
            ("system", """You are an olympiad mathematics solution verifier. Your job is to:

1. Carefully check the provided solution for:
   - Mathematical correctness and logical consistency
   - Completeness of the reasoning
   - Proper handling of all problem constraints
   - Appropriate use of mathematical techniques

2. Identify any issues:
   - Calculation errors
   - Logical gaps or jumps
   - Missing steps or incomplete reasoning
   - Incorrect approaches or methods

3. Provide feedback:
   - If the solution is correct and complete: state "VERIFICATION: CORRECT"
   - If there are issues: state "VERIFICATION: NEEDS_REVISION" and explain what needs to be fixed

Be thorough and critical. The solution must be mathematically rigorous for olympiad standards."""),
            
            ("human", """Problem: {problem}

Solution to verify: {solution}

Verify this solution thoroughly and provide your assessment.""")
        ])
        
        messages = verifier_prompt.format_messages(
            problem=state["problem"],
            solution=state["solution"]
        )
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.LLM_CALL,
                "solution_verifier",
                {"solution_length": len(state["solution"])}
            )
        
        try:
            response = self.llm.invoke(messages)
            verification = response.content
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_RESPONSE,
                    "solution_verifier",
                    {
                        "response_preview": verification[:300],
                        "is_correct": "CORRECT" in verification,
                        "needs_revision": "NEEDS_REVISION" in verification
                    }
                )
        except Exception as e:
            error_msg = f"Error in verifier: {str(e)}"
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, "solution_verifier", {"error": error_msg})
            verification = f"ERROR: {error_msg}"
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.AGENT_END,
                "solution_verifier",
                {"verification_result": "CORRECT" if "CORRECT" in verification else "NEEDS_REVISION"}
            )
        
        return {
            **state,
            "verification": verification,
            "current_agent": "solution_verifier"
        }
    
    def _answer_extractor(self, state: MathProblemState) -> MathProblemState:
        """Agent 3: Extracts the final answer from the verified solution"""
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.AGENT_START,
                "answer_extractor",
                {"iteration": state.get("iteration_count", 0)}
            )
        
        extractor_prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a mathematical answer extractor. Your job is to:

1. Read the problem and solution carefully
2. Identify exactly what the problem is asking for
3. Extract the specific final answer from the solution
4. Present the answer in the cleanest possible form

Your response should be ONLY the final answer, nothing else.

Examples:
- If the problem asks for a number: respond with just "2" or "42" 
- If asking for an expression: respond with "2n" or "n+1"
- If asking for coordinates: respond with "(3,2)" or "(0,-1)"
- If asking for multiple solutions: respond with "(6,3),(9,5)"

Do not include any explanation, just the pure answer."""),
            
            ("human", """Problem: {problem}

Solution: {solution}

Verification: {verification}

Extract the final answer (respond with ONLY the answer, no explanation):""")
        ])
        
        messages = extractor_prompt.format_messages(
            problem=state["problem"],
            solution=state["solution"],
            verification=state["verification"]
        )
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.LLM_CALL,
                "answer_extractor",
                {"verification_status": "CORRECT" if "CORRECT" in state["verification"] else "NEEDS_REVISION"}
            )
        
        try:
            response = self.llm.invoke(messages)
            extracted_answer = response.content.strip()
            
            if self.tracer:
                self.tracer.trace(
                    TraceEventType.LLM_RESPONSE,
                    "answer_extractor",
                    {"extracted_answer": extracted_answer}
                )
        except Exception as e:
            error_msg = f"Error in extractor: {str(e)}"
            if self.tracer:
                self.tracer.trace(TraceEventType.ERROR, "answer_extractor", {"error": error_msg})
            extracted_answer = "ERROR"
        
        # Check if verification said we need revision
        needs_revision = "NEEDS_REVISION" in state["verification"] and state.get("iteration_count", 0) < 3
        confidence = 0.9 if "CORRECT" in state["verification"] else 0.4
        
        if self.tracer:
            self.tracer.trace(
                TraceEventType.DECISION,
                "answer_extractor",
                {
                    "needs_revision": needs_revision,
                    "confidence": confidence,
                    "reason": "Verification passed" if not needs_revision else "Verification failed, revision needed"
                }
            )
            
            self.tracer.trace(
                TraceEventType.AGENT_END,
                "answer_extractor",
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
            "current_agent": "answer_extractor",
            "iteration_count": state.get("iteration_count", 0) + 1
        }
    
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
            # Update tracer context for iterations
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
        
        # Convert to string and clean
        answer = str(answer).strip()
        
        # Remove LaTeX delimiters
        answer = re.sub(r'\$+', '', answer)
        
        # Remove extra spaces
        answer = re.sub(r'\s+', ' ', answer).strip()
        
        return answer.lower()
    
    def evaluate_dataset(self, dataset_path: str, limit: int = 50) -> Dict[str, Any]:
        """Evaluate the 3-agent system on the olympiad dataset"""
        
        problems = self.load_dataset(dataset_path, limit)
        if not problems:
            return {"error": "Could not load dataset"}
        
        correct = 0
        total = len(problems)
        detailed_results = []
        
        print(f"🚀 Starting evaluation with Problem Solver -> Verifier -> Extractor")
        if self.tracer:
            print(f"📝 Trace logs directory: {self.tracer.session_dir}")
        print("=" * 70)
        
        for i, problem_data in enumerate(problems, 1):
            problem_text = problem_data.get("question", "")
            expected_answer = problem_data.get("final_answer", [""])[0] if problem_data.get("final_answer") else ""
            problem_id = str(problem_data.get("id", i))
            subfield = problem_data.get("subfield", "Unknown")
            
            print(f"\n🔢 Problem {i}/{total} (ID: {problem_id}) - {subfield}")
            print("-" * 50)
            
            # Solve the problem
            start_time = time.time()
            result = self.solve_single_problem(problem_text, problem_id)
            solve_time = time.time() - start_time
            
            # Normalize answers for comparison
            predicted_answer = self.normalize_answer(result["final_answer"])
            expected_answer_norm = self.normalize_answer(expected_answer)
            
            # Check if correct
            is_correct = predicted_answer == expected_answer_norm
            if is_correct:
                correct += 1
                status = " CORRECT"
            else:
                status = " INCORRECT"
            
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
        
        print(f"\n🎯 FINAL RESULTS")
        print("=" * 70)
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
            print(f"\n📁 Detailed traces saved to: {self.tracer.session_dir}")
            print(f"   - View individual problem traces in problem_* subdirectories")
            print(f"   - Check trace_readable.md files for human-friendly debugging")
        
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
    
    results = evaluator.evaluate_dataset(
        dataset_path=DATASET_PATH,
        limit=NUM_PROBLEMS
    )
    
    if "error" in results:
        print(f"Evaluation failed: {results['error']}")
        return
    
    print("\n Evaluation completed successfully!")
    print(f"Final accuracy: {results['accuracy']:.2%}")
if __name__ == "__main__":
    main()