#!/usr/bin/env python3

import json
import os
import pickle
from pathlib import Path
import re
from openai import OpenAI
import tiktoken

# Initialize OpenAI client - you'll need to set your API key
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY", "")
)

def chat_completion_request_openai(prompt):
    """Send a prompt to OpenAI's API and get the response."""
    messages = [
        {"role": "user", "content": prompt}
    ]
    
    chat_response = client.chat.completions.create(
        model='gpt-4o',  # Using GPT-4o instead of o1 for faster processing
        messages=messages,
        temperature=1.0
    )
    
    if chat_response.choices:
        completion_text = chat_response.choices[0].message.content
    else:
        completion_text = None
    return completion_text

def load_mast_definitions_and_examples():
    """Load MAST taxonomy definitions and examples."""
    try:
        definitions_path = "/Users/sho.tsunoda/Desktop/research/MAST/taxonomy_definitions_examples/definitions.txt"
        examples_path = "/Users/sho.tsunoda/Desktop/research/MAST/taxonomy_definitions_examples/examples.txt"
        
        with open(definitions_path, "r") as f:
            definitions = f.read()
        
        with open(examples_path, "r") as f:
            examples = f.read()
            
        return definitions, examples
    except FileNotFoundError as e:
        print(f"Error: Could not find MAST files: {e}")
        return "", ""

def openai_evaluator(trace, definitions='', examples=''):
    """Evaluate a trace using the MAST taxonomy with OpenAI."""
    prompt = (
        "Below I will provide a multiagent system trace. provide me an analysis of the failure modes and inefficiencies as I will say below. \n"
        "In the traces, analyze the system behaviour."
        "There are several failure modes in multiagent systems I identified. I will provide them below. Tell me if you encounter any of them, as a binary yes or no. \n"
        "Also, give me a one sentence (be brief) summary of the problems with the inefficiencies or failure modes in the trace. Only mark a failure mode if you can provide an example of it in the trace, and specify that in your summary at the end"
        "Also tell me whether the task is successfully completed or not, as a binary yes or no."
        "At the very end, I provide you with the definitions of the failure modes and inefficiencies. After the definitions, I will provide you with examples of the failure modes and inefficiencies for you to understand them better."
        "Tell me if you encounter any of them between the @@ symbols as I will say below, as a binary yes or no."
        "Here are the things you should answer. Start after the @@ sign and end before the next @@ sign (do not include the @@ symbols in your answer):"
        "*** begin of things you should answer *** @@"
        "A. Freeform text summary of the problems with the inefficiencies or failure modes in the trace: <summary>"
        "B. Whether the task is successfully completed or not: <yes or no>"
        "C. Whether you encounter any of the failure modes or inefficiencies:"
        "1.1 Disobey Task Specification: <yes or no>"
        "1.2 Disobey Role Specification: <yes or no>"
        "1.3 Step Repetition: <yes or no>"
        "1.4 Loss of Conversation History: <yes or no>"
        "1.5 Unaware of Termination Conditions: <yes or no>"
        "2.1 Conversation Reset: <yes or no>"
        "2.2 Fail to Ask for Clarification: <yes or no>"
        "2.3 Task Derailment: <yes or no>"
        "2.4 Information Withholding: <yes or no>"
        "2.5 Ignored Other Agent's Input: <yes or no>"
        "2.6 Action-Reasoning Mismatch: <yes or no>"
        "3.1 Premature Termination: <yes or no>"
        "3.2 No or Incorrect Verification: <yes or no>"
        "3.3 Weak Verification: <yes or no>"
        "@@*** end of your answer ***"
        "An example answer is: \n"
        "A. The task is not completed due to disobeying role specification as agents went rogue and started to chat with each other instead of completing the task. Agents derailed and verifier is not strong enough to detect it.\n"
        "B. no \n"
        "C. \n"
        "1.1 no \n"
        "1.2 no \n"
        "1.3 no \n"
        "1.4 no \n"
        "1.5 no \n"
        "2.1 no \n"
        "2.2 no \n"
        "2.3 yes \n"
        "2.4 no \n"
        "2.5 no \n"
        "2.6 yes \n"
        "3.1 no \n"
        "3.2 yes \n"
        "3.3 no \n"   
        "Here is the trace: \n"
        f"{trace}"
        "Also, here are the explanations (definitions) of the failure modes and inefficiencies: \n"
        f"{definitions} \n"
        "Here are some examples of the failure modes and inefficiencies: \n"
        f"{examples}"
    )
    return chat_completion_request_openai(prompt)

def load_traces_from_directory(trace_dir):
    """Load all traces from the consolidated directory."""
    traces = []
    trace_files = []
    
    # Load individual JSON traces
    trace_path = Path(trace_dir)
    for trace_file in trace_path.glob("problem_*_trace.json"):
        try:
            with open(trace_file, 'r') as f:
                trace_data = json.load(f)
                # Convert trace to string format for evaluation
                trace_str = json.dumps(trace_data, indent=2)
                traces.append(trace_str)
                trace_files.append(trace_file.name)
                print(f"Loaded trace: {trace_file.name}")
        except Exception as e:
            print(f"Error loading {trace_file}: {e}")
    
    return traces, trace_files

def truncate_trace_if_needed(trace, examples, max_tokens=100000):
    """Truncate trace if it's too long for the API."""
    encoding = tiktoken.encoding_for_model("gpt-4")
    
    # Estimate token count
    total_content = trace + examples
    estimated_tokens = len(encoding.encode(total_content))
    
    if estimated_tokens > max_tokens:
        # Truncate the trace, keeping the examples intact
        available_tokens_for_trace = max_tokens - len(encoding.encode(examples))
        trace_tokens = encoding.encode(trace)
        
        if len(trace_tokens) > available_tokens_for_trace:
            truncated_tokens = trace_tokens[:available_tokens_for_trace]
            trace = encoding.decode(truncated_tokens)
            print(f"Truncated trace to fit within {max_tokens} tokens")
    
    return trace

def parse_responses(responses):
    """Parse the LLM responses to extract yes/no answers for each failure mode."""
    failure_modes = {
        '1.1': [], '1.2': [], '1.3': [], '1.4': [], '1.5': [],
        '2.1': [], '2.2': [], '2.3': [], '2.4': [], '2.5': [], '2.6': [],
        '3.1': [], '3.2': [], '3.3': []
    }
    
    for i, response in enumerate(responses):
        try:
            # Clean up the response
            cleaned_response = response.strip()
            if cleaned_response.startswith('@@'):
                cleaned_response = cleaned_response[2:]
            if cleaned_response.endswith('@@'):
                cleaned_response = cleaned_response[:-2]
            
            # Process each failure mode
            for mode in failure_modes.keys():
                patterns = [
                    rf"C\..*?{mode}.*?(yes|no)",
                    rf"C{mode}\s+(yes|no)",
                    rf"{mode}\s*[:]\s*(yes|no)",
                    rf"{mode}\s+(yes|no)",
                    rf"{mode}\s*\n\s*(yes|no)",
                    rf"C\.{mode}\s*\n\s*(yes|no)"
                ]
                
                found = False
                for pattern in patterns:
                    matches = re.findall(pattern, cleaned_response, re.IGNORECASE | re.DOTALL)
                    if matches:
                        value = 1 if matches[0].lower() == 'yes' else 0
                        failure_modes[mode].append(value)
                        found = True
                        break
                
                if not found:
                    general_pattern = rf"(?:C\.)?{mode}.*?(yes|no)"
                    match = re.search(general_pattern, cleaned_response, re.IGNORECASE | re.DOTALL)
                    
                    if match:
                        value = 1 if match.group(1).lower() == 'yes' else 0
                        failure_modes[mode].append(value)
                    else:
                        print(f"Warning: Could not find mode {mode} in response {i}")
                        failure_modes[mode].append(0)
                    
        except Exception as e:
            print(f"Error processing response {i}: {e}")
            for mode in failure_modes:
                if len(failure_modes[mode]) <= i:
                    failure_modes[mode].append(0)
    
    return failure_modes

def main():
    """Main function to run MAST evaluation on your traces."""
    print("Starting MAST evaluation on your multi-agent traces...")
    
    # Load MAST definitions and examples
    definitions, examples = load_mast_definitions_and_examples()
    if not definitions:
        print("Error: Could not load MAST definitions. Please check file paths.")
        return
    
    # Load traces from consolidated directory
    trace_dir = "/Users/sho.tsunoda/Desktop/research/annotated_traces_consolidated"
    traces, trace_files = load_traces_from_directory(trace_dir)
    
    if not traces:
        print("No traces found in the consolidated directory!")
        return
    
    print(f"Found {len(traces)} traces to evaluate")
    
    # Create results directory
    results_dir = "mast_evaluation_results"
    os.makedirs(results_dir, exist_ok=True)
    
    # Run evaluations
    openai_results = []
    
    for i, (trace, trace_file) in enumerate(zip(traces, trace_files)):
        print(f"Evaluating trace {i+1}/{len(traces)}: {trace_file}")
        
        try:
            # Truncate trace if needed
            truncated_trace = truncate_trace_if_needed(trace, examples)
            
            # Run evaluation
            evaluation = openai_evaluator(truncated_trace, definitions=definitions, examples=examples)
            openai_results.append(evaluation)
            
            # Save individual result
            with open(f"{results_dir}/evaluation_{trace_file.replace('.json', '.txt')}", 'w') as f:
                f.write(f"Trace: {trace_file}\n")
                f.write("="*50 + "\n")
                f.write(evaluation)
            
            # Save checkpoint
            with open(f'{results_dir}/mast_results_checkpoint.pkl', 'wb') as f:
                pickle.dump(openai_results, f)
                
            print(f"Completed evaluation {i+1}/{len(traces)}")
            
        except Exception as e:
            print(f"Error evaluating {trace_file}: {e}")
            openai_results.append(f"Error: {str(e)}")
    
    # Parse results and generate summary
    print("\nParsing results and generating summary...")
    failure_mode_results = parse_responses(openai_results)
    
    # Print summary
    print("\n" + "="*60)
    print("MAST EVALUATION SUMMARY")
    print("="*60)
    
    for mode, values in failure_mode_results.items():
        total_yes = sum(values)
        total_traces = len(values)
        percentage = (total_yes / total_traces * 100) if total_traces > 0 else 0
        print(f"{mode}: {total_yes}/{total_traces} traces ({percentage:.1f}%)")
    
    # Save final results
    with open(f'{results_dir}/mast_final_results.pkl', 'wb') as f:
        pickle.dump({
            'raw_evaluations': openai_results,
            'failure_mode_results': failure_mode_results,
            'trace_files': trace_files
        }, f)
    
    # Save summary as text
    with open(f'{results_dir}/mast_summary.txt', 'w') as f:
        f.write("MAST EVALUATION SUMMARY\n")
        f.write("="*60 + "\n")
        f.write(f"Total traces evaluated: {len(traces)}\n\n")
        f.write("Failure Mode Results:\n")
        for mode, values in failure_mode_results.items():
            total_yes = sum(values)
            total_traces = len(values)
            percentage = (total_yes / total_traces * 100) if total_traces > 0 else 0
            f.write(f"{mode}: {total_yes}/{total_traces} traces ({percentage:.1f}%)\n")
    
    print(f"\nEvaluation complete! Results saved in '{results_dir}' directory.")
    print("Files created:")
    print(f"- Individual evaluations: evaluation_problem_*_trace.txt")
    print(f"- Summary: mast_summary.txt") 
    print(f"- Raw results: mast_final_results.pkl")

if __name__ == "__main__":
    main()