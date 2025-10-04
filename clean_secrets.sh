#!/bin/bash
# This script replaces API keys with environment variable references

# Function to replace sensitive information in a file
clean_file() {
    file="$1"
    # Replace hardcoded API keys with environment variable references
    sed -i '' 's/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/os.getenv("OPENAI_API_KEY", "")/g' "$file"
}

# Process all Python files in the directory
for file in $(find . -name "*.py"); do
    if grep -q "sk-proj-" "$file"; then
        echo "Cleaning $file"
        clean_file "$file"
    fi
done

echo "Done cleaning sensitive information."