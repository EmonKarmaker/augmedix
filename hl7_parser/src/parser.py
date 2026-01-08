"""
Core HL7 Parsing Logic
======================

This module handles the LOW-LEVEL parsing of HL7 messages.
Think of it as the "text processing" layer that breaks apart
the raw HL7 format into pieces we can work with.

Responsibilities:
1. FILE I/O: Reading HL7 files from disk
2. MESSAGE SPLITTING: Separating multiple messages in one file
3. SEGMENT PARSING: Breaking messages into segments (MSH, PID, SCH, etc.)
4. FIELD EXTRACTION: Splitting segments into individual fields

HL7 v2.x Message Structure Reminder:
    Message
    └── Segments (lines, separated by \\r)
        └── Fields (separated by |)
            └── Components (separated by ^)
                └── Subcomponents (separated by &)

Example HL7 Message:
    MSH|^~\\&|HIS|Hospital|Scheduler|Clinic|20250502130000||SIU^S12|MSG001|P|2.5
    PID|1||P12345^^^Hospital^MR||Doe^John^Michael||19850210|M
    SCH|123456|...
    PV1|1|O|...

Author: Emon Karmoker
"""

# ============================================================================
# IMPORTS
# ============================================================================

# List: Type hint for a list (e.g., List[str] = list of strings)
# Dict: Type hint for a dictionary (e.g., Dict[str, int] = str keys, int values)
# Tuple: Type hint for a tuple (e.g., Tuple[str, str] = two strings)
from typing import List, Dict, Tuple

# Import our safe_get utility for defensive field access
from .utils import safe_get


# ============================================================================
# FILE I/O FUNCTION
# Reads HL7 file content from disk
# ============================================================================

def read_hl7_file(file_path: str) -> str:
    """
    Read HL7 file content from disk.
    
    This function simply reads the entire file into memory as a string.
    HL7 files are typically small (a few KB), so this is safe.
    
    Args:
        file_path: Path to the .hl7 file
                   Can be absolute: "/home/user/data/file.hl7"
                   Or relative: "data/file.hl7"
        
    Returns:
        str: The entire file contents as a single string
        
    Raises:
        FileNotFoundError: If the file doesn't exist at the specified path
        IOError: If the file exists but cannot be read (permissions, etc.)
        UnicodeDecodeError: If the file isn't valid UTF-8
    
    Example:
        >>> content = read_hl7_file("appointment.hl7")
        >>> print(content[:50])  # First 50 characters
        MSH|^~\\&|HIS|Hospital|Scheduler|Clinic|20250502...
    """
    
    # 'with' statement ensures file is properly closed after reading
    # Even if an error occurs, the file will be closed
    # 
    # open() parameters:
    #   file_path: path to the file
    #   "r": read mode (not write)
    #   encoding="utf-8": interpret bytes as UTF-8 text
    with open(file_path, "r", encoding="utf-8") as f:
        # f.read() reads the entire file at once and returns a string
        return f.read()


# ============================================================================
# MESSAGE SPLITTING FUNCTION
# Separates multiple HL7 messages in a single file
# ============================================================================

def split_messages(content: str) -> List[str]:
    """
    Split file content into individual HL7 messages.
    
    HL7 files may contain MULTIPLE messages concatenated together.
    Each message starts with an MSH (Message Header) segment.
    This function finds all MSH segments and splits accordingly.
    
    Why might a file have multiple messages?
    - Batch processing: A hospital might export all day's appointments
    - Queued messages: Integration engine might batch messages together
    - Archive files: Historical data might be stored together
    
    Args:
        content: Raw file content (may have Windows \\r\\n or Unix \\n line endings)
        
    Returns:
        List[str]: List of individual message strings
                   Each string is a complete HL7 message starting with "MSH|"
    
    Example:
        >>> content = "MSH|...|\\rPID|...\\rMSH|...|\\rPID|..."
        >>> messages = split_messages(content)
        >>> len(messages)
        2
        >>> messages[0].startswith("MSH|")
        True
    """
    
    # -------------------------------------------------------------------------
    # STEP 1: Normalize line endings
    # -------------------------------------------------------------------------
    # HL7 standard uses \\r (carriage return) as the segment terminator
    # But files might have:
    #   - Windows line endings: \\r\\n (carriage return + newline)
    #   - Unix line endings: \\n (just newline)
    #   - Mac classic: \\r (just carriage return)
    #
    # We convert everything to \\r for consistent processing
    
    content = content.replace("\r\n", "\r")  # Windows -> HL7 standard
    content = content.replace("\n", "\r")    # Unix -> HL7 standard
    
    # -------------------------------------------------------------------------
    # STEP 2: Split by MSH marker
    # -------------------------------------------------------------------------
    # "MSH|" marks the start of every HL7 message
    # By splitting on this, we get the content AFTER each "MSH|"
    # 
    # Example: "MSH|abc\rMSH|def" splits into ["", "abc\r", "def"]
    #          Note: first element is empty (before first MSH)
    
    parts = content.split("MSH|")
    
    # -------------------------------------------------------------------------
    # STEP 3: Reconstruct messages with MSH prefix
    # -------------------------------------------------------------------------
    # We need to add "MSH|" back to each part (since split() removes it)
    # We also filter out empty parts
    
    messages = []  # Create empty list to collect results
    
    for part in parts:
        # strip() removes leading/trailing whitespace
        part = part.strip()
        
        # Only process non-empty parts
        if part:
            # Add "MSH|" back to the beginning
            # This reconstructs the complete message
            messages.append("MSH|" + part)
    
    # Return list of complete messages
    return messages


# ============================================================================
# ENCODING CHARACTERS EXTRACTION
# Gets the special characters used in this message
# ============================================================================

def get_encoding_characters(msh_segment: str) -> Tuple[str, str, str, str]:
    """
    Extract encoding characters from the MSH segment.
    
    HL7 uses special characters as delimiters. While there are standard
    defaults, the MSH segment explicitly declares what characters are used.
    This allows messages to use different separators if needed.
    
    MSH Structure (first part):
        MSH|^~\\&|...
        ^^^
        |||
        ||+-- MSH-2: Encoding characters (^~\\&)
        |+--- Position 3: This IS the field separator (|)
        +---- MSH (segment type)
    
    Standard Encoding Characters (MSH-2):
        Position 0: ^ = Component separator (separates parts within a field)
        Position 1: ~ = Repetition separator (for repeating fields)
        Position 2: \\ = Escape character (for special chars in data)
        Position 3: & = Subcomponent separator (rarely used)
    
    Args:
        msh_segment: The complete MSH segment string
                     Example: "MSH|^~\\&|HIS|Hospital|..."
        
    Returns:
        Tuple of 4 strings: (field_sep, component_sep, repetition_sep, escape_char)
        Defaults to ("|", "^", "~", "\\") if not found
    
    Example:
        >>> msh = "MSH|^~\\&|HIS|Hospital|Scheduler|Clinic|202505021300||SIU^S12"
        >>> field_sep, comp_sep, rep_sep, esc = get_encoding_characters(msh)
        >>> print(field_sep, comp_sep, rep_sep, esc)
        | ^ ~ \\
    """
    
    # -------------------------------------------------------------------------
    # MSH-1: Field Separator (the character at position 3)
    # -------------------------------------------------------------------------
    # MSH-1 is special: it's not a separate field, it's the character
    # immediately after "MSH" that DEFINES how to split fields.
    # Usually this is | (pipe)
    #
    # "MSH|^~\\&|..."
    #     ^
    #     Position 3 (0-indexed: M=0, S=1, H=2, |=3)
    
    # Safety check: make sure string is long enough
    field_sep = msh_segment[3] if len(msh_segment) > 3 else "|"
    
    # -------------------------------------------------------------------------
    # MSH-2: Encoding Characters (component, repetition, escape, subcomponent)
    # -------------------------------------------------------------------------
    # Split the MSH segment by the field separator we just found
    parts = msh_segment.split(field_sep)
    
    # MSH-2 is at index 1 in the parts list
    # (Remember: MSH-1 IS the separator, so indexing is offset)
    # Use safe_get to avoid IndexError if parts is too short
    encoding_chars = safe_get(parts, 1, "^~\\&")  # Default: ^~\&
    
    # Extract each encoding character from MSH-2
    # Position 0: Component separator (default: ^)
    component_sep = encoding_chars[0] if len(encoding_chars) > 0 else "^"
    
    # Position 1: Repetition separator (default: ~)
    repetition_sep = encoding_chars[1] if len(encoding_chars) > 1 else "~"
    
    # Position 2: Escape character (default: \)
    escape_char = encoding_chars[2] if len(encoding_chars) > 2 else "\\"
    
    # Return all four encoding characters as a tuple
    return field_sep, component_sep, repetition_sep, escape_char


# ============================================================================
# SEGMENT PARSING FUNCTION
# Splits a single segment into its fields
# ============================================================================

def parse_segment(segment: str, field_sep: str = "|") -> List[str]:
    """
    Parse a single HL7 segment into its constituent fields.
    
    Each segment is a pipe-delimited line. This function simply
    splits on the pipe character to extract individual fields.
    
    Segment Example:
        PID|1||P12345^^^Hospital^MR||Doe^John^Michael||19850210|M
        ^^^
        |||
        ||+-- PID-2: "" (empty)
        |+--- PID-1: "1"
        +---- PID (segment type, index 0)
    
    Args:
        segment: A single HL7 segment string
                 Example: "PID|1||P12345^^^Hospital^MR||Doe^John"
        
        field_sep: The field separator character (default: "|")
                   Should match what was declared in MSH-1
        
    Returns:
        List[str]: List of field values
                   Index 0 is the segment type (e.g., "PID")
                   Index 1+ are the actual field values
    
    Example:
        >>> segment = "PID|1||P12345"
        >>> fields = parse_segment(segment)
        >>> fields[0]  # Segment type
        'PID'
        >>> fields[1]  # PID-1
        '1'
        >>> fields[2]  # PID-2 (empty)
        ''
        >>> fields[3]  # PID-3
        'P12345'
    """
    
    # split() breaks string into list wherever it finds the separator
    # "A|B|C".split("|") -> ["A", "B", "C"]
    return segment.split(field_sep)


# ============================================================================
# MESSAGE PARSING FUNCTION
# Main parsing function - converts message string to structured dictionary
# ============================================================================

def parse_message(message: str) -> Dict[str, List[List[str]]]:
    """
    Parse a complete HL7 message into a structured dictionary.
    
    This is the MAIN PARSING FUNCTION that converts a raw HL7 message
    string into a structured format we can work with.
    
    The function:
    1. Splits the message into lines (segments)
    2. Extracts encoding characters from MSH
    3. Parses each segment into fields
    4. Groups segments by type in a dictionary
    
    Args:
        message: Complete HL7 message string
                 May contain multiple segments separated by \\r
        
    Returns:
        Dictionary where:
            - Key: Segment type code (e.g., "MSH", "PID", "SCH", "PV1")
            - Value: List of parsed segments (each is a list of field values)
        
        Structure: Dict[str, List[List[str]]]
        
        Why List of Lists?
        - Some segments can repeat (e.g., multiple diagnoses)
        - We store all occurrences of each segment type
        - Each occurrence is a list of field values
        
    Example:
        >>> message = "MSH|^~\\&|HIS|...\rPID|1||P12345...\rSCH|..."
        >>> segments = parse_message(message)
        >>> segments.keys()
        dict_keys(['MSH', 'PID', 'SCH'])
        >>> segments['MSH'][0][0]  # First MSH, first field
        'MSH'
        >>> segments['PID'][0][3]  # First PID, field 3 (Patient ID)
        'P12345...'
    """
    
    # -------------------------------------------------------------------------
    # STEP 1: Split message into lines (segments)
    # -------------------------------------------------------------------------
    # Normalize line endings first (same as in split_messages)
    # Then split on \\r to get individual segments
    
    lines = message.replace("\r\n", "\r").replace("\n", "\r").split("\r")
    
    # -------------------------------------------------------------------------
    # STEP 2: Get encoding characters from MSH segment
    # -------------------------------------------------------------------------
    # The first line should be the MSH segment
    # We need to know the field separator before we can parse other segments
    
    first_line = lines[0] if lines else ""  # Get first line, or empty string
    
    # Extract all encoding characters
    # We only use field_sep and component_sep in this function
    field_sep, component_sep, _, _ = get_encoding_characters(first_line)
    
    # -------------------------------------------------------------------------
    # STEP 3: Create dictionary to store parsed segments
    # -------------------------------------------------------------------------
    # We use type annotation for clarity:
    # Dict[str, List[List[str]]] means:
    #   - Keys are strings (segment types like "MSH", "PID")
    #   - Values are lists of lists of strings (parsed fields)
    
    segments: Dict[str, List[List[str]]] = {}
    
    # -------------------------------------------------------------------------
    # STEP 4: Process each line (segment)
    # -------------------------------------------------------------------------
    
    for line in lines:
        # Clean up the line - remove leading/trailing whitespace
        line = line.strip()
        
        # Skip empty lines (can occur between segments or at end of file)
        if not line:
            continue
        
        # Extract segment type (first 3 characters)
        # MSH|... -> "MSH"
        # PID|... -> "PID"
        # SCH|... -> "SCH"
        segment_type = line[:3]
        
        # Parse segment into individual fields
        # "PID|1||P12345" -> ["PID", "1", "", "P12345"]
        fields = parse_segment(line, field_sep)
        
        # ---------------------------------------------------------------------
        # STEP 5: Store in dictionary
        # ---------------------------------------------------------------------
        # We need to handle the case where this segment type hasn't been
        # seen before (create new list) vs. already exists (append to list)
        
        if segment_type not in segments:
            # First time seeing this segment type - create empty list
            segments[segment_type] = []
        
        # Append this segment's fields to the list for this type
        # This handles repeating segments (e.g., multiple NTE notes)
        segments[segment_type].append(fields)
    
    # Return the complete dictionary of parsed segments
    return segments
