"""
Utility Functions for HL7 Parsing
=================================

This module provides HELPER FUNCTIONS used throughout the parser.
These utilities handle common tasks that need to be done safely:

1. SAFE DATA ACCESS: Get values from lists without crashing
2. COMPONENT EXTRACTION: Parse nested HL7 field structures
3. TIMESTAMP CONVERSION: Convert HL7 dates to ISO 8601 format

Why "Safe" Functions?
---------------------
HL7 data is notoriously messy. Fields can be:
- Missing entirely
- Empty strings
- Shorter than expected (truncated)
- In unexpected formats

Rather than crashing on bad data, we use defensive programming:
- Always provide default values
- Wrap operations in try/except
- Never assume data is present or correct

This approach follows the principle: "Be liberal in what you accept"

Author: Emon Karmoker
"""

# ============================================================================
# IMPORTS
# ============================================================================

# datetime: Python's built-in date/time handling
# Used for parsing and formatting timestamps
from datetime import datetime

# List: Type hint for lists
# Optional: Type hint meaning "value OR None"
from typing import List, Optional


# ============================================================================
# SAFE LIST ACCESS FUNCTION
# The heart of our defensive programming approach
# ============================================================================

def safe_get(lst: List[str], index: int, default: str = "") -> str:
    """
    Safely get an element from a list by index.
    
    This function NEVER crashes, regardless of input.
    If anything goes wrong, it returns the default value.
    
    Why is this needed?
    -------------------
    Normal Python list access crashes if index is out of bounds:
        >>> my_list = ["a", "b"]
        >>> my_list[5]  # IndexError: list index out of range
    
    In HL7, fields are positional but may be missing:
        PID|1||P12345|||Doe^John||19850210|M
                       ^^^ 
        Empty fields mean shorter list after splitting!
    
    This function handles:
    - Index out of bounds (list too short)
    - None list (no data at all)
    - Empty string values (treat as missing)
    
    Args:
        lst: The list to access
             Can be None, empty, or contain strings
             
        index: The index (position) to retrieve
               0-based: first element is index 0
               
        default: Value to return if access fails or value is empty
                 Default is "" (empty string)
        
    Returns:
        str: The value at the specified index, OR
             The default value if:
             - lst is None
             - index is >= len(lst) (out of bounds)
             - value at index is empty/falsy
             - Any exception occurs
    
    Examples:
        >>> lst = ["a", "b", "c"]
        
        # Normal access works fine
        >>> safe_get(lst, 0)
        'a'
        >>> safe_get(lst, 2)
        'c'
        
        # Out of bounds returns default
        >>> safe_get(lst, 10)
        ''
        >>> safe_get(lst, 10, "N/A")
        'N/A'
        
        # None list returns default
        >>> safe_get(None, 0)
        ''
        
        # Empty value returns default
        >>> safe_get(["a", "", "c"], 1)
        ''
    """
    
    # Wrap everything in try/except to catch ANY possible error
    try:
        # Check if the list is None (no data at all)
        if lst is None:
            return default
        
        # Check if index is within bounds
        # If index < len(lst), access the list
        # Otherwise, use the default
        #
        # This is a "conditional expression" (ternary operator):
        # value = A if condition else B
        # Same as: if condition: value = A else: value = B
        value = lst[index] if index < len(lst) else default
        
        # Check if the retrieved value is "truthy"
        # In Python, empty string "" is "falsy"
        # If value is empty/None/0, use default instead
        #
        # This handles cases where the field exists but is empty:
        # "PID|1||P12345"  ->  ["PID", "1", "", "P12345"]
        #                            Index 2 is "" (empty)
        return value if value else default
        
    except (IndexError, TypeError):
        # IndexError: Should be caught by our bounds check, but just in case
        # TypeError: If lst is not actually a list (e.g., an integer)
        return default


# ============================================================================
# SAFE COMPONENT EXTRACTION FUNCTION
# Parses nested structure within HL7 fields
# ============================================================================

def safe_get_component(field: str, index: int, separator: str = "^") -> str:
    """
    Safely extract a component from an HL7 field.
    
    HL7 fields can contain multiple COMPONENTS separated by ^ (caret).
    This is a nested structure within a field.
    
    Example: Patient Name in PID-5
        Field value: "Doe^John^Michael"
        Components:
            Index 0: "Doe" (Family/Last name)
            Index 1: "John" (Given/First name)
            Index 2: "Michael" (Middle name)
    
    Example: Provider in PV1-7
        Field value: "D67890^Smith^Jane^Dr.^^^MD"
        Components:
            Index 0: "D67890" (ID)
            Index 1: "Smith" (Last name)
            Index 2: "Jane" (First name)
            Index 3: "Dr." (Prefix - empty here)
            Index 4: "" (empty)
            Index 5: "" (empty)
            Index 6: "MD" (Degree)
    
    This function safely extracts any component from such fields.
    
    Args:
        field: The field value containing components
               May be empty string or None
               Example: "Doe^John^Michael"
               
        index: The component index to extract (0-based)
               Example: 0 for "Doe", 1 for "John"
               
        separator: The component separator character
                   Default is "^" (standard HL7)
                   Can be changed if message uses different separator
        
    Returns:
        str: The component value at the specified index
             Returns "" if:
             - field is empty/None
             - index is out of bounds
             - component is empty
    
    Examples:
        >>> safe_get_component("Doe^John^Michael", 0)
        'Doe'
        >>> safe_get_component("Doe^John^Michael", 1)
        'John'
        >>> safe_get_component("Doe^John^Michael", 5)  # Out of bounds
        ''
        >>> safe_get_component("", 0)  # Empty field
        ''
        >>> safe_get_component("JustOneValue", 0)  # No separator
        'JustOneValue'
    """
    
    # First, check if field has any content
    # In Python, empty string and None are "falsy"
    if not field:
        return ""
    
    # Split the field by the component separator
    # "Doe^John^Michael".split("^") -> ["Doe", "John", "Michael"]
    components = field.split(separator)
    
    # Use safe_get to retrieve the component (handles out of bounds)
    return safe_get(components, index)


# ============================================================================
# TIMESTAMP CONVERSION FUNCTION
# Converts HL7 timestamps to ISO 8601 format
# ============================================================================

def parse_hl7_timestamp(ts: str) -> Optional[str]:
    """
    Convert HL7 timestamp to ISO 8601 format.
    
    HL7 uses a compact timestamp format that's not human-readable:
        YYYYMMDD       - Just date: 20250502
        YYYYMMDDHHmm   - Date + time (no seconds): 202505021300
        YYYYMMDDHHmmss - Full precision: 20250502130045
    
    Modern systems prefer ISO 8601 format:
        YYYY-MM-DD              - Just date: 2025-05-02
        YYYY-MM-DDTHH:MM:SSZ    - Full datetime: 2025-05-02T13:00:45Z
    
    Why convert?
    - ISO 8601 is human-readable
    - JSON/APIs expect ISO 8601
    - JavaScript Date() understands ISO 8601
    - Databases like ISO 8601
    
    This function handles various HL7 timestamp formats:
    
    Format 1: YYYYMMDD (8 chars) - Date only
        Input:  "20250502"
        Output: "2025-05-02"
    
    Format 2: YYYYMMDDHHmm (12 chars) - Date + time, no seconds
        Input:  "202505021300"
        Output: "2025-05-02T13:00:00Z"
    
    Format 3: YYYYMMDDHHmmss (14+ chars) - Full timestamp
        Input:  "20250502130045"
        Output: "2025-05-02T13:00:45Z"
    
    Also handles:
    - Milliseconds: "20250502130045.123" -> ignore .123
    - Timezone suffixes: "20250502130045+0500" -> ignore +0500
    
    Args:
        ts: HL7 timestamp string
            May be empty, None, or various lengths
        
    Returns:
        Optional[str]: ISO 8601 formatted string, or None if empty/invalid
        
        Return formats:
        - "YYYY-MM-DD" for date-only input
        - "YYYY-MM-DDTHH:MM:SSZ" for datetime input
        - None for empty input
        - Original string if format is unrecognized
    
    Examples:
        # Date only (8 chars)
        >>> parse_hl7_timestamp("20250502")
        '2025-05-02'
        
        # Date + time, no seconds (12 chars)
        >>> parse_hl7_timestamp("202505021300")
        '2025-05-02T13:00:00Z'
        
        # Full timestamp (14 chars)
        >>> parse_hl7_timestamp("20250502130045")
        '2025-05-02T13:00:45Z'
        
        # With milliseconds (ignored)
        >>> parse_hl7_timestamp("20250502130045.123")
        '2025-05-02T13:00:45Z'
        
        # Empty input
        >>> parse_hl7_timestamp("")
        None
        >>> parse_hl7_timestamp(None)
        None
    """
    
    # -------------------------------------------------------------------------
    # STEP 1: Handle empty/None input
    # -------------------------------------------------------------------------
    # Return None for missing timestamps (not an error, just no data)
    if not ts:
        return None
    
    # -------------------------------------------------------------------------
    # STEP 2: Clean up the timestamp
    # -------------------------------------------------------------------------
    # Remove timezone suffix and milliseconds for simpler parsing
    
    # Handle timezone: "20250502130045+0500" or "20250502130045-0500"
    # We split on + or - (but only if it's after the 8th character)
    # This is a simplified approach; we take the first part before +/-
    if len(ts) > 8:
        ts_clean = ts.split("+")[0].split("-")[0]
    else:
        ts_clean = ts
    
    # Handle milliseconds: "20250502130045.123"
    # Split on "." and take the first part
    ts_clean = ts_clean.split(".")[0]
    
    # -------------------------------------------------------------------------
    # STEP 3: Parse based on length
    # -------------------------------------------------------------------------
    # Different lengths indicate different timestamp formats
    
    try:
        # ----- Format 1: YYYYMMDD (8 characters) -----
        # Just a date, no time component
        if len(ts_clean) == 8:
            # Use datetime.strptime to parse the string
            # "%Y%m%d" means: 4-digit year, 2-digit month, 2-digit day
            dt = datetime.strptime(ts_clean, "%Y%m%d")
            
            # Format as ISO 8601 date: YYYY-MM-DD
            return dt.strftime("%Y-%m-%d")
        
        # ----- Format 2: YYYYMMDDHHmm (12 characters) -----
        # Date with hours and minutes, no seconds
        elif len(ts_clean) == 12:
            # "%Y%m%d%H%M" means: year, month, day, hour, minute
            dt = datetime.strptime(ts_clean, "%Y%m%d%H%M")
            
            # Format as ISO 8601 datetime with zero seconds
            # The "Z" at the end indicates UTC timezone
            return dt.strftime("%Y-%m-%dT%H:%M:00Z")
        
        # ----- Format 3: YYYYMMDDHHmmss (14+ characters) -----
        # Full timestamp with seconds
        elif len(ts_clean) >= 14:
            # Take only first 14 characters (ignore any extra)
            # "%Y%m%d%H%M%S" means: year, month, day, hour, minute, second
            dt = datetime.strptime(ts_clean[:14], "%Y%m%d%H%M%S")
            
            # Format as full ISO 8601 datetime
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        
        else:
            # ----- Unrecognized format -----
            # Length doesn't match any known format
            # Return original string rather than crashing
            return ts
            
    except ValueError:
        # ----- Parsing failed -----
        # datetime.strptime raises ValueError for invalid dates
        # (e.g., month 13, day 32, non-numeric characters)
        # Return original string rather than crashing
        return ts
