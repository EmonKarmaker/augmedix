# HL7 SIU Appointment Parser

A production-quality Python module for parsing HL7 v2.x SIU^S12 (Scheduling Information Unsolicited - New Appointment Booking) messages and converting them to structured JSON.

## Overview

Healthcare systems frequently exchange scheduling data using HL7 v2.x messages. This parser transforms those legacy pipe-delimited messages into clean, normalized JSON suitable for modern APIs, analytics pipelines, or downstream services.

### Features

- ✅ Parse single or multiple SIU^S12 messages per file
- ✅ Extract patient, provider, and appointment data
- ✅ Normalize HL7 timestamps to ISO 8601 format
- ✅ Graceful handling of missing optional fields
- ✅ Clear error messages for invalid input
- ✅ No external HL7 parsing library dependencies
- ✅ Comprehensive test suite
- ✅ Docker support
- ✅ Command-line interface

## Quick Start

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd hl7_parser

# Install dependencies (optional, only needed for testing)
pip install -r requirements.txt
```

### Basic Usage

```bash
# Parse an HL7 file and print JSON to stdout
python hl7_parser.py input.hl7

# Pretty print output
python hl7_parser.py input.hl7 --pretty

# Save to file
python hl7_parser.py input.hl7 -o output.json --pretty

# Suppress warnings
python hl7_parser.py input.hl7 --quiet
```

### Python API

```python
from src import parse_hl7_file, parse_hl7_string, HL7ValidationError

# Parse from file
try:
    appointments = parse_hl7_file("appointments.hl7")
    for apt in appointments:
        print(apt.to_dict())
except HL7ValidationError as e:
    print(f"Validation error: {e}")

# Parse from string
content = "MSH|^~\\&|..."
appointments = parse_hl7_string(content)
```

## Output Format

```json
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
  "location": "Clinic A Room 203",
  "reason": "General Consultation"
}
```

## Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage report
pytest tests/ -v --cov=src --cov-report=term-missing

# Run specific test class
pytest tests/test_parser.py::TestIntegration -v
```

## Docker Usage

```bash
# Build the image
docker build -t hl7-parser .

# Parse a file (mount local directory)
docker run -v $(pwd)/tests/fixtures:/data hl7-parser /data/valid_single.hl7 --pretty

# Save output to file
docker run -v $(pwd):/data hl7-parser /data/input.hl7 -o /data/output.json
```

## Architecture

```
hl7_parser/
├── src/
│   ├── __init__.py      # Public API (parse_hl7_file, parse_hl7_string)
│   ├── models.py        # Domain models (Patient, Provider, Appointment)
│   ├── parser.py        # Low-level HL7 parsing (segments, fields)
│   ├── validators.py    # Message validation (type, required segments)
│   ├── transformers.py  # HL7 → Domain model transformation
│   └── utils.py         # Utilities (safe access, timestamp parsing)
├── tests/
│   ├── fixtures/        # Sample HL7 files for testing
│   └── test_parser.py   # Comprehensive test suite
├── hl7_parser.py        # CLI entry point
├── Dockerfile
├── requirements.txt
└── README.md
```

### Design Decisions

1. **Separation of Concerns**: Parsing, validation, and transformation are isolated in separate modules for maintainability and testability.

2. **Defensive Parsing**: All field access uses `safe_get()` functions that handle missing or truncated data gracefully.

3. **Fail Fast for Required Data**: Missing required segments (MSH, SCH) or wrong message types raise clear exceptions immediately.

4. **Warn for Optional Data**: Missing optional segments (PID, PV1) generate warnings but don't prevent parsing.

5. **No External Libraries**: Manual HL7 parsing demonstrates understanding of the wire format and avoids dependency complexity.

## HL7 Segment Mapping

| Segment | Purpose | Required | Fields Used |
|---------|---------|----------|-------------|
| MSH | Message header | Yes | MSH-9 (Message Type) |
| SCH | Scheduling info | Yes | SCH-1/2 (ID), SCH-7 (Reason), SCH-11 (Time), SCH-22 (Location) |
| PID | Patient data | No | PID-3 (ID), PID-5 (Name), PID-7 (DOB), PID-8 (Gender) |
| PV1 | Visit/Provider | No | PV1-3 (Location), PV1-7 (Provider) |

## Edge Cases Handled

| Scenario | Behavior |
|----------|----------|
| Missing SCH segment | Raises `HL7ValidationError` |
| Missing PID segment | Returns appointment with `patient: null`, logs warning |
| Missing PV1 segment | Returns appointment with `provider: null`, logs warning |
| Wrong message type (ADT, etc.) | Raises `HL7ValidationError` with clear message |
| Empty fields | Returns `null` for that field |
| Multiple messages in file | Returns list of appointments |
| Extra segments (NTE, AIL, etc.) | Ignored silently |
| Truncated segments | Handles gracefully with defaults |
| Various timestamp formats | Normalized to ISO 8601 |

## Assumptions & Tradeoffs

### Assumptions

1. **HL7 Version**: Designed for HL7 v2.x messages (tested with 2.3, 2.5)
2. **Encoding**: Standard encoding characters (`|^~\&`) are read from MSH-2
3. **Timestamps**: Assumed to be local time; output as UTC (with Z suffix)
4. **Character Set**: UTF-8 file encoding expected

### Tradeoffs

1. **No Streaming**: Files are loaded entirely into memory. For very large files (millions of messages), a streaming approach would be more memory-efficient.

2. **Simplified Location Logic**: Location is extracted from SCH-22 first, then PV1-3 as fallback. Real-world implementations might need more sophisticated logic.

3. **Single Provider**: Only the attending physician (PV1-7) is extracted. Some messages may have multiple providers.

4. **No Subcomponent Parsing**: Subcomponent separator (&) is not fully implemented. Most scheduling messages don't require it.

## Error Handling

The parser uses a custom exception hierarchy:

```python
HL7ValidationError  # Fatal errors preventing parsing
HL7ParseWarning     # Non-fatal issues (logged as warnings)
```

All errors include context about which message and segment caused the issue.

## Contributing

1. Add test fixtures for new edge cases in `tests/fixtures/`
2. Write tests first, then implement features
3. Maintain >80% code coverage on parsing logic
4. Run `pytest` before submitting changes

## License

MIT License - See LICENSE file for details.
