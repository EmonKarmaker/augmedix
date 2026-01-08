"""
HL7 Message Validators
======================

This module provides VALIDATION LOGIC for HL7 messages.
Before we try to parse a message, we check if it's valid.

Validation serves two purposes:
1. FAIL FAST: Catch problems early with clear error messages
2. DATA QUALITY: Ensure output is meaningful and complete

Types of Validation:
1. Message Type Validation: Is this an SIU^S12 message?
2. Structure Validation: Is the MSH segment well-formed?
3. Required Segments: Are MSH and SCH present?
4. Optional Segments: Warn (but don't fail) if PID/PV1 missing

Error Philosophy:
- FATAL ERRORS (raise exception): Problems that prevent parsing
  - Wrong message type (ADT instead of SIU)
  - Missing required segments (no MSH, no SCH)
  - Malformed structure (truncated MSH)
  
- WARNINGS (return messages): Missing optional data
  - No PID segment (patient data incomplete)
  - No PV1 segment (provider data incomplete)

Author: Emon Karmoker
"""

# ============================================================================
# IMPORTS
# ============================================================================

# Dict: Type hint for dictionary
# List: Type hint for list
from typing import Dict, List

# Import our utility functions for safe field access
from .utils import safe_get, safe_get_component


# ============================================================================
# CUSTOM EXCEPTION CLASSES
# These define special error types for HL7 validation
# ============================================================================

class HL7ValidationError(Exception):
    """
    Raised when HL7 message validation FAILS FATALLY.
    
    This exception indicates a CRITICAL error that prevents
    the message from being parsed at all. When this is raised,
    the parser cannot continue with this message.
    
    Examples of when this is raised:
    - Message type is not SIU^S12 (e.g., ADT^A01, ORU^R01)
    - Required MSH segment is missing
    - Required SCH segment is missing
    - MSH segment is truncated/malformed
    
    Usage:
        try:
            appointments = parse_hl7_file("file.hl7")
        except HL7ValidationError as e:
            print(f"Invalid HL7 message: {e}")
    
    Why use a custom exception?
    - Makes error handling more specific (can catch just HL7 errors)
    - Provides clear indication of what went wrong
    - Separates HL7 errors from other Python errors
    """
    
    # We don't need to add any code here
    # 'pass' means "do nothing" - just inherit from Exception
    pass


class HL7ParseWarning(Exception):
    """
    Raised for NON-FATAL parsing issues.
    
    These warnings indicate that some optional data is missing,
    but the message can still be parsed (with incomplete output).
    
    Examples:
    - PID segment missing (no patient information)
    - PV1 segment missing (no provider information)
    - Optional fields empty
    
    Note: Currently we return warning strings instead of raising
    this exception. It's here for future use or if callers want
    to handle warnings as exceptions.
    """
    pass


# ============================================================================
# MESSAGE TYPE VALIDATION
# Checks if the message is SIU^S12 (the only type we support)
# ============================================================================

def validate_message_type(msh_fields: List[str]) -> None:
    """
    Validate that the message type is SIU^S12.
    
    This parser ONLY supports SIU^S12 messages (New Appointment Booking).
    If someone tries to parse a different message type (like ADT^A01
    for patient admit, or ORU^R01 for lab results), we reject it
    immediately with a clear error message.
    
    Where is message type stored?
    MSH-9 (field index 8 after splitting) contains the message type.
    Format: MessageType^TriggerEvent^MessageStructure
    Example: SIU^S12^SIU_S12
    
    We only check the first two components:
    - MessageType: Should be "SIU" (Scheduling Information Unsolicited)
    - TriggerEvent: Should be "S12" (New Appointment Booking)
    
    Args:
        msh_fields: List of field values from the MSH segment
                    Result of splitting "MSH|^~\\&|..." by "|"
        
    Returns:
        None: Returns nothing if validation passes
        
    Raises:
        HL7ValidationError: If message type is not SIU^S12
            - If MessageType is not "SIU"
            - If TriggerEvent is not "S12"
            - If MSH-9 is missing entirely
    
    Example:
        >>> msh = ["MSH", "^~\\&", "HIS", "Hospital", "", "", "", "", "SIU^S12"]
        >>> validate_message_type(msh)  # Passes silently
        
        >>> msh_bad = ["MSH", "^~\\&", "HIS", "Hospital", "", "", "", "", "ADT^A01"]
        >>> validate_message_type(msh_bad)  # Raises HL7ValidationError
    """
    
    # -------------------------------------------------------------------------
    # STEP 1: Extract MSH-9 (Message Type field)
    # -------------------------------------------------------------------------
    # MSH-9 is at index 8 in the fields list
    # Remember: MSH is at index 0, MSH-1 is special (separator), so:
    #   Index 0: "MSH"
    #   Index 1: "^~\\&" (encoding chars - technically MSH-2)
    #   Index 2: Sending Application (MSH-3)
    #   ...
    #   Index 8: Message Type (MSH-9)
    
    msg_type_field = safe_get(msh_fields, 8)  # Get MSH-9, or "" if missing
    
    # Check if MSH-9 exists at all
    if not msg_type_field:
        raise HL7ValidationError("MSH-9 (Message Type) is missing")
    
    # -------------------------------------------------------------------------
    # STEP 2: Extract components from MSH-9
    # -------------------------------------------------------------------------
    # MSH-9 has format: MessageType^TriggerEvent^MessageStructure
    # Example: "SIU^S12^SIU_S12" or just "SIU^S12"
    # We need the first two components
    
    msg_type = safe_get_component(msg_type_field, 0)       # "SIU"
    trigger_event = safe_get_component(msg_type_field, 1)  # "S12"
    
    # -------------------------------------------------------------------------
    # STEP 3: Validate message type is "SIU"
    # -------------------------------------------------------------------------
    # SIU = Scheduling Information Unsolicited
    # Other types we DON'T support:
    #   ADT = Admit/Discharge/Transfer
    #   ORU = Observation Result
    #   ORM = Order Message
    #   etc.
    
    if msg_type != "SIU":
        raise HL7ValidationError(
            f"Expected SIU message type, got '{msg_type}'. "
            f"This parser only supports SIU (Scheduling Information Unsolicited) messages."
        )
    
    # -------------------------------------------------------------------------
    # STEP 4: Validate trigger event is "S12"
    # -------------------------------------------------------------------------
    # S12 = New Appointment Booking
    # Other SIU trigger events we DON'T support:
    #   S13 = Appointment Rescheduling
    #   S14 = Appointment Modification
    #   S15 = Appointment Cancellation
    #   S26 = Patient No-show
    #   etc.
    
    if trigger_event != "S12":
        raise HL7ValidationError(
            f"Expected S12 trigger event (New Appointment Booking), got '{trigger_event}'. "
            f"This parser only supports S12 (New Appointment Booking) events."
        )
    
    # If we get here, validation passed - return nothing
    # (In Python, functions return None by default)


# ============================================================================
# REQUIRED SEGMENTS VALIDATION
# Checks if MSH and SCH segments are present
# ============================================================================

def validate_required_segments(segments: Dict[str, List[List[str]]]) -> List[str]:
    """
    Validate that REQUIRED segments are present in the message.
    
    HL7 SIU^S12 messages have:
    
    REQUIRED segments (must be present, or we fail):
    - MSH: Message Header - contains message type, timestamps, etc.
    - SCH: Scheduling Activity Information - contains appointment details
    
    OPTIONAL segments (nice to have, warn if missing):
    - PID: Patient Identification - patient demographics
    - PV1: Patient Visit - provider and location info
    
    Why this split?
    - Without MSH, we can't validate what kind of message this is
    - Without SCH, we have no appointment to parse
    - Without PID/PV1, we still have an appointment, just incomplete
    
    Args:
        segments: Dictionary of parsed segments
                  Keys: segment types ("MSH", "PID", "SCH", "PV1")
                  Values: List of parsed segments (each a list of fields)
        
    Returns:
        List[str]: List of warning messages for missing OPTIONAL segments
                   Empty list if all optional segments are present
        
    Raises:
        HL7ValidationError: If REQUIRED segments (MSH, SCH) are missing
    
    Example:
        >>> segments = {"MSH": [[...]], "SCH": [[...]], "PID": [[...]]}
        >>> warnings = validate_required_segments(segments)
        >>> print(warnings)
        ['PV1 (Patient Visit) segment is missing - provider data will be incomplete']
    """
    
    # Create empty list to collect warning messages
    warnings = []
    
    # -------------------------------------------------------------------------
    # CHECK REQUIRED: MSH (Message Header)
    # -------------------------------------------------------------------------
    # MSH is ALWAYS required in any HL7 message
    # It's what makes it an HL7 message!
    
    if "MSH" not in segments:
        # This is a fatal error - raise exception
        raise HL7ValidationError(
            "MSH (Message Header) segment is required but missing. "
            "This is not a valid HL7 message."
        )
    
    # -------------------------------------------------------------------------
    # CHECK REQUIRED: SCH (Scheduling Activity Information)
    # -------------------------------------------------------------------------
    # SCH is required for SIU messages - it contains the appointment!
    # Without SCH, there's nothing to parse.
    
    if "SCH" not in segments:
        # This is a fatal error - raise exception
        raise HL7ValidationError(
            "SCH (Scheduling Activity Information) segment is required for SIU messages but missing. "
            "Cannot create an appointment without scheduling data."
        )
    
    # -------------------------------------------------------------------------
    # CHECK OPTIONAL: PID (Patient Identification)
    # -------------------------------------------------------------------------
    # PID contains patient demographics (name, DOB, gender)
    # It's optional because sometimes appointments are scheduled
    # before patient is registered, or for walk-ins
    
    if "PID" not in segments:
        # Add warning to list (don't raise exception)
        warnings.append(
            "PID (Patient Identification) segment is missing - "
            "patient data will be incomplete"
        )
    
    # -------------------------------------------------------------------------
    # CHECK OPTIONAL: PV1 (Patient Visit)
    # -------------------------------------------------------------------------
    # PV1 contains visit info including the attending provider
    # Optional because provider might not be assigned yet
    
    if "PV1" not in segments:
        # Add warning to list (don't raise exception)
        warnings.append(
            "PV1 (Patient Visit) segment is missing - "
            "provider data will be incomplete"
        )
    
    # Return list of warnings (may be empty if all optional segments present)
    return warnings


# ============================================================================
# MSH STRUCTURE VALIDATION
# Checks if MSH segment has enough fields to be valid
# ============================================================================

def validate_msh_structure(msh_fields: List[str]) -> None:
    """
    Validate the basic structure of the MSH segment.
    
    The MSH segment must have at least 9 fields to be useful.
    We need MSH-9 (Message Type) to validate what kind of message this is.
    
    Why 9 fields minimum?
    MSH structure:
        Index 0: "MSH" (segment identifier)
        Index 1: "^~\\&" (encoding characters, MSH-2)
        Index 2: Sending Application (MSH-3)
        Index 3: Sending Facility (MSH-4)
        Index 4: Receiving Application (MSH-5)
        Index 5: Receiving Facility (MSH-6)
        Index 6: Date/Time of Message (MSH-7)
        Index 7: Security (MSH-8)
        Index 8: Message Type (MSH-9) <-- We need this!
    
    A truncated MSH means something went wrong:
    - File was cut off during transmission
    - File is corrupted
    - It's not actually an HL7 message
    
    Args:
        msh_fields: List of field values from the MSH segment
        
    Returns:
        None: Returns nothing if validation passes
        
    Raises:
        HL7ValidationError: If MSH has fewer than 9 fields
    
    Example:
        >>> msh = ["MSH", "^~\\&", "HIS", "Hosp", "", "", "", "", "SIU^S12"]
        >>> validate_msh_structure(msh)  # Passes (9 fields)
        
        >>> msh_short = ["MSH", "^~\\&", "HIS"]
        >>> validate_msh_structure(msh_short)  # Raises error (only 3 fields)
    """
    
    # Check if we have at least 9 fields (indices 0-8)
    if len(msh_fields) < 9:
        # Provide helpful error message with actual vs expected
        raise HL7ValidationError(
            f"MSH segment is truncated. Expected at least 9 fields, got {len(msh_fields)}. "
            f"Cannot determine message type."
        )
    
    # If we reach here, structure is valid - return nothing
