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

class SimpleAdvancedTracer:
    def __init__(self, output_dir: str = "traces_simplified_advanced"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.traces = []
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.session_dir = self.output_dir / self.session_id
        self.session_dir.mkdir(exist_ok=True)
        print(f"📝 Simplified Advanced Tracing: {self.session_id}")
    
    def log_agent_step(self, problem_id: str, iteration: int, agent_name: str, 
                      input_data: str, output_data: str, confidence: float = 0.0):
        """Log a single agent step"""
        trace_entry = {
            "problem_id": problem_id,
            "iteration": iteration,
            "agent": agent_name,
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
        
        # Save as JSON
        trace_file = self.session_dir / f"problem_{problem_id}_trace.json"
        with open(trace_file, 'w') as f:
            json.dump(trace_data, f, indent=2)

# Simplified state definition
class SimplifiedState(TypedDict):
    problem: str
    problem_id: str
    orchestrator_guidance: str
    analysis: str
    solution: str
    validation: str
    feedback: str
    final_answer: str
    confidence: float
    needs_revision: bool
    iteration_count: int
    max_iterations: int

# Simplified agents
class SimplifiedOrchestratorAgent:
    def __init__(self, llm: ChatOpenAI, tracer: SimpleAdvancedTracer):
        self.llm = llm
        self.tracer = tracer
        
    def provide_guidance(self, state: SimplifiedState) -> SimplifiedState:
        """Provide initial guidance for solving the problem"""
        prompt = ChatPromptTemplate.from_template("""
        You are an orchestrator coordinating a mathematical problem-solving team.
        
        Problem: {problem}
        
        Provide clear, concise guidance for the team to solve this problem effectively.
        Focus on:
        1. Key mathematical concepts to consider
        2. Suggested solution approach
        3. Important validation points
        
        Keep your guidance under 300 words.
        """)
        
        messages = prompt.format_messages(problem=state["problem"])
        response = self.llm.invoke(messages)
        guidance = response.content
        
        self.tracer.log_agent_step(
            state["problem_id"], 
            state["iteration_count"], 
            "orchestrator", 
            state["problem"], 
            guidance,
            0.8
        )
        
        state["orchestrator_guidance"] = guidance
        return state
    
    def extract_final_answer(self, state: SimplifiedState) -> SimplifiedState:
        """Extract the final answer from the solution"""
        prompt = ChatPromptTemplate.from_template("""
        Based on the complete analysis and solution below, extract the final answer.
        
        Analysis: {analysis}
        Solution: {solution}
        Validation: {validation}
        
        Provide ONLY the final answer in the most appropriate mathematical format.
        """)
        
        messages = prompt.format_messages(
            analysis=state["analysis"],
            solution=state["solution"],
            validation=state["validation"]
        )
        response = self.llm.invoke(messages)
        final_answer = response.content.strip()
        
        self.tracer.log_agent_step(
            state["problem_id"], 
            state["iteration_count"], 
            "final_extraction", 
            f"Analysis + Solution + Validation", 
            final_answer,
            state["confidence"]
        )
        
        state["final_answer"] = final_answer
        return state

class SimplifiedAnalyzer:
    def __init__(self, llm: ChatOpenAI, tracer: SimpleAdvancedTracer):
        self.llm = llm
        self.tracer = tracer
    
    def analyze(self, state: SimplifiedState) -> SimplifiedState:
        """Analyze the problem conceptually"""
        prompt = ChatPromptTemplate.from_template("""
        Analyze this mathematical problem conceptually:
        
        Problem: {problem}
        Orchestrator Guidance: {guidance}
        
        Provide:
        1. Key mathematical concepts involved
        2. Problem structure and relationships
        3. Strategic approach recommendations
        
        Keep analysis focused and under 400 words.
        """)
        
        messages = prompt.format_messages(
            problem=state["problem"],
            guidance=state["orchestrator_guidance"]
        )
        response = self.llm.invoke(messages)
        analysis = response.content
        
        self.tracer.log_agent_step(
            state["problem_id"], 
            state["iteration_count"], 
            "analyzer", 
            f"Problem + Guidance", 
            analysis,
            0.7
        )
        
        state["analysis"] = analysis
        return state

class SimplifiedSolver:
    def __init__(self, llm: ChatOpenAI, tracer: SimpleAdvancedTracer):
        self.llm = llm
        self.tracer = tracer
    
    def solve(self, state: SimplifiedState) -> SimplifiedState:
        """Solve the problem step by step"""
        prompt = ChatPromptTemplate.from_template("""
        Solve this mathematical problem step by step:
        
        Problem: {problem}
        Orchestrator Guidance: {guidance}
        Analysis: {analysis}
        
        Provide a clear, methodical solution with:
        1. Step-by-step working
        2. Mathematical reasoning
        3. Final result
        
        Keep solution focused and under 600 words.
        """)
        
        messages = prompt.format_messages(
            problem=state["problem"],
            guidance=state["orchestrator_guidance"],
            analysis=state["analysis"]
        )
        response = self.llm.invoke(messages)
        solution = response.content
        
        self.tracer.log_agent_step(
            state["problem_id"], 
            state["iteration_count"], 
            "solver", 
            f"Problem + Analysis", 
            solution,
            0.8
        )
        
        state["solution"] = solution
        return state

class SimplifiedValidator:
    def __init__(self, llm: ChatOpenAI, tracer: SimpleAdvancedTracer):
        self.llm = llm
        self.tracer = tracer
    
    def validate(self, state: SimplifiedState) -> SimplifiedState:
        """Validate the solution"""
        prompt = ChatPromptTemplate.from_template("""
        Validate this mathematical solution:
        
        Problem: {problem}
        Analysis: {analysis}
        Solution: {solution}
        
        Check for:
        1. Mathematical correctness
        2. Logical consistency
        3. Completeness
        
        Provide validation feedback and assess if revision is needed.
        Rate confidence (0.0-1.0) and state if needs_revision (true/false).
        
        Format: 
        VALIDATION: [your assessment]
        CONFIDENCE: [0.0-1.0]
        NEEDS_REVISION: [true/false]
        """)
        
        messages = prompt.format_messages(
            problem=state["problem"],
            analysis=state["analysis"],
            solution=state["solution"]
        )
        response = self.llm.invoke(messages)
        validation = response.content
        
        # Extract confidence and revision flag
        confidence_match = re.search(r'CONFIDENCE:\s*([0-9.]+)', validation)
        revision_match = re.search(r'NEEDS_REVISION:\s*(true|false)', validation, re.IGNORECASE)
        
        confidence = float(confidence_match.group(1)) if confidence_match else 0.7
        needs_revision = revision_match.group(1).lower() == 'true' if revision_match else False
        
        # Apply iteration limit check
        if state["iteration_count"] >= state["max_iterations"]:
            needs_revision = False
            confidence = max(confidence, 0.6)  # Minimum confidence after max iterations
        
        self.tracer.log_agent_step(
            state["problem_id"], 
            state["iteration_count"], 
            "validator", 
            f"Problem + Solution", 
            validation,
            confidence
        )
        
        state["validation"] = validation
        state["confidence"] = confidence
        state["needs_revision"] = needs_revision
        
        return state

class SimplifiedFeedbackAgent:
    def __init__(self, llm: ChatOpenAI, tracer: SimpleAdvancedTracer):
        self.llm = llm
        self.tracer = tracer
    
    def provide_feedback(self, state: SimplifiedState) -> SimplifiedState:
        """Provide comprehensive feedback and final quality assessment"""
        prompt = ChatPromptTemplate.from_template("""
        Provide comprehensive feedback on this problem-solving process:
        
        Problem: {problem}
        Analysis: {analysis}
        Solution: {solution}
        Validation: {validation}
        Current Confidence: {confidence}
        Iteration: {iteration}
        
        Assess:
        1. Overall solution quality
        2. Process effectiveness
        3. Areas for improvement
        4. Final recommendation (continue refining or accept solution)
        
        Provide final assessment and updated confidence (0.0-1.0).
        State if needs_revision (true/false) based on overall quality.
        
        Format:
        FEEDBACK: [your comprehensive assessment]
        FINAL_CONFIDENCE: [0.0-1.0]
        NEEDS_REVISION: [true/false]
        """)
        
        messages = prompt.format_messages(
            problem=state["problem"],
            analysis=state["analysis"],
            solution=state["solution"],
            validation=state["validation"],
            confidence=state["confidence"],
            iteration=state["iteration_count"]
        )
        response = self.llm.invoke(messages)
        feedback = response.content
        
        # Extract final confidence and revision decision
        confidence_match = re.search(r'FINAL_CONFIDENCE:\s*([0-9.]+)', feedback)
        revision_match = re.search(r'NEEDS_REVISION:\s*(true|false)', feedback, re.IGNORECASE)
        
        final_confidence = float(confidence_match.group(1)) if confidence_match else state["confidence"]
        needs_revision = revision_match.group(1).lower() == 'true' if revision_match else state["needs_revision"]
        
        # Apply iteration limit check
        if state["iteration_count"] >= state["max_iterations"]:
            needs_revision = False
            final_confidence = max(final_confidence, 0.6)  # Minimum confidence after max iterations
        
        self.tracer.log_agent_step(
            state["problem_id"], 
            state["iteration_count"], 
            "feedback_agent", 
            f"Complete process review", 
            feedback,
            final_confidence
        )
        
        # Update state with feedback results
        state["feedback"] = feedback
        state["confidence"] = final_confidence
        state["needs_revision"] = needs_revision
        
        return state

class SimplifiedAdvancedEvaluator:
    def __init__(self, api_key: str):
        self.llm = ChatOpenAI(
            model="gpt-4o",
            temperature=0.1,
            api_key=api_key
        )
        
        self.tracer = SimpleAdvancedTracer()
        
        # Initialize simplified agents
        self.orchestrator = SimplifiedOrchestratorAgent(self.llm, self.tracer)
        self.analyzer = SimplifiedAnalyzer(self.llm, self.tracer)
        self.solver = SimplifiedSolver(self.llm, self.tracer)
        self.validator = SimplifiedValidator(self.llm, self.tracer)
        self.feedback_agent = SimplifiedFeedbackAgent(self.llm, self.tracer)
        
        self.graph = self._build_graph()
        self.results = []
    
    def _build_graph(self):
        """Build simplified workflow with recursion control"""
        workflow = StateGraph(SimplifiedState)
        
        # Add nodes
        workflow.add_node("orchestration", self._orchestration_node)
        workflow.add_node("analysis", self._analysis_node)
        workflow.add_node("solving", self._solving_node)
        workflow.add_node("validation", self._validation_node)
        workflow.add_node("feedback", self._feedback_node)
        workflow.add_node("extraction", self._extraction_node)
        
        # Define linear workflow with conditional feedback loop
        workflow.set_entry_point("orchestration")
        workflow.add_edge("orchestration", "analysis")
        workflow.add_edge("analysis", "solving")
        workflow.add_edge("solving", "validation")
        workflow.add_edge("validation", "feedback")
        workflow.add_conditional_edges(
            "feedback",
            self._should_continue,
            {
                "revise": "orchestration",
                "extract": "extraction"
            }
        )
        workflow.add_edge("extraction", END)
        
        # Set recursion limit
        return workflow.compile(recursion_limit=5)  # Maximum 4 iterations + 1 for safety
    
    def _orchestration_node(self, state: SimplifiedState) -> SimplifiedState:
        return self.orchestrator.provide_guidance(state)
    
    def _analysis_node(self, state: SimplifiedState) -> SimplifiedState:
        return self.analyzer.analyze(state)
    
    def _solving_node(self, state: SimplifiedState) -> SimplifiedState:
        return self.solver.solve(state)
    
    def _validation_node(self, state: SimplifiedState) -> SimplifiedState:
        return self.validator.validate(state)
    
    def _feedback_node(self, state: SimplifiedState) -> SimplifiedState:
        result = self.feedback_agent.provide_feedback(state)
        result["iteration_count"] += 1  # Increment after feedback
        return result
    
    def _extraction_node(self, state: SimplifiedState) -> SimplifiedState:
        return self.orchestrator.extract_final_answer(state)
    
    def _should_continue(self, state: SimplifiedState) -> str:
        """Determine if we need to revise or extract final answer"""
        if state["needs_revision"] and state["iteration_count"] < state["max_iterations"]:
            return "revise"
        return "extract"
    
    def solve_single_problem(self, problem: str, problem_id: str = None) -> Dict[str, Any]:
        """Solve a single problem with the simplified advanced system"""
        if not problem_id:
            problem_id = f"prob_{int(time.time())}"
        
        initial_state = SimplifiedState(
            problem=problem,
            problem_id=problem_id,
            orchestrator_guidance="",
            analysis="",
            solution="",
            validation="",
            feedback="",
            final_answer="",
            confidence=0.0,
            needs_revision=False,
            iteration_count=0,
            max_iterations=4  # Maximum 4 iterations to prevent deep recursion
        )
        
        try:
            start_time = time.time()
            result = self.graph.invoke(initial_state)
            end_time = time.time()
            
            # Extract final answer and metadata
            final_result = {
                "problem_id": problem_id,
                "predicted_answer": result["final_answer"],
                "confidence": result["confidence"],
                "time_taken": end_time - start_time,
                "iterations": result["iteration_count"],
                "agents_used": ["orchestrator", "analyzer", "solver", "validator", "feedback_agent"]
            }
            
            # Save traces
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
            self.tracer.save_problem_trace(problem_id, error_result)
            return error_result
    
    def evaluate_dataset(self, dataset_path: str, limit: int = 10) -> List[Dict]:
        """Evaluate multiple problems from dataset"""
        problems = self.load_dataset(dataset_path, limit)
        results = []
        
        for i, problem_data in enumerate(problems, 1):
            problem_text = problem_data["question"]
            expected_answer = problem_data.get("answer", "Unknown")
            problem_id = problem_data.get("id", str(i))
            
            print(f"\n🔍 Problem {i}/{len(problems)} (ID: {problem_id})")
            print(f"Expected: {expected_answer}")
            
            start_time = time.time()
            result = self.solve_single_problem(problem_text, str(problem_id))
            end_time = time.time()
            
            # Check correctness (simple string comparison)
            predicted = result["predicted_answer"]
            is_correct = self._check_answer_match(predicted, expected_answer)
            
            print(f"{'✅ CORRECT' if is_correct else '❌ INCORRECT'} - Predicted: {predicted}")
            print(f"⚡ Time: {end_time - start_time:.1f}s | 🔄 Iterations: {result['iterations']} | 🎯 Confidence: {result['confidence']:.2f}")
            
            result.update({
                "expected_answer": expected_answer,
                "is_correct": is_correct,
                "problem_text": problem_text
            })
            
            results.append(result)
        
        return results
    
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
                    except json.JSONDecodeError:
                        continue
            return problems
        except FileNotFoundError:
            print(f"❌ Dataset file not found: {dataset_path}")
            return []
    
    def _check_answer_match(self, predicted: str, expected: str) -> bool:
        """Simple answer matching"""
        if not predicted or not expected:
            return False
        
        # Normalize both answers
        pred_clean = re.sub(r'[^\w\d\-\.\,\(\)]', '', predicted.lower())
        exp_clean = re.sub(r'[^\w\d\-\.\,\(\)]', '', expected.lower())
        
        return pred_clean in exp_clean or exp_clean in pred_clean

def main():
    """Main evaluation function"""
    API_KEY = os.getenv("OPENAI_API_KEY")
    DATASET_PATH = "dataset/olympiadbench_50_seed42.jsonl"
    NUM_PROBLEMS = 10
    
    print("🚀 Starting Simplified Advanced Multi-Agent Evaluation")
    print(f"📊 Dataset: {DATASET_PATH}")
    print(f"🎯 Problems to solve: {NUM_PROBLEMS}")
    
    evaluator = SimplifiedAdvancedEvaluator(API_KEY)
    
    results = evaluator.evaluate_dataset(
        dataset_path=DATASET_PATH,
        limit=NUM_PROBLEMS
    )
    
    # Summary
    if results:
        correct_count = sum(1 for r in results if r.get("is_correct", False))
        accuracy = correct_count / len(results)
        avg_time = sum(r.get("time_taken", 0) for r in results) / len(results)
        avg_iterations = sum(r.get("iterations", 0) for r in results) / len(results)
        avg_confidence = sum(r.get("confidence", 0) for r in results) / len(results)
        
        print(f"\n📈 SIMPLIFIED ADVANCED SYSTEM RESULTS:")
        print(f"🎯 Accuracy: {correct_count}/{len(results)} ({accuracy:.1%})")
        print(f"⚡ Average Time: {avg_time:.1f}s")
        print(f"🔄 Average Iterations: {avg_iterations:.1f}")
        print(f"🎯 Average Confidence: {avg_confidence:.2f}")
        
        # Save consolidated results
        results_file = evaluator.tracer.session_dir / "consolidated_results.json"
        with open(results_file, 'w') as f:
            json.dump({
                "summary": {
                    "total_problems": len(results),
                    "correct_answers": correct_count,
                    "accuracy": accuracy,
                    "avg_time_per_problem": avg_time,
                    "avg_iterations": avg_iterations,
                    "avg_confidence": avg_confidence
                },
                "detailed_results": results
            }, f, indent=2)
        
        print(f"💾 Results saved to: {results_file}")

if __name__ == "__main__":
    main()