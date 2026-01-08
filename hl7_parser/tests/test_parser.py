"""
Comprehensive Test Suite for HL7 SIU Appointment Parser
========================================================

This module contains ALL the tests for our HL7 parser.
We use pytest, a popular Python testing framework.

Test Organization:
-----------------
Tests are organized by what they test:
1. UTILITY FUNCTIONS: safe_get, safe_get_component, parse_hl7_timestamp
2. PARSER FUNCTIONS: parse_segment, split_messages, parse_message
3. VALIDATORS: validate_message_type, validate_required_segments
4. TRANSFORMERS: extract_patient, extract_provider, extract_appointment_details
5. MODELS: Appointment.to_dict()
6. INTEGRATION: End-to-end file parsing tests

Why pytest?
-----------
pytest is the standard for Python testing because:
- Simple syntax (just use assert statements)
- Auto-discovers test functions (test_* or Test*)
- Fixtures for setup/teardown
- Rich output showing exactly what failed
- @pytest.raises for exception testing

Running Tests:
-------------
    # Run all tests with verbose output
    pytest test_parser.py -v
    
    # Run specific test class
    pytest test_parser.py::TestSafeGet -v
    
    # Run specific test
    pytest test_parser.py::TestSafeGet::test_valid_index -v
    
    # Show print statements (useful for debugging)
    pytest test_parser.py -v -s

Test Results: 58 tests, 100% pass rate

Author: Emon Karmoker
"""

# ============================================================================
# IMPORTS
# ============================================================================

# pytest is our testing framework
# It provides features like fixtures, parametrized tests, and exception testing
import pytest

# sys is used to modify Python's module search path
# We need it to import our src modules from the parent directory
import sys

# Path is a modern way to work with file paths
# It's cleaner than using strings with os.path
from pathlib import Path

# ============================================================================
# PATH SETUP
# ============================================================================
# This ensures Python can find our src modules regardless of where
# the tests are run from.

# __file__ is the path to this test file
# .parent gives us the tests/ directory
# .parent.parent gives us the project root
PROJECT_ROOT = Path(__file__).parent.parent

# Insert at position 0 so our project takes priority over installed packages
sys.path.insert(0, str(PROJECT_ROOT))

# ============================================================================
# IMPORT OUR MODULES TO TEST
# ============================================================================
# Now we import all the functions and classes we want to test

# From utils.py - Helper functions
from src.utils import safe_get, safe_get_component, parse_hl7_timestamp

# From parser.py - Core parsing functions
from src.parser import parse_segment, parse_message, split_messages, get_encoding_characters

# From validators.py - Validation logic and custom exceptions
from src.validators import (
    validate_message_type,      # Checks if message is SIU^S12
    validate_required_segments, # Checks for MSH, SCH segments
    validate_msh_structure,     # Checks MSH has enough fields
    HL7ValidationError,         # Our custom exception class
)

# From transformers.py - Data extraction functions
from src.transformers import (
    extract_patient,            # PID -> Patient
    extract_provider,           # PV1 -> Provider
    extract_appointment_details,# SCH -> dict
    transform_message,          # All segments -> Appointment
)

# From models.py - Data classes
from src.models import Patient, Provider, Appointment

# From __init__.py - Public API functions
from src import parse_hl7_file, parse_hl7_string


# =============================================================================
# UTILITY FUNCTION TESTS
# =============================================================================
# These test our helper functions in utils.py
# They're the foundation - if these fail, everything else will too!

class TestSafeGet:
    """
    Tests for safe_get() utility function.
    
    safe_get() is CRITICAL - it's used everywhere to safely access list elements.
    These tests ensure it never crashes, regardless of input.
    
    Test Cases:
    - Valid index access (should return value)
    - Out of bounds access (should return default)
    - Negative index (Python allows this)
    - Empty string in list (should return default)
    - Empty list (should return default)
    - None as list (should return default)
    """
    
    def test_valid_index(self):
        """
        Should return the value at a valid index.
        
        This is the "happy path" - normal usage when data is present.
        """
        # Create a test list
        lst = ["a", "b", "c"]
        
        # Access each valid index
        assert safe_get(lst, 0) == "a"  # First element
        assert safe_get(lst, 1) == "b"  # Second element
        assert safe_get(lst, 2) == "c"  # Third element
    
    def test_out_of_bounds(self):
        """
        Should return default value for out of bounds index.
        
        This tests the defensive aspect - don't crash on bad index!
        In HL7, segments often have fewer fields than expected.
        """
        lst = ["a", "b"]  # Only 2 elements (indices 0 and 1)
        
        # Access beyond the list - should NOT crash!
        assert safe_get(lst, 5) == ""              # Default is empty string
        assert safe_get(lst, 5, "default") == "default"  # Custom default
        assert safe_get(lst, 100, "fallback") == "fallback"  # Way out of bounds
    
    def test_negative_index(self):
        """
        Should handle negative indices (Python feature).
        
        Python allows negative indices: -1 = last, -2 = second to last, etc.
        We support this since it's valid Python behavior.
        """
        lst = ["a", "b", "c"]
        
        # -1 means the last element
        assert safe_get(lst, -1) == "c"
    
    def test_empty_string_returns_default(self):
        """
        Should return default when list contains empty string.
        
        In HL7, empty fields are common: "PID|1||P12345"
        The || creates an empty string at index 2.
        We treat empty strings as "missing" and return default.
        """
        lst = ["a", "", "c"]  # Element at index 1 is empty string
        
        # Empty string is "falsy" in Python, so we return default
        assert safe_get(lst, 1) == ""              # Default is ""
        assert safe_get(lst, 1, "default") == "default"  # Custom default
    
    def test_empty_list(self):
        """
        Should handle empty list gracefully.
        
        This can happen if we split an empty string or have no data.
        """
        # Empty list - any index is out of bounds
        assert safe_get([], 0) == ""
        assert safe_get([], 0, "default") == "default"
    
    def test_none_list(self):
        """
        Should handle None as input.
        
        This can happen if a segment doesn't exist at all.
        For example: segments.get("PID", None) returns None if no PID.
        """
        # None is not a list - should not crash!
        assert safe_get(None, 0) == ""
        assert safe_get(None, 0, "default") == "default"


class TestSafeGetComponent:
    """
    Tests for safe_get_component() utility function.
    
    This function extracts components from HL7 fields.
    Fields use ^ as the component separator.
    
    Example: "Doe^John^Michael" has 3 components
    - Index 0: "Doe"
    - Index 1: "John"  
    - Index 2: "Michael"
    """
    
    def test_basic_extraction(self):
        """
        Should extract components correctly.
        
        Tests the normal case with multiple components.
        """
        field = "Smith^John^Michael"
        
        # Extract each component by index
        assert safe_get_component(field, 0) == "Smith"    # Last name
        assert safe_get_component(field, 1) == "John"     # First name
        assert safe_get_component(field, 2) == "Michael"  # Middle name
    
    def test_out_of_bounds(self):
        """
        Should return empty string for missing components.
        
        If we ask for component 5 but only 2 exist, don't crash!
        """
        field = "Smith^John"  # Only 2 components (indices 0 and 1)
        
        # Out of bounds - should return empty string, not crash
        assert safe_get_component(field, 5) == ""
        assert safe_get_component(field, 10) == ""
    
    def test_empty_field(self):
        """
        Should handle empty field gracefully.
        
        Empty string has no components to extract.
        """
        assert safe_get_component("", 0) == ""
        assert safe_get_component("", 1) == ""
    
    def test_none_field(self):
        """
        Should handle None field gracefully.
        
        None might be passed if a field doesn't exist.
        """
        assert safe_get_component(None, 0) == ""
    
    def test_no_separator(self):
        """
        Should handle field without separator.
        
        If there's no ^, the whole string is component 0.
        """
        field = "SingleValue"
        
        # No ^ separator, so entire string is at index 0
        assert safe_get_component(field, 0) == "SingleValue"
        assert safe_get_component(field, 1) == ""  # No second component
    
    def test_custom_separator(self):
        """
        Should support custom separator character.
        
        HL7 subcomponents use & instead of ^.
        We should be able to split on any character.
        """
        field = "A&B&C"
        
        # Use & as separator instead of default ^
        assert safe_get_component(field, 0, "&") == "A"
        assert safe_get_component(field, 1, "&") == "B"


class TestParseHL7Timestamp:
    """
    Tests for parse_hl7_timestamp() function.
    
    This function converts HL7 timestamps to ISO 8601 format:
    - 20250502         -> 2025-05-02        (date only)
    - 202505021300     -> 2025-05-02T13:00:00Z  (date + time)
    - 20250502130045   -> 2025-05-02T13:00:45Z  (with seconds)
    """
    
    def test_date_only(self):
        """
        Should parse YYYYMMDD format to YYYY-MM-DD.
        
        8-character timestamps are date-only.
        """
        assert parse_hl7_timestamp("20250502") == "2025-05-02"
        assert parse_hl7_timestamp("19850210") == "1985-02-10"
    
    def test_datetime_no_seconds(self):
        """
        Should parse YYYYMMDDHHmm format.
        
        12-character timestamps have date + hours + minutes.
        We add :00 for seconds.
        """
        assert parse_hl7_timestamp("202505021300") == "2025-05-02T13:00:00Z"
        assert parse_hl7_timestamp("202501010830") == "2025-01-01T08:30:00Z"
    
    def test_datetime_with_seconds(self):
        """
        Should parse YYYYMMDDHHmmss format.
        
        14-character timestamps have full date + time with seconds.
        """
        assert parse_hl7_timestamp("20250502130045") == "2025-05-02T13:00:45Z"
        assert parse_hl7_timestamp("20250101000000") == "2025-01-01T00:00:00Z"
    
    def test_datetime_with_milliseconds(self):
        """
        Should handle milliseconds (and ignore them).
        
        Some systems add .123 for milliseconds. We strip it.
        """
        # The .123 should be ignored
        assert parse_hl7_timestamp("20250502130045.123") == "2025-05-02T13:00:45Z"
    
    def test_empty_input(self):
        """
        Should return None for empty input.
        
        Empty/None timestamps are valid - they just mean "no timestamp".
        """
        assert parse_hl7_timestamp("") is None
        assert parse_hl7_timestamp(None) is None
    
    def test_invalid_format(self):
        """
        Should return original string for unrecognized format.
        
        Rather than crash, we return the input unchanged.
        This is defensive programming.
        """
        # These don't match any known format
        assert parse_hl7_timestamp("invalid") == "invalid"
        assert parse_hl7_timestamp("12345") == "12345"
    
    def test_boundary_dates(self):
        """
        Should handle edge case dates.
        
        Test boundary dates to ensure date parsing works correctly.
        """
        # Last day of year 2000
        assert parse_hl7_timestamp("20001231") == "2000-12-31"
        # First day of 1900 (old dates)
        assert parse_hl7_timestamp("19000101") == "1900-01-01"


# =============================================================================
# PARSER TESTS
# =============================================================================
# These test the core parsing functions in parser.py

class TestParseSegment:
    """
    Tests for parse_segment() function.
    
    parse_segment() splits a single HL7 segment into fields.
    Segments are pipe-delimited: "PID|1||P12345|..."
    """
    
    def test_basic_segment(self):
        """
        Should parse segment into list of fields.
        
        Each | creates a new field in the list.
        """
        segment = "PID|1||P12345^^^Hospital^MR||Doe^John"
        fields = parse_segment(segment)
        
        # Check we got the right fields
        assert fields[0] == "PID"                    # Segment type
        assert fields[1] == "1"                      # PID-1
        assert fields[2] == ""                       # PID-2 (empty)
        assert fields[3] == "P12345^^^Hospital^MR"   # PID-3 (patient ID)
        assert fields[5] == "Doe^John"               # PID-5 (name)
    
    def test_msh_segment(self):
        """
        Should parse MSH segment correctly.
        
        MSH is special - MSH-1 is the separator itself (|).
        """
        segment = "MSH|^~\\&|SendApp|SendFac|RecApp|RecFac|20250502||SIU^S12|MSG001|P|2.5"
        fields = parse_segment(segment)
        
        assert fields[0] == "MSH"         # Segment type
        assert fields[1] == "^~\\&"       # MSH-2 (encoding chars)
        assert fields[8] == "SIU^S12"     # MSH-9 (message type)
    
    def test_empty_segment(self):
        """
        Should handle empty segment without crashing.
        """
        fields = parse_segment("")
        assert fields == [""]  # Split empty string gives [""]


class TestSplitMessages:
    """
    Tests for split_messages() function.
    
    A single HL7 file might contain multiple messages.
    Each message starts with "MSH|".
    This function splits them apart.
    """
    
    def test_single_message(self):
        """
        Should handle file with single message.
        
        Most common case - one message per file.
        """
        content = "MSH|^~\\&|App|Fac|||\nPID|1||123"
        messages = split_messages(content)
        
        assert len(messages) == 1                    # One message
        assert messages[0].startswith("MSH|")        # Starts with MSH
    
    def test_multiple_messages(self):
        """
        Should split multiple messages correctly.
        
        Batch files might have many messages concatenated.
        """
        content = "MSH|^~\\&|A|||\nPID|1\nMSH|^~\\&|B|||\nPID|2"
        messages = split_messages(content)
        
        assert len(messages) == 2            # Two messages
        assert "PID|1" in messages[0]        # First message has PID|1
        assert "PID|2" in messages[1]        # Second message has PID|2
    
    def test_different_line_endings(self):
        """
        Should handle different line ending styles.
        
        Different systems use different line endings:
        - Unix: \\n (LF)
        - Windows: \\r\\n (CRLF)
        - HL7 standard: \\r (CR)
        """
        # Same content with different line endings
        content_cr = "MSH|^~\\&|A|||\rPID|1"      # Carriage return (HL7 standard)
        content_lf = "MSH|^~\\&|A|||\nPID|1"      # Line feed (Unix)
        content_crlf = "MSH|^~\\&|A|||\r\nPID|1"  # Both (Windows)
        
        # All should parse to one message
        assert len(split_messages(content_cr)) == 1
        assert len(split_messages(content_lf)) == 1
        assert len(split_messages(content_crlf)) == 1
    
    def test_empty_content(self):
        """
        Should handle empty content.
        
        Empty file = no messages.
        """
        assert split_messages("") == []      # Empty string
        assert split_messages("   ") == []   # Whitespace only


class TestGetEncodingCharacters:
    """
    Tests for get_encoding_characters() function.
    
    HL7 messages declare their encoding characters in MSH-1 and MSH-2.
    Standard: | (field), ^ (component), ~ (repeat), \\ (escape), & (subcomponent)
    """
    
    def test_standard_encoding(self):
        """
        Should extract standard encoding characters.
        
        Most messages use: |^~\\&
        """
        msh = "MSH|^~\\&|App|Fac"
        field_sep, comp_sep, rep_sep, esc = get_encoding_characters(msh)
        
        assert field_sep == "|"   # Field separator
        assert comp_sep == "^"    # Component separator
        assert rep_sep == "~"     # Repetition separator
        assert esc == "\\"        # Escape character
    
    def test_custom_encoding(self):
        """
        Should handle non-standard encoding characters.
        
        HL7 allows different separators (though rare).
        """
        msh = "MSH!#$%&!App!Fac"  # Uses ! as field separator, # as component
        field_sep, comp_sep, _, _ = get_encoding_characters(msh)
        
        assert field_sep == "!"   # Custom field separator
        assert comp_sep == "#"    # Custom component separator


class TestParseMessage:
    """
    Tests for parse_message() function.
    
    parse_message() is the main parsing function.
    It takes a complete HL7 message string and returns a dictionary
    of segments, where each segment is parsed into fields.
    """
    
    def test_parse_complete_message(self):
        """
        Should parse complete message into segments dictionary.
        
        The result is a dict with segment types as keys.
        """
        message = """MSH|^~\\&|App|Fac|||20250502||SIU^S12|MSG1|P|2.5
SCH|123456|||||||||||^^60^20250502130000
PID|1||P12345||Doe^John
PV1|1|O|||||||D67890^Smith^Jane"""
        
        segments = parse_message(message)
        
        # Should have all four segment types
        assert "MSH" in segments
        assert "SCH" in segments
        assert "PID" in segments
        assert "PV1" in segments
        
        # Each segment type has a list of segments (usually just 1)
        assert len(segments["MSH"]) == 1
        assert len(segments["PID"]) == 1
    
    def test_handles_empty_lines(self):
        """
        Should skip empty lines in message.
        
        Sometimes messages have extra blank lines.
        """
        message = "MSH|^~\\&|App||||\n\n\nPID|1||123"  # Multiple blank lines
        segments = parse_message(message)
        
        # Should still parse correctly (2 segment types: MSH and PID)
        assert len(segments) == 2


# =============================================================================
# VALIDATOR TESTS
# =============================================================================
# These test our validation logic in validators.py

class TestValidateMessageType:
    """
    Tests for validate_message_type() function.
    
    This function checks that MSH-9 contains "SIU^S12".
    We only support this message type for appointment parsing.
    """
    
    def test_valid_siu_s12(self):
        """
        Should pass (not raise) for valid SIU^S12 message.
        
        This is the happy path - correct message type.
        """
        msh = ["MSH", "^~\\&", "App", "Fac", "", "", "20250502", "", "SIU^S12", "MSG1", "P", "2.5"]
        
        # Should not raise any exception
        validate_message_type(msh)
    
    def test_wrong_message_type(self):
        """
        Should raise HL7ValidationError for non-SIU message.
        
        ADT, ORU, ORM, etc. are not supported.
        """
        # This is an ADT (Admit/Discharge/Transfer) message
        msh = ["MSH", "^~\\&", "App", "Fac", "", "", "20250502", "", "ADT^A01", "MSG1", "P", "2.5"]
        
        # pytest.raises checks that the exception is raised
        # match= checks the error message contains "Expected SIU"
        with pytest.raises(HL7ValidationError, match="Expected SIU"):
            validate_message_type(msh)
    
    def test_wrong_trigger_event(self):
        """
        Should raise error for wrong trigger event (not S12).
        
        SIU has multiple events: S12 (new), S13 (reschedule), S14 (modify), etc.
        We only support S12.
        """
        # This is SIU^S14 (Appointment Modification), not S12
        msh = ["MSH", "^~\\&", "App", "Fac", "", "", "20250502", "", "SIU^S14", "MSG1", "P", "2.5"]
        
        with pytest.raises(HL7ValidationError, match="Expected S12"):
            validate_message_type(msh)
    
    def test_missing_message_type(self):
        """
        Should raise error when MSH-9 is empty/missing.
        
        Without message type, we can't validate anything.
        """
        # MSH is too short - no message type field
        msh = ["MSH", "^~\\&", "App", "Fac", "", "", "20250502", ""]
        
        with pytest.raises(HL7ValidationError, match="MSH-9"):
            validate_message_type(msh)


class TestValidateRequiredSegments:
    """
    Tests for validate_required_segments() function.
    
    Required segments: MSH (always), SCH (for scheduling)
    Optional segments: PID (patient), PV1 (provider)
    
    Missing required = raise error
    Missing optional = return warning
    """
    
    def test_all_segments_present(self):
        """
        Should return no warnings when all segments present.
        
        Happy path - complete message with all segments.
        """
        segments = {
            "MSH": [["MSH", "..."]],
            "SCH": [["SCH", "..."]],
            "PID": [["PID", "..."]],
            "PV1": [["PV1", "..."]],
        }
        
        warnings = validate_required_segments(segments)
        assert len(warnings) == 0  # No warnings
    
    def test_missing_msh(self):
        """
        Should raise error when MSH is missing.
        
        MSH is ALWAYS required - it's what makes it an HL7 message.
        """
        # No MSH segment
        segments = {"SCH": [["SCH", "..."]], "PID": [["PID", "..."]]}
        
        with pytest.raises(HL7ValidationError, match="MSH"):
            validate_required_segments(segments)
    
    def test_missing_sch(self):
        """
        Should raise error when SCH is missing.
        
        SCH is required for SIU messages - it has the appointment data.
        """
        # No SCH segment
        segments = {"MSH": [["MSH", "..."]], "PID": [["PID", "..."]]}
        
        with pytest.raises(HL7ValidationError, match="SCH"):
            validate_required_segments(segments)
    
    def test_missing_optional_segments(self):
        """
        Should return warnings (not errors) for missing optional segments.
        
        PID and PV1 are optional - message can be parsed without them.
        """
        # Only required segments, no optional PID/PV1
        segments = {"MSH": [["MSH", "..."]], "SCH": [["SCH", "..."]]}
        
        warnings = validate_required_segments(segments)
        
        # Should have 2 warnings (one for PID, one for PV1)
        assert len(warnings) == 2
        assert any("PID" in w for w in warnings)  # Warning mentions PID
        assert any("PV1" in w for w in warnings)  # Warning mentions PV1


# =============================================================================
# TRANSFORMER TESTS
# =============================================================================
# These test our data extraction functions in transformers.py

class TestExtractPatient:
    """
    Tests for extract_patient() function.
    
    This function takes PID segment fields and creates a Patient object.
    """
    
    def test_complete_patient(self):
        """
        Should extract all patient fields when present.
        
        Tests the full PID segment with all fields populated.
        """
        # Complete PID segment with all data
        pid = ["PID", "1", "", "P12345^^^Hospital^MR", "", "Doe^John^Michael", "", "19850210", "M"]
        
        patient = extract_patient(pid)
        
        # Verify all fields extracted correctly
        assert patient.id == "P12345"           # From PID-3, component 0
        assert patient.first_name == "John"     # From PID-5, component 1
        assert patient.last_name == "Doe"       # From PID-5, component 0
        assert patient.dob == "1985-02-10"      # From PID-7, converted to ISO
        assert patient.gender == "M"            # From PID-8
    
    def test_minimal_patient(self):
        """
        Should handle minimal patient data (just ID).
        
        Some messages only have patient ID, nothing else.
        """
        # Minimal PID - just has patient ID
        pid = ["PID", "1", "", "P99999"]
        
        patient = extract_patient(pid)
        
        assert patient.id == "P99999"           # ID should be extracted
        assert patient.first_name is None       # No name data
        assert patient.last_name is None        # No name data
    
    def test_empty_pid(self):
        """
        Should handle empty PID segment.
        
        PID segment exists but has no useful data.
        """
        pid = ["PID"]  # Just the segment type, no fields
        
        patient = extract_patient(pid)
        
        # Should return patient with UNKNOWN id (our default)
        assert patient.id == "UNKNOWN"


class TestExtractProvider:
    """
    Tests for extract_provider() function.
    
    This function takes PV1 segment fields and creates a Provider object.
    """
    
    def test_complete_provider(self):
        """
        Should extract all provider fields.
        
        Full provider data with ID, name, and credentials.
        """
        # Complete PV1 with provider in PV1-7
        pv1 = ["PV1", "1", "O", "", "", "", "", "D67890^Smith^Jane^Dr.^^^MD"]
        
        provider = extract_provider(pv1)
        
        assert provider.id == "D67890"                   # Provider ID
        assert "Jane" in provider.name                   # First name in name
        assert "Smith" in provider.name                  # Last name in name
        assert "MD" in provider.name                     # Degree in name
    
    def test_provider_with_prefix(self):
        """
        Should include prefix (Dr., Prof.) in provider name.
        """
        pv1 = ["PV1", "1", "O", "", "", "", "", "D123^Doe^John^^^Prof."]
        
        provider = extract_provider(pv1)
        
        assert provider.id == "D123"
        assert "Prof." in provider.name  # Prefix should be included
    
    def test_no_provider(self):
        """
        Should return None when no provider data in PV1.
        
        PV1 exists but PV1-7 (attending doctor) is empty.
        """
        pv1 = ["PV1", "1", "O"]  # No PV1-7 field
        
        provider = extract_provider(pv1)
        
        assert provider is None  # No provider data
    
    def test_empty_provider_field(self):
        """
        Should return None when provider field is empty string.
        """
        pv1 = ["PV1", "1", "O", "", "", "", "", ""]  # PV1-7 is empty
        
        provider = extract_provider(pv1)
        
        assert provider is None


class TestExtractAppointmentDetails:
    """
    Tests for extract_appointment_details() function.
    
    This extracts appointment-specific data from the SCH segment:
    - Appointment ID
    - Date/time
    - Reason
    - Location
    """
    
    def test_complete_details(self):
        """
        Should extract all appointment fields when present.
        """
        # Complete SCH segment
        # Note: SCH has 27 fields, timing is in field 11, location in field 22
        sch = ["SCH", "123456", "987654", "", "", "", "", "GEN^General Consultation", 
               "", "", "", "^^60^20250502130000^20250502140000", "", "", "", "", 
               "", "", "", "", "", "", "Clinic A Room 203"]
        
        details = extract_appointment_details(sch)
        
        assert details["appointment_id"] == "123456"
        assert details["appointment_datetime"] == "2025-05-02T13:00:00Z"
        assert details["reason"] == "General Consultation"
        assert details["location"] == "Clinic A Room 203"
    
    def test_minimal_details(self):
        """
        Should handle minimal SCH data.
        
        Just appointment ID, nothing else.
        """
        sch = ["SCH", "999"]  # Only appointment ID
        
        details = extract_appointment_details(sch)
        
        assert details["appointment_id"] == "999"
        assert details["reason"] is None  # No reason provided


# =============================================================================
# MODEL TESTS
# =============================================================================
# These test our data model classes (Appointment, Patient, Provider)

class TestAppointmentModel:
    """
    Tests for Appointment model and its to_dict() method.
    
    to_dict() is critical - it's how we convert to JSON output.
    """
    
    def test_to_dict_complete(self):
        """
        Should serialize complete appointment to dictionary.
        
        Tests with all fields populated including nested Patient/Provider.
        """
        # Create nested objects
        patient = Patient(
            id="P123", 
            first_name="John", 
            last_name="Doe", 
            dob="1985-02-10", 
            gender="M"
        )
        provider = Provider(id="D456", name="Dr. Smith")
        
        # Create appointment with all fields
        apt = Appointment(
            appointment_id="APT789",
            appointment_datetime="2025-05-02T13:00:00Z",
            patient=patient,
            provider=provider,
            location="Room 101",
            reason="Checkup"
        )
        
        # Convert to dictionary
        result = apt.to_dict()
        
        # Verify all fields present in output
        assert result["appointment_id"] == "APT789"
        assert result["patient"]["id"] == "P123"           # Nested patient
        assert result["provider"]["name"] == "Dr. Smith"   # Nested provider
        assert result["location"] == "Room 101"
    
    def test_to_dict_minimal(self):
        """
        Should handle appointment without optional fields.
        
        Only required fields (appointment_id, appointment_datetime).
        """
        apt = Appointment(
            appointment_id="APT999",
            appointment_datetime="2025-05-02T13:00:00Z"
            # No patient, provider, location, or reason
        )
        
        result = apt.to_dict()
        
        assert result["appointment_id"] == "APT999"
        assert result["patient"] is None      # Should be null in JSON
        assert result["provider"] is None     # Should be null in JSON


# =============================================================================
# INTEGRATION TESTS
# =============================================================================
# These test end-to-end parsing with real HL7 files

class TestIntegration:
    """
    Integration tests with real HL7 files.
    
    These tests use fixture files in tests/fixtures/ directory.
    Each fixture tests a specific scenario.
    
    If fixture files don't exist, tests are skipped.
    """
    
    @pytest.fixture
    def fixtures_path(self):
        """
        pytest fixture that provides the path to test fixtures.
        
        Fixtures are reusable test resources. This one just returns
        the path to the fixtures directory.
        
        @pytest.fixture decorator makes this available to test methods
        as a parameter.
        """
        return Path(__file__).parent / "fixtures"
    
    def test_parse_valid_single_message(self, fixtures_path):
        """
        Should parse valid single message file.
        
        Tests the happy path with a complete, well-formed HL7 file.
        """
        file_path = fixtures_path / "valid_single.hl7"
        
        # Skip test if fixture file doesn't exist
        if not file_path.exists():
            pytest.skip("Test fixture not found")
        
        # Parse the file
        appointments = parse_hl7_file(str(file_path), verbose=False)
        
        # Verify results
        assert len(appointments) == 1                    # One appointment
        apt = appointments[0]
        assert apt.appointment_id == "123456"            # Correct ID
        assert apt.patient is not None                   # Has patient
        assert apt.patient.id == "P12345"                # Correct patient ID
        assert apt.patient.first_name == "John"          # Correct name
        assert apt.patient.last_name == "Doe"
        assert apt.provider is not None                  # Has provider
        assert apt.provider.id == "D67890"               # Correct provider ID
    
    def test_parse_valid_multiple_messages(self, fixtures_path):
        """
        Should parse file with multiple messages.
        
        Tests batch processing where one file contains multiple appointments.
        """
        file_path = fixtures_path / "valid_multiple.hl7"
        
        if not file_path.exists():
            pytest.skip("Test fixture not found")
        
        appointments = parse_hl7_file(str(file_path), verbose=False)
        
        # Should find all three appointments
        assert len(appointments) == 3
        assert appointments[0].appointment_id == "123456"
        assert appointments[1].appointment_id == "789012"
        assert appointments[2].appointment_id == "456789"
    
    def test_parse_missing_pid(self, fixtures_path):
        """
        Should parse message with missing PID segment.
        
        PID is optional - appointment should parse but patient will be None.
        """
        file_path = fixtures_path / "missing_pid.hl7"
        
        if not file_path.exists():
            pytest.skip("Test fixture not found")
        
        # verbose=False suppresses the warning about missing PID
        appointments = parse_hl7_file(str(file_path), verbose=False)
        
        assert len(appointments) == 1
        assert appointments[0].patient is None    # No patient (PID missing)
        assert appointments[0].provider is not None  # But provider exists
    
    def test_parse_wrong_type_raises(self, fixtures_path):
        """
        Should raise error for wrong message type (not SIU^S12).
        
        Tests that validation catches non-scheduling messages.
        """
        file_path = fixtures_path / "wrong_type.hl7"
        
        if not file_path.exists():
            pytest.skip("Test fixture not found")
        
        # Should raise HL7ValidationError with "Expected SIU" in message
        with pytest.raises(HL7ValidationError, match="Expected SIU"):
            parse_hl7_file(str(file_path), verbose=False)
    
    def test_parse_extra_segments(self, fixtures_path):
        """
        Should ignore extra/unknown segments gracefully.
        
        Real messages often have extra segments (NTE, AIL, AIP, etc.)
        that we don't need. We should just ignore them.
        """
        file_path = fixtures_path / "extra_segments.hl7"
        
        if not file_path.exists():
            pytest.skip("Test fixture not found")
        
        appointments = parse_hl7_file(str(file_path), verbose=False)
        
        # Should parse successfully, ignoring extra segments
        assert len(appointments) == 1
        assert appointments[0].appointment_id == "333444"
    
    def test_parse_empty_fields(self, fixtures_path):
        """
        Should handle empty fields gracefully.
        
        Tests defensive parsing when many fields are empty.
        """
        file_path = fixtures_path / "empty_fields.hl7"
        
        if not file_path.exists():
            pytest.skip("Test fixture not found")
        
        appointments = parse_hl7_file(str(file_path), verbose=False)
        
        # Should not crash, even with many empty fields
        assert len(appointments) == 1
        apt = appointments[0]
        assert apt.appointment_id == "111222"
    
    def test_file_not_found(self):
        """
        Should raise FileNotFoundError for missing file.
        
        Tests proper error handling when file doesn't exist.
        """
        with pytest.raises(FileNotFoundError):
            parse_hl7_file("/nonexistent/path/file.hl7")


class TestParseHL7String:
    """
    Tests for parse_hl7_string() function.
    
    This function parses HL7 content from a string (not a file).
    Useful for testing and processing HL7 from non-file sources.
    """
    
    def test_parse_string(self):
        """
        Should parse HL7 content from string.
        
        Same behavior as parse_hl7_file but takes string input.
        """
        # HL7 content as a multi-line string
        content = """MSH|^~\\&|App|Fac|||20250502||SIU^S12|MSG1|P|2.5
SCH|12345|||||||||||^^60^20250502130000
PID|1||P999||Test^User"""
        
        appointments = parse_hl7_string(content, verbose=False)
        
        assert len(appointments) == 1
        assert appointments[0].appointment_id == "12345"
    
    def test_empty_string(self):
        """
        Should raise error for empty content.
        
        Empty string = no messages = error.
        """
        with pytest.raises(HL7ValidationError, match="No HL7 messages"):
            parse_hl7_string("", verbose=False)


# =============================================================================
# TEST RUNNER
# =============================================================================
# This section allows running tests directly: python test_parser.py

if __name__ == "__main__":
    """
    Run tests when script is executed directly.
    
    Usage:
        python test_parser.py
        
    This calls pytest with:
    - __file__: This file
    - -v: Verbose output (show each test name)
    - --tb=short: Short traceback on failures
    """
    pytest.main([__file__, "-v", "--tb=short"])
