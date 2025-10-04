#!/bin/bash

echo "Setting up MAST evaluation environment..."

# Check if required Python packages are installed
python3 -c "import openai, tiktoken" 2>/dev/null || {
    echo "Installing required packages..."
    pip3 install openai tiktoken
}

# Check if OPENAI_API_KEY is set
if [ -z "$OPENAI_API_KEY" ]; then
    echo "WARNING: OPENAI_API_KEY environment variable is not set."
    echo "Please set it with: export OPENAI_API_KEY='your-api-key-here'"
    echo "Or edit the run_mast_evaluation.py file to include your API key directly."
fi

echo "Environment setup complete!"
echo "To run the MAST evaluation, use:"
echo "python3 run_mast_evaluation.py"