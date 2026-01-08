"""
Domain Models for HL7 SIU Appointment Parser
=============================================

This module defines the DATA STRUCTURES (classes) that represent
the OUTPUT of our parser. When we parse an HL7 message, we convert
the cryptic pipe-delimited data into these clean, structured objects.

These are "dataclasses" - a Python feature that automatically creates
__init__, __repr__, and __eq__ methods for us, reducing boilerplate code.

The models follow this hierarchy:
    Appointment (main output)
    ├── Patient (from PID segment)
    ├── Provider (from PV1 segment)
    ├── location (from SCH segment)
    └── reason (from SCH segment)

Why use dataclasses?
1. Type Safety: IDE can autocomplete and catch typos
2. Self-Documenting: Fields are visible at a glance
3. Easy Serialization: asdict() converts to dictionary for JSON
4. Immutability Option: Can be made frozen/immutable if needed

Author: Emon Karmoker
"""

# ============================================================================
# IMPORTS
# ============================================================================

# dataclass: Decorator that auto-generates __init__, __repr__, __eq__
# asdict: Function to convert dataclass instance to dictionary
from dataclasses import dataclass, asdict

# Optional: Type hint meaning "this can be str OR None"
# Used for fields that might not have data
from typing import Optional


# ============================================================================
# PATIENT MODEL
# Represents patient demographic information from PID segment
# ============================================================================

@dataclass  # This decorator makes Patient a dataclass (auto-generates methods)
class Patient:
    """
    Patient demographic information extracted from the PID segment.
    
    PID = Patient IDentification segment in HL7
    
    This class holds basic patient information needed for scheduling.
    In a real healthcare system, there would be many more fields,
    but for appointment scheduling, we focus on key identifiers.
    
    Field Sources (from PID segment):
        id         <- PID-3  (Patient Identifier List)
        first_name <- PID-5  (Patient Name, component 1)
        last_name  <- PID-5  (Patient Name, component 0)
        dob        <- PID-7  (Date of Birth)
        gender     <- PID-8  (Administrative Sex)
    
    Attributes:
        id: The unique patient identifier (e.g., "P12345")
            This is REQUIRED - every patient must have an ID
            
        first_name: Patient's first/given name (e.g., "John")
            Optional - may be None if not provided in HL7 message
            
        last_name: Patient's family/surname (e.g., "Doe")
            Optional - may be None if not provided
            
        dob: Date of birth in ISO 8601 format (e.g., "1985-02-10")
            Converted from HL7 format (19850210) during parsing
            Optional - may be None if not provided
            
        gender: Administrative sex code (e.g., "M", "F", "O", "U")
            HL7 standard codes: M=Male, F=Female, O=Other, U=Unknown
            Optional - may be None if not provided
    
    Example:
        >>> patient = Patient(
        ...     id="P12345",
        ...     first_name="John",
        ...     last_name="Doe",
        ...     dob="1985-02-10",
        ...     gender="M"
        ... )
        >>> print(patient.first_name)
        John
    """
    
    # REQUIRED field - must be provided when creating Patient
    # Type: str (string)
    id: str
    
    # OPTIONAL fields - default to None if not provided
    # Type: Optional[str] means "str or None"
    
    first_name: Optional[str] = None   # Patient's given name
    last_name: Optional[str] = None    # Patient's family name
    dob: Optional[str] = None          # Date of birth (ISO 8601: YYYY-MM-DD)
    gender: Optional[str] = None       # Administrative sex (M/F/O/U)


# ============================================================================
# PROVIDER MODEL
# Represents healthcare provider information from PV1 segment
# ============================================================================

@dataclass
class Provider:
    """
    Healthcare provider (doctor) information from the PV1 segment.
    
    PV1 = Patient Visit segment in HL7
    The provider is typically extracted from PV1-7 (Attending Doctor)
    
    In healthcare, "provider" usually means the doctor, nurse practitioner,
    or other clinician who will see the patient for this appointment.
    
    Field Sources (from PV1 segment):
        id   <- PV1-7, component 0 (Provider ID number)
        name <- PV1-7, components 1-6 (Name parts assembled)
    
    Attributes:
        id: The unique provider identifier (e.g., "D67890")
            This is REQUIRED - every provider must have an ID
            Often a National Provider Identifier (NPI) in US healthcare
            
        name: The provider's display name (e.g., "Dr. Jane Smith MD")
            Assembled from name components: prefix, first, last, degree
            Optional - may be None if only ID is provided
    
    Example:
        >>> provider = Provider(
        ...     id="D67890",
        ...     name="Dr. Jane Smith MD"
        ... )
        >>> print(provider.name)
        Dr. Jane Smith MD
    """
    
    # REQUIRED field - provider ID number
    id: str
    
    # OPTIONAL field - provider's display name
    # Assembled from components like "Dr." + "Jane" + "Smith" + "MD"
    name: Optional[str] = None


# ============================================================================
# APPOINTMENT MODEL
# Main output - represents a scheduled appointment from SIU^S12 message
# ============================================================================

@dataclass
class Appointment:
    """
    Scheduled appointment extracted from an SIU^S12 message.
    
    This is the PRIMARY OUTPUT MODEL of the parser. Each HL7 SIU^S12
    message is transformed into one Appointment object.
    
    SIU = Scheduling Information Unsolicited
    S12 = New Appointment Booking (the trigger event)
    
    An Appointment brings together:
    - Scheduling details (from SCH segment)
    - Patient information (from PID segment)
    - Provider information (from PV1 segment)
    
    Field Sources:
        appointment_id       <- SCH-1 or SCH-2 (Placer/Filler Appointment ID)
        appointment_datetime <- SCH-11 (Timing data, converted to ISO 8601)
        patient             <- PID segment (Patient object)
        provider            <- PV1 segment (Provider object)
        location            <- SCH-22 or PV1-3 (Where the appointment is)
        reason              <- SCH-7 (Why the appointment was scheduled)
    
    Attributes:
        appointment_id: Unique identifier for this appointment (e.g., "123456")
            REQUIRED - every appointment must have an ID
            
        appointment_datetime: When the appointment is scheduled
            ISO 8601 format (e.g., "2025-05-02T13:00:00Z")
            REQUIRED - appointments must have a time
            
        patient: Patient information (who is the appointment for?)
            Optional - may be None if PID segment was missing
            Type: Patient object or None
            
        provider: Provider information (who will see the patient?)
            Optional - may be None if PV1 segment was missing
            Type: Provider object or None
            
        location: Where the appointment will take place
            (e.g., "Clinic A Room 203")
            Optional - may be None if not specified
            
        reason: Why the appointment was scheduled
            (e.g., "General Consultation", "Follow-up Visit")
            Optional - may be None if not specified
    
    Methods:
        to_dict(): Convert to JSON-serializable dictionary
    
    Example:
        >>> appointment = Appointment(
        ...     appointment_id="123456",
        ...     appointment_datetime="2025-05-02T13:00:00Z",
        ...     patient=Patient(id="P12345", first_name="John"),
        ...     provider=Provider(id="D67890", name="Dr. Smith"),
        ...     location="Room 203",
        ...     reason="General Consultation"
        ... )
        >>> print(appointment.appointment_id)
        123456
    """
    
    # ----- REQUIRED FIELDS -----
    # These must be provided when creating an Appointment
    
    appointment_id: str           # Unique appointment identifier
    appointment_datetime: str     # When (ISO 8601 format: YYYY-MM-DDTHH:MM:SSZ)
    
    # ----- OPTIONAL FIELDS -----
    # These have default values of None if not provided
    
    patient: Optional[Patient] = None     # Who (Patient object or None)
    provider: Optional[Provider] = None   # With whom (Provider object or None)
    location: Optional[str] = None        # Where (room/clinic name)
    reason: Optional[str] = None          # Why (reason for visit)

    def to_dict(self) -> dict:
        """
        Convert the Appointment to a JSON-serializable dictionary.
        
        This method is essential for outputting JSON. It recursively
        converts the Appointment and its nested objects (Patient, Provider)
        into a dictionary structure that can be passed to json.dumps().
        
        The method handles None values properly:
        - If patient is None, output shows "patient": null in JSON
        - If patient exists, it's converted to a nested dictionary
        
        Returns:
            dict: A dictionary representation like:
                {
                    "appointment_id": "123456",
                    "appointment_datetime": "2025-05-02T13:00:00Z",
                    "patient": {
                        "id": "P12345",
                        "first_name": "John",
                        "last_name": "Doe",
                        "dob": "1985-02-10",
                        "gender": "M"
                    },
                    "provider": {
                        "id": "D67890",
                        "name": "Dr. Jane Smith MD"
                    },
                    "location": "Room 203",
                    "reason": "General Consultation"
                }
        
        Example:
            >>> apt = Appointment(appointment_id="123", appointment_datetime="2025-05-02")
            >>> import json
            >>> print(json.dumps(apt.to_dict(), indent=2))
        """
        
        # Build the result dictionary
        result = {
            # Simple string fields - just copy directly
            "appointment_id": self.appointment_id,
            "appointment_datetime": self.appointment_datetime,
            
            # Patient field - convert to dict if exists, else None
            # asdict() is from dataclasses module - converts dataclass to dict
            # The conditional expression: X if condition else Y
            "patient": asdict(self.patient) if self.patient else None,
            
            # Provider field - same pattern
            "provider": asdict(self.provider) if self.provider else None,
            
            # Simple optional string fields
            "location": self.location,
            "reason": self.reason,
        }
        
        # Return the dictionary (ready for JSON serialization)
        return result
