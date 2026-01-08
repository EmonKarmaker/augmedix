"""
HL7 SIU Appointment Parser - Main Package Entry Point
=====================================================

This file serves as the PUBLIC API for the HL7 parser package.
When someone imports 'from src import parse_hl7_file', this file controls
what they can access.

The parser converts HL7 v2.x SIU^S12 messages (healthcare scheduling format)
into clean, structured JSON that modern applications can easily use.

HL7 = Health Level Seven (healthcare data exchange standard)
SIU = Scheduling Information Unsolicited (appointment messages)
S12 = New Appointment Booking (trigger event type)

Usage Example:
    from src import parse_hl7_file, HL7ValidationError
    
    try:
        # Parse an HL7 file and get list of appointments
        appointments = parse_hl7_file("path/to/file.hl7")
        
        # Each appointment can be converted to a dictionary (for JSON)
        for apt in appointments:
            print(apt.to_dict())
    except HL7ValidationError as e:
        # Handle validation errors (wrong message type, missing data, etc.)
        print(f"Validation error: {e}")

Author: Emon Karmoker
"""

# ============================================================================
# IMPORTS - Bringing in tools from Python and our other modules
# ============================================================================

# 'List' is a type hint - tells developers this function returns a list
from typing import List

# 'sys' provides access to system-specific functions like stderr for warnings
import sys

# Import low-level parsing functions from our parser module
# These handle reading files and breaking HL7 messages into pieces
from .parser import read_hl7_file, split_messages, parse_message

# Import validation functions and custom exception classes
# These check if HL7 messages are valid before we try to parse them
from .validators import (
    validate_message_type,      # Checks if message is SIU^S12
    validate_required_segments, # Checks if MSH, SCH segments exist
    validate_msh_structure,     # Checks if MSH segment has enough fields
    HL7ValidationError,         # Exception for fatal validation errors
    HL7ParseWarning,            # Exception for non-fatal warnings
)

# Import the transformer that converts parsed data into structured objects
from .transformers import transform_message

# Import our data model classes (the output structures)
from .models import Appointment, Patient, Provider


# ============================================================================
# MAIN FUNCTION: parse_hl7_file
# This is the PRIMARY entry point that users will call
# ============================================================================

def parse_hl7_file(file_path: str, verbose: bool = True) -> List[Appointment]:
    """
    Parse an HL7 file and return a list of Appointment objects.
    
    This is the MAIN ENTRY POINT for the parser. It orchestrates the entire
    parsing pipeline:
    
    1. READ: Load file from disk
    2. SPLIT: Separate multiple messages (if present)
    3. PARSE: Break each message into segments and fields
    4. VALIDATE: Check message type and required segments
    5. TRANSFORM: Convert parsed data into Appointment objects
    
    Args:
        file_path: Path to the .hl7 file on disk
                   Example: "data/appointments.hl7"
        
        verbose: If True (default), print warnings to stderr
                 Set to False to suppress warning messages
                 Errors will still be raised regardless
        
    Returns:
        List[Appointment]: A list of Appointment objects, one for each 
                          valid SIU^S12 message found in the file.
                          
        If the file contains one message, you get a list with one item.
        If the file contains multiple messages, you get multiple items.
        
    Raises:
        HL7ValidationError: If message validation fails. This happens when:
            - Message type is not SIU^S12 (e.g., ADT^A01)
            - Required segments (MSH, SCH) are missing
            - MSH segment is malformed/truncated
            
        FileNotFoundError: If the specified file doesn't exist
        
        IOError: If the file cannot be read (permissions, encoding issues)
        
    Example:
        >>> appointments = parse_hl7_file("appointment.hl7")
        >>> print(len(appointments))  # Number of appointments found
        1
        >>> print(appointments[0].to_dict())
        {'appointment_id': '123456', 'appointment_datetime': '2025-05-02T13:00:00Z', ...}
    """
    
    # -------------------------------------------------------------------------
    # STEP 1: READ - Load the file content from disk
    # -------------------------------------------------------------------------
    # This reads the entire file into memory as a string
    # The file should be UTF-8 encoded (standard for HL7 v2.x)
    content = read_hl7_file(file_path)
    
    # -------------------------------------------------------------------------
    # STEP 2: SPLIT - Separate multiple messages
    # -------------------------------------------------------------------------
    # A single HL7 file might contain multiple messages concatenated together
    # Each message starts with "MSH|" - we split on that marker
    # Result: List of individual message strings
    messages = split_messages(content)
    
    # Check if we found any messages at all
    # An empty file or file without MSH segments is invalid
    if not messages:
        raise HL7ValidationError("No HL7 messages found in file")
    
    # -------------------------------------------------------------------------
    # STEP 3-5: Process each message individually
    # -------------------------------------------------------------------------
    # We create an empty list to collect successfully parsed appointments
    appointments = []
    
    # enumerate() gives us both the index (i) and the message
    # start=1 means we count from 1 (for human-friendly error messages)
    for i, message in enumerate(messages, start=1):
        try:
            # -----------------------------------------------------------------
            # STEP 3: PARSE - Break message into segments and fields
            # -----------------------------------------------------------------
            # parse_message() takes a string like:
            #   "MSH|...\rPID|...\rSCH|...\rPV1|..."
            # And returns a dictionary like:
            #   {"MSH": [[field0, field1, ...]], "PID": [[...]], "SCH": [[...]], ...}
            segments = parse_message(message)
            
            # -----------------------------------------------------------------
            # STEP 4: VALIDATE - Check message structure and type
            # -----------------------------------------------------------------
            # First, check if MSH segment exists and extract it
            msh_segments = segments.get("MSH", [])  # Get MSH or empty list
            
            if msh_segments:
                # msh_segments[0] is the first (and usually only) MSH segment
                # It's a list of field values
                
                # Check MSH has enough fields to be valid
                # MSH needs at least 9 fields to have the message type
                validate_msh_structure(msh_segments[0])
                
                # Check that message type is SIU^S12
                # This will raise HL7ValidationError if it's not
                validate_message_type(msh_segments[0])
            else:
                # No MSH segment found - this is not a valid HL7 message
                raise HL7ValidationError("MSH segment not found")
            
            # Check for required and optional segments
            # Returns list of warning strings for missing optional segments
            # Raises HL7ValidationError if required segments missing
            warnings = validate_required_segments(segments)
            
            # -----------------------------------------------------------------
            # PRINT WARNINGS (if verbose mode is on)
            # -----------------------------------------------------------------
            # Warnings are for missing OPTIONAL segments (PID, PV1)
            # These don't stop parsing but result in incomplete data
            if verbose and warnings:
                for warning in warnings:
                    # Print to stderr (standard error) not stdout
                    # This separates warnings from actual output
                    print(f"Warning (message {i}): {warning}", file=sys.stderr)
            
            # -----------------------------------------------------------------
            # STEP 5: TRANSFORM - Convert to Appointment object
            # -----------------------------------------------------------------
            # transform_message() extracts data from segments and creates
            # a clean Appointment object with Patient, Provider, etc.
            appointment = transform_message(segments)
            
            # Add successfully parsed appointment to our list
            appointments.append(appointment)
            
        except HL7ValidationError as e:
            # -----------------------------------------------------------------
            # ERROR HANDLING: Re-raise with context
            # -----------------------------------------------------------------
            # If validation fails, we add the message number to the error
            # This helps users identify which message in a multi-message file failed
            raise HL7ValidationError(f"Message {i}: {e}") from e
    
    # Return all successfully parsed appointments
    return appointments


# ============================================================================
# ALTERNATIVE FUNCTION: parse_hl7_string
# Same as parse_hl7_file but takes string input instead of file path
# ============================================================================

def parse_hl7_string(content: str, verbose: bool = True) -> List[Appointment]:
    """
    Parse HL7 content from a string (instead of a file).
    
    This function is identical to parse_hl7_file() except it takes
    the HL7 content directly as a string. Useful for:
    
    - Unit testing (pass test data directly)
    - Processing HL7 from network/API sources
    - Processing HL7 from databases
    - Any non-file source
    
    Args:
        content: HL7 message content as a string
                 Can contain one or multiple messages
        
        verbose: If True, print warnings to stderr
        
    Returns:
        List[Appointment]: Parsed appointment objects
        
    Raises:
        HL7ValidationError: If message validation fails
        
    Example:
        >>> hl7_data = "MSH|^~\\&|...\rPID|...\rSCH|..."
        >>> appointments = parse_hl7_string(hl7_data)
    """
    
    # Split string content into individual messages
    messages = split_messages(content)
    
    # Validate we have at least one message
    if not messages:
        raise HL7ValidationError("No HL7 messages found in content")
    
    # Create empty list for results
    appointments = []
    
    # Process each message (same logic as parse_hl7_file)
    for i, message in enumerate(messages, start=1):
        try:
            # Parse message into segments
            segments = parse_message(message)
            
            # Validate MSH segment
            msh_segments = segments.get("MSH", [])
            if msh_segments:
                validate_msh_structure(msh_segments[0])
                validate_message_type(msh_segments[0])
            else:
                raise HL7ValidationError("MSH segment not found")
            
            # Validate required segments and collect warnings
            warnings = validate_required_segments(segments)
            
            # Print warnings if verbose
            if verbose and warnings:
                for warning in warnings:
                    print(f"Warning (message {i}): {warning}", file=sys.stderr)
            
            # Transform to Appointment object
            appointment = transform_message(segments)
            appointments.append(appointment)
            
        except HL7ValidationError as e:
            # Add message number to error for context
            raise HL7ValidationError(f"Message {i}: {e}") from e
    
    return appointments


# ============================================================================
# PUBLIC API DEFINITION
# __all__ controls what gets exported when someone does "from src import *"
# ============================================================================

__all__ = [
    # ----- Main Functions -----
    # These are the primary entry points users will call
    "parse_hl7_file",    # Parse from file path
    "parse_hl7_string",  # Parse from string
    
    # ----- Data Models -----
    # These are the output types users will work with
    "Appointment",  # Main output: contains appointment details
    "Patient",      # Patient information (from PID segment)
    "Provider",     # Provider/doctor information (from PV1 segment)
    
    # ----- Exceptions -----
    # These are the errors users might need to catch
    "HL7ValidationError",  # Fatal errors (wrong type, missing required data)
    "HL7ParseWarning",     # Non-fatal warnings (missing optional data)
]
