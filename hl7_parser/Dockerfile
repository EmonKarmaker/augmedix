# HL7 SIU Appointment Parser
# Multi-stage build for minimal production image

# Build stage
FROM python:3.11-slim as builder

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Production stage
FROM python:3.11-slim

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH

# Copy application code
COPY src/ ./src/
COPY hl7_parser.py .

# Create directory for input/output files
RUN mkdir -p /data

# Set entrypoint
ENTRYPOINT ["python", "hl7_parser.py"]

# Default command (can be overridden)
CMD ["--help"]

# Example usage:
# docker build -t hl7-parser .
# docker run -v $(pwd)/input:/data hl7-parser /data/appointments.hl7 --pretty
# docker run -v $(pwd)/input:/data hl7-parser /data/appointments.hl7 -o /data/output.json
