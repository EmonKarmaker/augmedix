#!/usr/bin/env python3
"""
HL7 SIU^S12 Appointment Parser - Command Line Interface (CLI)
=============================================================

This is the ENTRY POINT for users who want to run the parser from the terminal.
It provides a user-friendly command-line interface with options for:
- Pretty printing JSON output
- Saving to a file
- Suppressing warnings

What is a CLI?
--------------
CLI = Command Line Interface
Instead of writing Python code, users can run:
    python hl7_parser.py input.hl7 --pretty

The shebang (#!/usr/bin/env python3) at the top allows running directly:
    ./hl7_parser.py input.hl7 --pretty  (on Unix/Mac)

Usage Examples:
--------------
    # Basic: Parse and print JSON to terminal
    python hl7_parser.py appointments.hl7
    
    # Pretty: Format JSON with indentation (easier to read)
    python hl7_parser.py appointments.hl7 --pretty
    
    # Save: Write output to a file instead of terminal
    python hl7_parser.py appointments.hl7 -o output.json
    
    # Combined: Pretty print and save to file
    python hl7_parser.py appointments.hl7 --pretty -o output.json
    
    # Quiet: Suppress warning messages
    python hl7_parser.py appointments.hl7 --quiet

Exit Codes:
----------
    0 = Success
    1 = Error (file not found, validation error, etc.)

Author: Emon Karmoker
"""

# ============================================================================
# IMPORTS
# ============================================================================

# argparse: Python's built-in library for parsing command-line arguments
# It automatically generates --help, handles errors, and validates input
import argparse

# json: Python's built-in JSON library
# Used to convert Python objects to JSON strings
import json

# sys: System-specific parameters and functions
# Used for sys.exit() to return exit codes, and sys.stderr for error messages
import sys

# Path: Object-oriented filesystem paths (from pathlib module)
# Cleaner than using os.path string manipulation
from pathlib import Path

# Import our main parsing function and exception class
# These come from src/__init__.py (our package's public API)
from src import parse_hl7_file, HL7ValidationError


# ============================================================================
# MAIN FUNCTION
# ============================================================================

def main():
    """
    Main entry point for the CLI.
    
    This function:
    1. Sets up command-line argument parsing
    2. Validates the input file exists
    3. Calls our parser library
    4. Formats and outputs the JSON result
    5. Handles errors gracefully with helpful messages
    
    Returns:
        None (but calls sys.exit() with appropriate exit code)
    """
    
    # -------------------------------------------------------------------------
    # STEP 1: Set up argument parser
    # -------------------------------------------------------------------------
    # argparse.ArgumentParser creates a parser object that will:
    # - Parse command-line arguments
    # - Generate --help text automatically
    # - Validate required vs optional arguments
    # - Convert arguments to appropriate types
    
    parser = argparse.ArgumentParser(
        # Main description shown at top of --help
        description="Parse HL7 SIU^S12 messages into structured JSON",
        
        # RawDescriptionHelpFormatter preserves our custom formatting in epilog
        # Without this, argparse would reformat our nicely formatted examples
        formatter_class=argparse.RawDescriptionHelpFormatter,
        
        # epilog is shown at the bottom of --help after all arguments
        # We use it to show usage examples
        epilog="""
Examples:
  %(prog)s input.hl7                    Parse and print to stdout
  %(prog)s input.hl7 --pretty           Pretty print JSON output
  %(prog)s input.hl7 -o output.json     Save output to file
  %(prog)s input.hl7 --quiet            Suppress warnings
        """
        # %(prog)s is automatically replaced with the program name (hl7_parser.py)
    )
    
    # -------------------------------------------------------------------------
    # STEP 2: Define command-line arguments
    # -------------------------------------------------------------------------
    
    # ----- POSITIONAL ARGUMENT: input_file (REQUIRED) -----
    # Positional arguments don't have -- or - prefix
    # They are required by default
    parser.add_argument(
        "input_file",              # Name of the argument (used in code as args.input_file)
        type=str,                  # Expect a string value
        help="Path to HL7 file (.hl7)"  # Help text shown in --help
    )
    
    # ----- OPTIONAL ARGUMENT: --output / -o -----
    # Arguments starting with - or -- are optional
    # -o is the short form, --output is the long form
    parser.add_argument(
        "-o", "--output",         # Short and long forms
        type=str,                 # Expect a string (file path)
        metavar="FILE",           # Shown in --help as "-o FILE" instead of "-o OUTPUT"
        help="Output JSON file (default: print to stdout)"
    )
    
    # ----- OPTIONAL FLAG: --pretty -----
    # action="store_true" means:
    # - If --pretty is present: args.pretty = True
    # - If --pretty is absent: args.pretty = False
    # No value is expected after the flag
    parser.add_argument(
        "--pretty",
        action="store_true",      # Boolean flag (no value needed)
        help="Pretty print JSON output with indentation"
    )
    
    # ----- OPTIONAL FLAG: --quiet / -q -----
    # Suppresses warning messages (like missing optional segments)
    parser.add_argument(
        "--quiet", "-q",          # Long and short forms
        action="store_true",      # Boolean flag
        help="Suppress warning messages"
    )
    
    # ----- OPTIONAL FLAG: --version -----
    # action="version" is special - it prints version and exits
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 1.0.0"  # %(prog)s = program name
    )
    
    # -------------------------------------------------------------------------
    # STEP 3: Parse the arguments
    # -------------------------------------------------------------------------
    # parse_args() reads sys.argv (command-line arguments) and:
    # - Validates all arguments
    # - Converts types as specified
    # - Returns a Namespace object with attributes for each argument
    #
    # If invalid arguments are provided, it automatically:
    # - Prints an error message
    # - Shows usage hint
    # - Exits with code 2
    
    args = parser.parse_args()
    
    # Now we can access arguments as:
    # - args.input_file (string, required)
    # - args.output (string or None)
    # - args.pretty (True or False)
    # - args.quiet (True or False)
    
    # -------------------------------------------------------------------------
    # STEP 4: Validate input file
    # -------------------------------------------------------------------------
    # Before trying to parse, check that the file actually exists
    # This gives a cleaner error message than letting open() fail
    
    # Convert string path to Path object for easier manipulation
    input_path = Path(args.input_file)
    
    # Check if path exists at all
    if not input_path.exists():
        # Print to stderr (standard error), not stdout
        # This keeps error messages separate from actual output
        print(f"Error: File not found: {args.input_file}", file=sys.stderr)
        
        # Exit with code 1 (convention: non-zero = error)
        sys.exit(1)
    
    # Check if it's actually a file (not a directory)
    if not input_path.is_file():
        print(f"Error: Not a file: {args.input_file}", file=sys.stderr)
        sys.exit(1)
    
    # -------------------------------------------------------------------------
    # STEP 5: Parse the HL7 file (wrapped in try/except for error handling)
    # -------------------------------------------------------------------------
    
    try:
        # ----- Call our parser library -----
        # parse_hl7_file() is our main function from src/__init__.py
        # Returns a list of Appointment objects
        appointments = parse_hl7_file(
            args.input_file,
            verbose=not args.quiet  # verbose=True shows warnings, False suppresses them
        )
        
        # ----- Check if any appointments were found -----
        # An empty list means the file parsed but had no valid appointments
        if not appointments:
            print("Warning: No appointments found in file", file=sys.stderr)
            sys.exit(0)  # Exit 0 because it's not really an error
        
        # ----- Convert Appointment objects to dictionaries -----
        # We need dictionaries for JSON serialization
        # to_dict() method converts each Appointment to a dict
        #
        # List comprehension: [expression for item in iterable]
        # This is equivalent to:
        #   output_data = []
        #   for apt in appointments:
        #       output_data.append(apt.to_dict())
        output_data = [apt.to_dict() for apt in appointments]
        
        # ----- Simplify output for single appointment -----
        # If there's only one appointment, return an object instead of an array
        # This makes the output cleaner:
        #   {"appointment_id": "123", ...}  instead of
        #   [{"appointment_id": "123", ...}]
        if len(output_data) == 1:
            output_data = output_data[0]  # Unwrap the single item
        
        # ----- Format as JSON string -----
        # json.dumps() converts Python objects to JSON string
        #
        # Parameters:
        # - indent: Number of spaces for indentation (None = no formatting)
        # - ensure_ascii: False allows non-ASCII characters (like é, ü, etc.)
        indent = 2 if args.pretty else None  # Pretty print uses 2-space indent
        json_output = json.dumps(output_data, indent=indent, ensure_ascii=False)
        
        # ----- Write output -----
        if args.output:
            # Output to file
            output_path = Path(args.output)
            
            # Open file for writing with UTF-8 encoding
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(json_output)
                f.write("\n")  # Add trailing newline (Unix convention)
            
            # Confirm file was written (unless quiet mode)
            if not args.quiet:
                print(f"Output written to {args.output}", file=sys.stderr)
        else:
            # Output to stdout (terminal)
            # This allows piping: python hl7_parser.py file.hl7 | jq .
            print(json_output)
        
        # ----- Success! Exit with code 0 -----
        sys.exit(0)
    
    # -------------------------------------------------------------------------
    # STEP 6: Error handling
    # -------------------------------------------------------------------------
    # Different exceptions get different error messages
    # All errors print to stderr and exit with code 1
    
    except HL7ValidationError as e:
        # Our custom exception for HL7 validation failures
        # Examples: wrong message type, missing required segments
        print(f"Validation Error: {e}", file=sys.stderr)
        sys.exit(1)
        
    except FileNotFoundError as e:
        # File doesn't exist (shouldn't happen since we check above, but just in case)
        print(f"File Error: {e}", file=sys.stderr)
        sys.exit(1)
        
    except json.JSONDecodeError as e:
        # JSON encoding error (rare, but possible with weird characters)
        print(f"JSON Error: {e}", file=sys.stderr)
        sys.exit(1)
        
    except Exception as e:
        # Catch-all for any unexpected errors
        # In production, you might want to log these differently
        print(f"Unexpected Error: {e}", file=sys.stderr)
        sys.exit(1)


# ============================================================================
# SCRIPT ENTRY POINT
# ============================================================================

# This is a Python idiom that checks if this file is being run directly
# (as opposed to being imported as a module)
#
# When you run: python hl7_parser.py input.hl7
#   __name__ is set to "__main__"
#   So main() is called
#
# When you import: from hl7_parser import main
#   __name__ is set to "hl7_parser"
#   So main() is NOT called automatically

if __name__ == "__main__":
    main()
