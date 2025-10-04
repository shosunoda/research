# Multi-Agent System Failure Taxonomy
## Analysis of 20 Traces (Problems 1620-2415)

## Executive Summary

This taxonomy identifies **8 core failure modes** across 20 mathematical problem-solving sessions, consolidated from detailed trace analysis.

**Key Findings:**
- **Role Abdication** is the most prevalent pattern (7 instances)
- **Context Loss** creates cascading failures (5 instances) 
- **Verification Breakdown** undermines system quality (6 instances)
- **Iteration Inefficiency** wastes computational resources (5 instances)

---

## Core Failure Modes

### 1. **Role Abdication** (7 instances)
*Agents fail to fulfill their designated responsibilities*
- Verifier echoes solver without independent verification (Problems: 1997, 2022, 2099, 2415)
- Answer extractor pulls numbers from text without validation (Problem: 1750) 
- Agents blur role boundaries and responsibilities (Problem: 2301)
- *Example: "The verifier flags issues but doesn't provide guided instruction to fix it"*

### 2. **Verification Breakdown** (6 instances)
*Critical failures in solution validation and quality control*
- Verifier fails to catch clear mathematical errors (Problems: 1724, 2258, 2040)
- Insufficient verification scope masks global problems (Problem: 2415)
- Verification complexity mismatch with problem difficulty (Problem: 2236)
- *Example: "Verifier fails to catch error: placing kings on every black square ≠ 25 per row"*

### 3. **Context Loss** (5 instances)
*Loss of problem context and coherence between agents*
- Logic errors propagate through agent chain (Problems: 1724, 1737, 1620)
- Task requirements drift during solution process (Problem: 1737)
- Memory degradation contradicts earlier insights (Problem: 2258)
- *Example: "Agents drift from 'find all pairs' to 'find some solutions'"*

### 4. **Domain Knowledge Gaps** (4 instances)  
*Insufficient mathematical expertise and understanding*
- Agents lack necessary mathematical background (Problems: 1766, 1724)
- Solutions don't satisfy mathematical requirements (Problems: 2022, 2040)
- *Example: "Half of 100×100 squares ≠ 50×50 squares (confusing dimensions vs. count)"*

### 5. **Iteration Inefficiency** (5 instances)
*Wasteful revision cycles without improvement*
- Circular revision traps with identical outputs (Problem: 1620)
- Redundant cycles without new insights (Problems: 1750, 2075, 2409)
- Premature termination based on weak heuristics (Problem: 1737)
- *Example: "Iteration 0: 2n², Iteration 1: 2n², Iteration 2: 2n²"*

### 6. **Answer Generation Failures** (2 instances)
*Problems with final answer production*
- Answer extractor fabricates results without basis (Problem: 2409)
- Methodology provided without concrete calculations (Problem: 1750)
- *Example: "Answer extractor generates random answers without grounding"*

### 7. **Specification Violations** (1 instance)
*Solutions that violate problem requirements*
- Solver proposes approximation where exact equality required (Problem: 2415)
- *Example: "Compromises solution correctness for simplicity"*

### 8. **Complexity Mismatch** (1 instance)
*Inappropriate solution complexity*
- Overly complex approaches that escalate rather than simplify (Problem: 1620)
- *Example: "Complex number representations for potentially simpler problems"*

---

## Summary Statistics

**Failure Distribution:**
1. **Role Abdication** - 7 instances (35%)
2. **Verification Breakdown** - 6 instances (30%) 
3. **Context Loss** - 5 instances (25%)
4. **Iteration Inefficiency** - 5 instances (25%)
5. **Domain Knowledge Gaps** - 4 instances (20%)
6. **Answer Generation Failures** - 2 instances (10%)
7. **Specification Violations** - 1 instance (5%)
8. **Complexity Mismatch** - 1 instance (5%)

## Key Insights

**Critical Vulnerabilities:**
- **Verification as Single Point of Failure** - When verifiers fail, entire system collapses
- **Context Fragility** - Information loss between agents creates cascading failures  
- **Role Boundary Ambiguity** - Unclear responsibilities lead to coordination breakdown

**Design Recommendations:**
1. **Enforce Verification Independence** - Verifiers must validate, not echo
2. **Preserve Context** - Maintain problem constraints throughout pipeline
3. **Define Clear Roles** - Explicit agent boundaries and responsibilities
4. **Prevent Iteration Traps** - Break conditions for unproductive cycles

*Analysis of 20 mathematical problem-solving traces (Problems 1620-2415)*