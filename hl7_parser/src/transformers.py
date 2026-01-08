"""
HL7 to Domain Model Transformers
================================

This module TRANSFORMS parsed HL7 segments into clean domain objects.
It's the "translation layer" that converts cryptic HL7 data into
meaningful Python objects (Patient, Provider, Appointment).

Think of it like a translator:
- Input: Raw HL7 data (parsed into lists of fields)
- Output: Clean Python objects with named attributes

Transformation Process:
1. extract_patient():     PID fields -> Patient object
2. extract_provider():    PV1 fields -> Provider object
3. extract_appointment(): SCH fields -> appointment details dict
4. transform_message():   All segments -> Appointment object

HL7 Field Reference (what we extract):
--------------------------------------
PID (Patient Identification):
    PID-3:  Patient ID
    PID-5:  Patient Name (Last^First^Middle)
    PID-7:  Date of Birth
    PID-8:  Gender

PV1 (Patient Visit):
    PV1-3:  Patient Location (fallback)
    PV1-7:  Attending Doctor (ID^Last^First^Middle^Suffix^Prefix^Degree)

SCH (Scheduling Activity):
    SCH-1:  Placer Appointment ID
    SCH-2:  Filler Appointment ID (fallback)
    SCH-7:  Appointment Reason
    SCH-11: Timing/Duration
    SCH-22: Location

Author: Emon Karmoker
"""

# ============================================================================
# IMPORTS
# ============================================================================

# Dict: Dictionary type hint
# List: List type hint
# Optional: "Value or None" type hint
from typing import Dict, List, Optional

# Import our domain model classes
from .models import Appointment, Patient, Provider

# Import utility functions for safe field access
from .utils import safe_get, safe_get_component, parse_hl7_timestamp


# ============================================================================
# PATIENT EXTRACTION FUNCTION
# Converts PID segment fields into a Patient object
# ============================================================================

def extract_patient(pid_fields: List[str]) -> Patient:
    """
    Extract patient information from PID segment fields.
    
    PID = Patient IDentification segment
    Contains demographic information about the patient.
    
    Field Mapping (what we extract from where):
    ------------------------------------------
    PID-3 (index 3): Patient Identifier List
        Format: ID^^^AssigningAuthority^IdentifierType
        Example: "P12345^^^Memorial Hospital^MR"
        We extract: "P12345" (just the ID, component 0)
    
    PID-5 (index 5): Patient Name (XPN format)
        Format: FamilyName^GivenName^MiddleName^Suffix^Prefix
        Example: "Doe^John^Michael^^Jr."
        We extract: last_name="Doe", first_name="John"
    
    PID-7 (index 7): Date of Birth
        Format: YYYYMMDD or YYYYMMDDHHmmss
        Example: "19850210"
        We convert to: "1985-02-10" (ISO 8601)
    
    PID-8 (index 8): Administrative Sex (Gender)
        Values: M=Male, F=Female, O=Other, U=Unknown, A=Ambiguous, N=Not applicable
        Example: "M"
        We extract: "M" (as-is)
    
    Args:
        pid_fields: List of field values from the PID segment
                    Result of parsing "PID|1||P12345..." by "|"
        
    Returns:
        Patient: A Patient object with extracted data
                 May have None for optional fields if data is missing
    """
    
    # -------------------------------------------------------------------------
    # PID-3: Patient Identifier
    # -------------------------------------------------------------------------
    # PID-3 is at index 3 in the field list
    # Format: ID^^^AssigningAuthority^IdentifierType
    # We only want the ID (component 0)
    
    # First, get the entire PID-3 field (may contain multiple components)
    patient_id_field = safe_get(pid_fields, 3)  # e.g., "P12345^^^Hospital^MR"
    
    # Extract just the ID (component 0) from the field
    # If empty, default to "UNKNOWN" (every patient needs an ID)
    patient_id = safe_get_component(patient_id_field, 0) or "UNKNOWN"
    
    # -------------------------------------------------------------------------
    # PID-5: Patient Name
    # -------------------------------------------------------------------------
    # PID-5 is at index 5
    # Format: FamilyName^GivenName^MiddleName^Suffix^Prefix
    # Component 0 = Family/Last name
    # Component 1 = Given/First name
    
    name_field = safe_get(pid_fields, 5)  # e.g., "Doe^John^Michael"
    
    # Extract last name (component 0) and first name (component 1)
    last_name = safe_get_component(name_field, 0)   # "Doe"
    first_name = safe_get_component(name_field, 1)  # "John"
    
    # -------------------------------------------------------------------------
    # PID-7: Date of Birth
    # -------------------------------------------------------------------------
    # PID-7 is at index 7
    # Format: YYYYMMDD (e.g., "19850210")
    # We convert to ISO 8601: YYYY-MM-DD (e.g., "1985-02-10")
    
    dob_raw = safe_get(pid_fields, 7)  # e.g., "19850210"
    
    # Use our timestamp parser to convert format
    # Returns None if empty, or ISO format if valid
    dob = parse_hl7_timestamp(dob_raw)  # -> "1985-02-10"
    
    # -------------------------------------------------------------------------
    # PID-8: Administrative Sex (Gender)
    # -------------------------------------------------------------------------
    # PID-8 is at index 8
    # Standard codes: M, F, O, U, A, N
    # We store as-is (no conversion needed)
    
    gender = safe_get(pid_fields, 8)  # e.g., "M"
    
    # -------------------------------------------------------------------------
    # Create and return Patient object
    # -------------------------------------------------------------------------
    # Use "or None" to convert empty strings to None
    # This makes the JSON output cleaner: "first_name": null instead of ""
    
    return Patient(
        id=patient_id,                      # Required: patient ID
        first_name=first_name or None,      # Optional: convert "" to None
        last_name=last_name or None,        # Optional: convert "" to None
        dob=dob,                            # Optional: already None if missing
        gender=gender or None,              # Optional: convert "" to None
    )


# ============================================================================
# PROVIDER EXTRACTION FUNCTION
# Converts PV1 segment fields into a Provider object
# ============================================================================

def extract_provider(pv1_fields: List[str]) -> Optional[Provider]:
    """
    Extract provider (doctor) information from PV1 segment fields.
    
    PV1 = Patient Visit segment
    Contains visit information including the attending provider.
    
    Field Mapping:
    -------------
    PV1-7 (index 7): Attending Doctor (XCN format)
        Format: ID^FamilyName^GivenName^MiddleName^Suffix^Prefix^Degree
        Example: "D67890^Smith^Jane^^Dr.^^MD"
        We extract:
            - ID: "D67890"
            - Name: "Dr. Jane Smith MD" (assembled from parts)
    
    XCN (Extended Composite ID) Components:
        0: ID Number
        1: Family Name (last name)
        2: Given Name (first name)
        3: Middle Name
        4: Suffix (Jr., III, etc.)
        5: Prefix (Dr., Prof., etc.)
        6: Degree (MD, PhD, etc.)
    
    Args:
        pv1_fields: List of field values from the PV1 segment
        
    Returns:
        Optional[Provider]: A Provider object, or None if no provider data found
    """
    
    # -------------------------------------------------------------------------
    # PV1-7: Attending Doctor
    # -------------------------------------------------------------------------
    # PV1-7 is at index 7 in the field list
    # Contains provider information in XCN format
    
    provider_field = safe_get(pv1_fields, 7)  # e.g., "D67890^Smith^Jane^^Dr.^^MD"
    
    # If no provider field, return None (not an error, just no data)
    if not provider_field:
        return None
    
    # -------------------------------------------------------------------------
    # Extract provider ID (component 0)
    # -------------------------------------------------------------------------
    # The ID is required - if no ID, there's no provider
    
    provider_id = safe_get_component(provider_field, 0)  # e.g., "D67890"
    
    # No ID means no valid provider data
    if not provider_id:
        return None
    
    # -------------------------------------------------------------------------
    # Extract name components
    # -------------------------------------------------------------------------
    # XCN format: ID^Last^First^Middle^Suffix^Prefix^Degree
    # Indices:    0   1     2      3      4       5      6
    
    last_name = safe_get_component(provider_field, 1)   # "Smith"
    first_name = safe_get_component(provider_field, 2)  # "Jane"
    prefix = safe_get_component(provider_field, 5)      # "Dr."
    degree = safe_get_component(provider_field, 6)      # "MD"
    
    # -------------------------------------------------------------------------
    # Build display name from components
    # -------------------------------------------------------------------------
    # We want: "Dr. Jane Smith MD" (in natural reading order)
    # Order: Prefix, FirstName, LastName, Degree
    
    name_parts = []  # Start with empty list
    
    # Add each part if it exists (not empty)
    if prefix:
        name_parts.append(prefix)      # "Dr."
    if first_name:
        name_parts.append(first_name)  # "Jane"
    if last_name:
        name_parts.append(last_name)   # "Smith"
    if degree:
        name_parts.append(degree)      # "MD"
    
    # Join all parts with spaces: ["Dr.", "Jane", "Smith", "MD"] -> "Dr. Jane Smith MD"
    # If no parts, provider_name will be None
    provider_name = " ".join(name_parts) if name_parts else None
    
    # -------------------------------------------------------------------------
    # Create and return Provider object
    # -------------------------------------------------------------------------
    
    return Provider(
        id=provider_id,       # Required: provider ID
        name=provider_name    # Optional: display name
    )


# ============================================================================
# APPOINTMENT DETAILS EXTRACTION FUNCTION
# Extracts scheduling details from SCH segment
# ============================================================================

def extract_appointment_details(sch_fields: List[str]) -> dict:
    """
    Extract appointment details from SCH segment fields.
    
    SCH = Scheduling Activity Information segment
    This is the core of the SIU message - contains the appointment data.
    
    Field Mapping:
    -------------
    SCH-1 (index 1): Placer Appointment ID
        The ID assigned by the requesting system
        Example: "123456"
    
    SCH-2 (index 2): Filler Appointment ID
        The ID assigned by the scheduling system (fallback if SCH-1 empty)
        Example: "987654"
    
    SCH-7 (index 7): Appointment Reason (CE format)
        Format: Code^Description^CodingSystem
        Example: "GEN^General Consultation^LOCAL"
        We prefer Description (component 1), fallback to Code (component 0)
    
    SCH-11 (index 11): Appointment Timing Quantity (TQ format)
        Complex format with multiple components
        Format: ^^^StartTime^EndTime^Duration...
        Start time is typically at component 3 or 0
    
    SCH-22 (index 22): Filler Contact Location
        Where the appointment takes place
        Example: "Clinic A Room 203"
    
    Args:
        sch_fields: List of field values from the SCH segment
        
    Returns:
        dict: Dictionary with keys:
            - appointment_id: str
            - appointment_datetime: str (ISO 8601)
            - reason: str or None
            - location: str or None
    """
    
    # -------------------------------------------------------------------------
    # Appointment ID: SCH-1 or SCH-2
    # -------------------------------------------------------------------------
    # Prefer Placer ID (SCH-1), fallback to Filler ID (SCH-2)
    # If both empty, use "UNKNOWN"
    
    appointment_id = safe_get(sch_fields, 1) or safe_get(sch_fields, 2) or "UNKNOWN"
    
    # The ID field might contain components (e.g., "123^EI")
    # If so, extract just the ID (component 0)
    if "^" in appointment_id:
        appointment_id = safe_get_component(appointment_id, 0)
    
    # -------------------------------------------------------------------------
    # Appointment Reason: SCH-7
    # -------------------------------------------------------------------------
    # Format: Code^Description^CodingSystem
    # We prefer Description (human-readable), fallback to Code
    
    reason_field = safe_get(sch_fields, 7)  # e.g., "GEN^General Consultation"
    
    # Try Description (component 1) first, then Code (component 0)
    reason = safe_get_component(reason_field, 1) or safe_get_component(reason_field, 0)
    
    # -------------------------------------------------------------------------
    # Appointment Timing: SCH-11 (complex!)
    # -------------------------------------------------------------------------
    # TQ (Timing Quantity) format is notoriously complex
    # Start time can be in different positions depending on implementation
    # Common positions: component 3 (index 3) or component 0
    
    timing_field = safe_get(sch_fields, 11)
    
    # First try: component 3 (standard TQ position for start time)
    start_time_raw = safe_get_component(timing_field, 3)
    
    # Second try: component 0 (some implementations put time here)
    if not start_time_raw:
        start_time_raw = safe_get_component(timing_field, 0)
    
    # Third try: search multiple fields for a timestamp
    # Some implementations put timing in SCH-12, SCH-13, etc.
    if not start_time_raw:
        # Check fields 11 through 16 for anything that looks like a timestamp
        for field_idx in [11, 12, 13, 14, 15, 16]:
            field_val = safe_get(sch_fields, field_idx)
            
            if field_val:
                # Try component 3 first
                comp = safe_get_component(field_val, 3)
                
                # Check if it looks like a timestamp (starts with 8+ digits)
                # A timestamp like "20250502130000" is 14 digits
                if comp and len(comp) >= 8 and comp[:8].isdigit():
                    start_time_raw = comp
                    break  # Found it, stop searching
                
                # Try component 0
                comp = safe_get_component(field_val, 0)
                if comp and len(comp) >= 8 and comp[:8].isdigit():
                    start_time_raw = comp
                    break
    
    # Convert to ISO 8601 format
    # parse_hl7_timestamp returns None if empty/invalid
    appointment_datetime = parse_hl7_timestamp(start_time_raw)
    
    # -------------------------------------------------------------------------
    # Location: SCH-22, SCH-23, or SCH-24
    # -------------------------------------------------------------------------
    # Different implementations use different fields for location
    # We check multiple possibilities
    
    location = None
    
    # Try SCH-22, SCH-23, SCH-24 in order
    for loc_idx in [22, 23, 24]:
        # Make sure the field exists (index is within bounds)
        if len(sch_fields) > loc_idx:
            loc_val = safe_get(sch_fields, loc_idx)
            
            # Use this location if it has content
            if loc_val and loc_val.strip():
                location = loc_val.strip()  # Remove leading/trailing whitespace
                break  # Found location, stop searching
    
    # -------------------------------------------------------------------------
    # Return dictionary with all extracted details
    # -------------------------------------------------------------------------
    
    return {
        "appointment_id": appointment_id,
        "appointment_datetime": appointment_datetime or "",  # Empty string if None
        "reason": reason or None,    # None if empty
        "location": location,        # None if not found
    }


# ============================================================================
# FALLBACK LOCATION EXTRACTION FROM PV1
# Used when SCH doesn't have location
# ============================================================================

def extract_location_from_pv1(pv1_fields: List[str]) -> Optional[str]:
    """
    Extract location from PV1 segment as a fallback.
    
    Sometimes the appointment location is in PV1-3 instead of SCH-22.
    This function provides a fallback for that case.
    
    PV1-3 (index 3): Assigned Patient Location (PL format)
        Format: PointOfCare^Room^Bed^Facility^LocationStatus^...
        Example: "CLINIC^203^^Memorial Hospital"
        
        Component 0: Point of Care (ward, clinic, etc.)
        Component 1: Room
        Component 2: Bed (usually empty for outpatient)
        Component 3: Facility name
    
    Args:
        pv1_fields: List of field values from PV1 segment
        
    Returns:
        Optional[str]: Location string, or None if not found
                       Assembled from available components
    """
    
    # -------------------------------------------------------------------------
    # Get PV1-3: Patient Location
    # -------------------------------------------------------------------------
    
    location_field = safe_get(pv1_fields, 3)
    
    # Return None if no location data
    if not location_field:
        return None
    
    # -------------------------------------------------------------------------
    # Extract location components
    # -------------------------------------------------------------------------
    
    point_of_care = safe_get_component(location_field, 0)  # e.g., "CLINIC"
    room = safe_get_component(location_field, 1)           # e.g., "203"
    facility = safe_get_component(location_field, 3)       # e.g., "Memorial Hospital"
    
    # -------------------------------------------------------------------------
    # Build location string from components
    # -------------------------------------------------------------------------
    # Order: Facility, Point of Care, Room
    # Example: "Memorial Hospital CLINIC Room 203"
    
    parts = []
    
    if facility:
        parts.append(facility)
    if point_of_care:
        parts.append(point_of_care)
    if room:
        parts.append(f"Room {room}")  # Add "Room" prefix for clarity
    
    # Join parts with spaces, or return None if empty
    return " ".join(parts) if parts else None


# ============================================================================
# MAIN TRANSFORM FUNCTION
# Orchestrates all extraction and builds final Appointment object
# ============================================================================

def transform_message(segments: Dict[str, List[List[str]]]) -> Appointment:
    """
    Transform parsed HL7 segments into an Appointment object.
    
    This is the MAIN TRANSFORMATION FUNCTION that brings everything together.
    It orchestrates all the extraction functions to build a complete
    Appointment object from the parsed HL7 data.
    
    Process:
    1. Extract SCH segment -> appointment details (ID, datetime, reason, location)
    2. Extract PID segment -> Patient object (if present)
    3. Extract PV1 segment -> Provider object (if present)
    4. Use PV1 location as fallback if SCH location missing
    5. Assemble everything into Appointment object
    
    Args:
        segments: Dictionary of parsed segments
                  Keys: segment type codes ("MSH", "PID", "SCH", "PV1", etc.)
                  Values: List of parsed segments, each being a list of fields
                  
                  Example structure:
                  {
                      "MSH": [[field0, field1, ...]],
                      "PID": [[field0, field1, ...]],
                      "SCH": [[field0, field1, ...]],
                      "PV1": [[field0, field1, ...]]
                  }
        
    Returns:
        Appointment: Complete Appointment object with all extracted data
                    Patient and Provider may be None if segments missing
    """
    
    # -------------------------------------------------------------------------
    # STEP 1: Extract SCH (Scheduling) data - REQUIRED
    # -------------------------------------------------------------------------
    # Note: Validation should have already ensured SCH exists
    # We use .get() with empty list default for safety
    
    sch_segments = segments.get("SCH", [])  # Get SCH segments or empty list
    
    # Get first SCH segment's fields (there's usually only one)
    # If no SCH, use empty list (shouldn't happen after validation)
    sch_fields = sch_segments[0] if sch_segments else []
    
    # Extract appointment details (ID, datetime, reason, location)
    apt_details = extract_appointment_details(sch_fields)
    
    # -------------------------------------------------------------------------
    # STEP 2: Extract PID (Patient) data - OPTIONAL
    # -------------------------------------------------------------------------
    
    pid_segments = segments.get("PID", [])  # Get PID segments or empty list
    
    patient = None  # Default to None (no patient data)
    
    if pid_segments:
        # PID exists, extract patient information
        patient = extract_patient(pid_segments[0])
    
    # -------------------------------------------------------------------------
    # STEP 3: Extract PV1 (Provider/Visit) data - OPTIONAL
    # -------------------------------------------------------------------------
    
    pv1_segments = segments.get("PV1", [])  # Get PV1 segments or empty list
    
    provider = None  # Default to None (no provider data)
    
    if pv1_segments:
        # PV1 exists, extract provider information
        provider = extract_provider(pv1_segments[0])
    
    # -------------------------------------------------------------------------
    # STEP 4: Fallback location from PV1 (if SCH didn't have one)
    # -------------------------------------------------------------------------
    # Some implementations put location in PV1-3 instead of SCH-22
    # If we didn't get location from SCH, try PV1
    
    if not apt_details["location"] and pv1_segments:
        # Try to get location from PV1-3
        apt_details["location"] = extract_location_from_pv1(pv1_segments[0])
    
    # -------------------------------------------------------------------------
    # STEP 5: Create and return Appointment object
    # -------------------------------------------------------------------------
    # Bring together all extracted data into one clean object
    
    return Appointment(
        # From SCH segment (required data)
        appointment_id=apt_details["appointment_id"],
        appointment_datetime=apt_details["appointment_datetime"],
        
        # From PID segment (optional - may be None)
        patient=patient,
        
        # From PV1 segment (optional - may be None)
        provider=provider,
        
        # From SCH or PV1 (optional)
        location=apt_details["location"],
        reason=apt_details["reason"],
    )
