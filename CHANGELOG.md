# Changelog

All notable changes to the ADK Workflow Engine will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Initial implementation of ADK Workflow Engine
- MongoDB workflow loader with retry logic
- Dynamic ADK agent creation from workflow definitions
- Node executors for multiple node types:
  - Email polling (IMAP)
  - Email sending (SMTP)
  - Data transformation (JavaScript, templates, JSONPath)
  - Conditional branching
  - LLM prompts
  - Integration stubs (Workday, PDF conversion, data store)
- Flow controller for execution graph management
- Trigger manager for email polling
- LLM factory with support for:
  - LM Studio (OpenAI-compatible)
  - OpenAI
  - Google Gemini
- Environment variable substitution in workflow definitions
- Comprehensive error handling and structured logging
- Docker Compose setup for local development
- Example workflow definitions:
  - Simple email workflow
  - Conditional workflow with branching
  - Data processing pipeline
- Documentation:
  - Comprehensive README
  - Setup guide
  - Environment variables reference
  - Example workflows guide
- Utility scripts:
  - Setup verification script
  - Example workflow loader
- Complete test suite with unit and integration tests

### Changed
- N/A (initial release)

### Deprecated
- N/A (initial release)

### Removed
- N/A (initial release)

### Fixed
- N/A (initial release)

### Security
- Credential masking in logs
- Environment variable-based credential management

## [0.1.0] - YYYY-MM-DD

### Added
- Initial release

---

## Version History

- **Unreleased**: Current development version
- **0.1.0**: Initial release (planned)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines on contributing to this project.
