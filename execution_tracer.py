import json
import logging
import time
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Any, List, Optional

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
        log_file = self.session_dir / "execution.log"
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG)
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(formatter)
        self.logger = logging.getLogger(f"tracer_{self.session_id}")
        self.logger.addHandler(file_handler)
        self.logger.setLevel(logging.DEBUG)

    def trace(self, event_type: TraceEventType, agent_name: str, data: Dict[str, Any]):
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
            f.write(f"**Result**: {'✅ CORRECT' if result.get('is_correct') else '❌ INCORRECT'}\n")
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
        summary_file = self.session_dir / "session_summary.json"
        with open(summary_file, 'w') as f:
            json.dump({
                "session_id": self.session_id,
                "timestamp": datetime.now().isoformat(),
                "results": results,
                "total_events": len(self.events)
            }, f, indent=2)
