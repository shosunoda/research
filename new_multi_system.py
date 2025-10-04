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

class SimpleTraceEntry:
    """Simple trace entry capturing agent interactions"""
    def __init__(self, problem_id: str, iteration: int, agent_name: str, 
                 agent_input: str, agent_output: str, next_agent: str, metadata: Dict = None):
        self.problem_id = problem_id
        self.iteration = iteration
        self.agent_name = agent_name
        self.agent_input = agent_input
        self.agent_output = agent_output
        self.next_agent = next_agent
        self.timestamp = time.time()
        self.metadata = metadata or {}
    
    def to_dict(self):
        return {
            "problem_id": self.problem_id,
            "iteration": self.iteration,
            "timestamp": self.timestamp,
            "agent_name": self.agent_name,
            "agent_input": self.agent_input,
            "agent_output": self.agent_output,
            "next_agent": self.next_agent,
            "metadata": self.metadata
        }

class SimpleTracer:
    """Simple tracer focusing on agent context passing"""
    def __init__(self, output_dir: str = "traces_new_multi_system"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.traces = []
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.session_dir = self.output_dir / self.session_id
        self.session_dir.mkdir(exist_ok=True)
        print(f"Tracing session: {self.session_id}")
    
    def log_agent_interaction(self, problem_id: str, iteration: int, agent_name: str,
                            agent_input: str, agent_output: str, next_agent: str, metadata: Dict = None):
        """Log a single agent interaction with full context"""
        trace_entry = SimpleTraceEntry(
            problem_id, iteration, agent_name, agent_input, agent_output, next_agent, metadata
        )
        self.traces.append(trace_entry)
    
    def save_problem_trace(self, problem_id: str, result: Dict[str, Any]):
        """Save trace for a specific problem"""
        problem_traces = [t for t in self.traces if t.problem_id == problem_id]
        
        trace_data = {
            "problem_id": problem_id,
            "result": result,
            "agent_interactions": [t.to_dict() for t in problem_traces]
        }
        
        trace_file = self.session_dir / f"problem_{problem_id}_trace.json"
        with open(trace_file, 'w') as f:
            json.dump(trace_data, f, indent=2)
        
        self._save_readable_trace(problem_id, problem_traces, result)
    
    def _save_readable_trace(self, problem_id: str, traces: List[SimpleTraceEntry], result: Dict[str, Any]):
        """Save human-readable trace"""
        readable_file = self.session_dir / f"problem_{problem_id}_readable.md"
        
        with open(readable_file, 'w') as f:
            f.write(f"# Problem {problem_id} Trace\n\n")
            f.write(f"**Result**: {'✅ CORRECT' if result.get('is_correct') else '❌ INCORRECT'}\n")
            f.write(f"**Expected**: {result.get('expected_answer')}\n")
            f.write(f"**Predicted**: {result.get('predicted_answer')}\n\n")
            
            current_iteration = -1
            for trace in traces:
                if trace.iteration != current_iteration:
                    current_iteration = trace.iteration
                    f.write(f"## Iteration {current_iteration}\n\n")
                
                f.write(f"### {trace.agent_name}\n")
                f.write(f"**Input Received:**\n```\n{trace.agent_input[:500]}...\n```\n\n")
                f.write(f"**Output Produced:**\n```\n{trace.agent_output[:500]}...\n```\n\n")
                f.write(f"**Next Agent:** {trace.next_agent}\n")
                if trace.metadata:
                    f.write(f"**Metadata:** {json.dumps(trace.metadata, indent=2)}\n")
                f.write("\n---\n\n")
    
    def save_all_traces(self):
        """Save all traces to JSONL"""
        jsonl_file = self.session_dir / "all_traces.jsonl"
        with open(jsonl_file, 'w') as f:
            for trace in self.traces:
                f.write(json.dumps(trace.to_dict()) + "\n")

class MathProblemState(TypedDict):
    problem: str
    problem_id: str
    solution: str
    verification: str
    extracted_answer: str
    confidence: float
    needs_revision: bool
    iteration_count: int
    current_agent: str

class TracedOlympiadEvaluator:
    def __init__(self, api_key: str):
        self.llm = ChatOpenAI(model="gpt-4o", temperature=0.1, api_key=api_key)
        self.graph = self._build_graph()
        self.tracer = SimpleTracer()
        
    def load_dataset(self, dataset_path: str, limit: int = 50) -> List[Dict]:
        """Load problems from JSONL dataset file"""
        try:
            problems = []
            with open(dataset_path, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f, 1):
                    if len(problems) >= limit:
                        break
                    
                    line = line.strip()
                    if not line:
                        continue
                    
                    try:
                        problem_data = json.loads(line)
                        problems.append(problem_data)
                    except json.JSONDecodeError as e:
                        print(f"Skipping invalid JSON on line {line_num}: {e}")
                        continue
            
            print(f"Loaded {len(problems)} problems from dataset")
            return problems
            
        except FileNotFoundError:
            print(f"Dataset file not found: {dataset_path}")
            return []
        except Exception as e:
            print(f"Error loading dataset: {e}")
            return []
    
    def _build_graph(self):
        """Build the 3-agent workflow"""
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
            {"revise": "problem_solver", "end": END}
        )
        
        return workflow.compile()
    
    def _problem_solver(self, state: MathProblemState) -> MathProblemState:
        """Agent 1: Problem Solver"""
        agent_name = "problem_solver"
        iteration = state.get("iteration_count", 0)
        problem_id = state.get("problem_id", "unknown")
        
        revision_context = ""
        if state.get("needs_revision") and state.get("verification"):
            revision_context = f"\nREVISION NEEDED:\n{state['verification']}"
        
        agent_input = f"PROBLEM: {state['problem']}{revision_context}"
        
        solver_prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a mathematical problem solver. Solve the problem step by step with complete mathematical rigor. 
Show all work clearly. Do NOT state a final answer - just provide the complete solution process."""),
            ("human", "{input}")
        ])
        
        try:
            response = self.llm.invoke(solver_prompt.format_messages(input=agent_input))
            agent_output = response.content
            next_agent = "solution_verifier"
            
            metadata = {
                "success": True,
                "response_length": len(agent_output),
                "is_revision": bool(state.get("needs_revision"))
            }
            
        except Exception as e:
            agent_output = f"ERROR: {str(e)}"
            next_agent = "solution_verifier"
            metadata = {"success": False, "error": str(e)}
        
        self.tracer.log_agent_interaction(
            problem_id, iteration, agent_name, agent_input, agent_output, next_agent, metadata
        )
        
        return {
            **state,
            "solution": agent_output,
            "current_agent": agent_name,
            "needs_revision": False
        }
    
    def _solution_verifier(self, state: MathProblemState) -> MathProblemState:
        """Agent 2: Solution Verifier"""
        agent_name = "solution_verifier"
        iteration = state.get("iteration_count", 0)
        problem_id = state.get("problem_id", "unknown")
        
        agent_input = f"PROBLEM: {state['problem']}\n\nSOLUTION TO VERIFY: {state['solution']}"
        
        verifier_prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a solution verifier. Check the solution for mathematical correctness and completeness.
If correct: state "VERIFICATION: CORRECT"
If issues: state "VERIFICATION: NEEDS_REVISION" and explain what needs fixing."""),
            ("human", "{input}")
        ])
        
        try:
            response = self.llm.invoke(verifier_prompt.format_messages(input=agent_input))
            agent_output = response.content
            next_agent = "answer_extractor"
            
            is_correct = "CORRECT" in agent_output
            needs_revision = "NEEDS_REVISION" in agent_output
            
            metadata = {
                "success": True,
                "verification_result": "CORRECT" if is_correct else "NEEDS_REVISION",
                "response_length": len(agent_output)
            }
            
        except Exception as e:
            agent_output = f"ERROR: {str(e)}"
            next_agent = "answer_extractor"
            metadata = {"success": False, "error": str(e)}
        
        self.tracer.log_agent_interaction(
            problem_id, iteration, agent_name, agent_input, agent_output, next_agent, metadata
        )
        
        return {
            **state,
            "verification": agent_output,
            "current_agent": agent_name
        }
    
    def _answer_extractor(self, state: MathProblemState) -> MathProblemState:
        """Agent 3: Answer Extractor"""
        agent_name = "answer_extractor"
        iteration = state.get("iteration_count", 0)
        problem_id = state.get("problem_id", "unknown")
        
        agent_input = f"PROBLEM: {state['problem']}\n\nSOLUTION: {state['solution']}\n\nVERIFICATION: {state['verification']}"
        
        extractor_prompt = ChatPromptTemplate.from_messages([
            ("system", """You are an answer extractor. Extract the final answer from the solution.
Respond with ONLY the clean final answer, nothing else.
Examples: "2", "(3,2)", "1,2,5,8,9", "f(x)=x" """),
            ("human", "{input}")
        ])
        
        try:
            response = self.llm.invoke(extractor_prompt.format_messages(input=agent_input))
            agent_output = response.content.strip()
            
            needs_revision = "NEEDS_REVISION" in state["verification"] and iteration < 3
            next_agent = "problem_solver" if needs_revision else "END"
            confidence = 0.9 if "CORRECT" in state["verification"] else 0.4
            
            metadata = {
                "success": True,
                "extracted_answer": agent_output,
                "will_revise": needs_revision,
                "confidence": confidence
            }
            
        except Exception as e:
            agent_output = f"ERROR: {str(e)}"
            next_agent = "END"
            confidence = 0.0
            metadata = {"success": False, "error": str(e)}
        
        self.tracer.log_agent_interaction(
            problem_id, iteration, agent_name, agent_input, agent_output, next_agent, metadata
        )
        
        return {
            **state,
            "extracted_answer": agent_output,
            "confidence": confidence,
            "needs_revision": needs_revision if 'needs_revision' in locals() else False,
            "current_agent": agent_name,
            "iteration_count": iteration + 1
        }
    
    def _should_continue(self, state: MathProblemState) -> str:
        """Determine if we should continue or end"""
        return "revise" if state.get("needs_revision", False) else "end"
    
    def solve_single_problem(self, problem: str, problem_id: str) -> Dict[str, Any]:
        """Solve a single problem with full tracing"""
        
        initial_state = MathProblemState(
            problem=problem,
            problem_id=problem_id,
            solution="",
            verification="",
            extracted_answer="",
            confidence=0.0,
            needs_revision=False,
            iteration_count=0,
            current_agent=""
        )
        
        try:
            result = self.graph.invoke(initial_state)
            return {
                "final_answer": result["extracted_answer"],
                "confidence": result["confidence"],
                "iterations": result["iteration_count"],
                "success": True
            }
        except Exception as e:
            return {
                "final_answer": "ERROR",
                "confidence": 0.0,
                "iterations": 0,
                "success": False,
                "error": str(e)
            }
    
    def normalize_answer(self, answer: str) -> str:
        """Simple answer normalization"""
        if not answer or answer == "ERROR":
            return "ERROR"
        
        answer = str(answer).strip()
        answer = re.sub(r'\$+', '', answer)  
        answer = re.sub(r'\s*,\s*', ',', answer)  
        answer = re.sub(r'\s*\(\s*', '(', answer)
        answer = re.sub(r'\s*\)\s*', ')', answer)
        answer = re.sub(r'\s*=\s*', '=', answer)
        answer = re.sub(r'\s+', ' ', answer).strip().lower()
        
        return answer
    
    def evaluate_dataset(self, dataset_path: str, limit: int = 50) -> Dict[str, Any]:
        """Evaluate dataset with full tracing"""
        
        problems = self.load_dataset(dataset_path, limit)
        if not problems:
            return {"error": "Could not load dataset"}
        
        correct = 0
        total = len(problems)
        
        print(f"Starting evaluation with full context tracing...")
        print("=" * 60)
        
        for i, problem_data in enumerate(problems, 1):
            problem_text = problem_data.get("question", "")
            expected_answer = problem_data.get("final_answer", [""])[0] if problem_data.get("final_answer") else ""
            problem_id = str(problem_data.get("id", i))
            subfield = problem_data.get("subfield", "Unknown")
            
            print(f"\nProblem {i}/{total} (ID: {problem_id}) - {subfield}")
            print("-" * 40)
            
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
                status = " INCORRECT"
            
            print(f"Expected: {expected_answer}")
            print(f"Predicted: {result['final_answer']}")
            print(f"Status: {status}")
            print(f"Time: {solve_time:.1f}s")
            
            problem_result = {
                "expected_answer": expected_answer,
                "predicted_answer": result["final_answer"],
                "is_correct": is_correct,
                "solve_time": solve_time,
                "iterations": result["iterations"],
                "confidence": result["confidence"]
            }
            
            self.tracer.save_problem_trace(problem_id, problem_result)
        
        self.tracer.save_all_traces()
        
        accuracy = correct / total if total > 0 else 0
        
        print(f"\nFINAL RESULTS")
        print("=" * 40)
        print(f"Accuracy: {correct}/{total} ({accuracy:.2%})")
        print(f"Traces saved to: {self.tracer.session_dir}")
        
        return {
            "accuracy": accuracy,
            "correct": correct,
            "total": total
        }

def main():
    API_KEY = os.getenv("OPENAI_API_KEY", "")
    DATASET_PATH = "dataset/olympiadbench_50_seed42.jsonl"
    
    print("Starting Traced Olympiad Evaluator...")
    evaluator = TracedOlympiadEvaluator(API_KEY)
    
    results = evaluator.evaluate_dataset(DATASET_PATH, 10)
    
    if "error" not in results:
        print(f"\nEvaluation completed! Accuracy: {results['accuracy']:.2%}")
    else:
        print(f"Error: {results['error']}")

if __name__ == "__main__":
    main()