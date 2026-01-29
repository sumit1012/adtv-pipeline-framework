# Contributing to ADTV Pipeline

Thank you for considering contributing to the ADTV Pipeline project.

## Development Setup

```bash
# Clone the repository
git clone https://github.com/yourusername/adtv-pipeline-framework.git
cd adtv-pipeline-framework

# Create a virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install with dev dependencies
pip install -e ".[dev]"

# Verify installation
make test-fast
```

## Code Standards

### Style Guide

This project uses [Ruff](https://github.com/astral-sh/ruff) for linting and formatting:

```bash
# Check for issues
make lint

# Auto-format code
make format
```

Key conventions:
- Line length: 100 characters
- Imports: sorted with isort rules via Ruff
- Type hints: encouraged for public APIs
- Docstrings: Google style

### Testing

All new features and bug fixes should include tests:

```bash
# Run all tests
make test

# Run fast tests only (skip network-dependent tests)
make test-fast

# Run with coverage
make test-cov
```

Test organization:
- `tests/test_config.py` - Configuration validation
- `tests/test_qc.py` - QC checks and remediation
- `tests/test_adtv.py` - ADTV computation
- `tests/test_adapters.py` - Data source adapters
- `tests/test_visualization.py` - Charts and dashboard
- `tests/test_integration.py` - End-to-end pipeline tests

## Adding a New Data Source

See [docs/adding_new_source.md](docs/adding_new_source.md) for the complete guide.

Quick summary:
1. Create `src/adtv_pipeline/adapters/your_source.py`
2. Implement the `DataSourceAdapter` interface
3. Register in `src/adtv_pipeline/adapters/__init__.py`
4. Add tests in `tests/test_adapters.py`

## Pull Request Process

1. **Fork** the repository and create your branch from `main`
2. **Write tests** for any new functionality
3. **Update documentation** if you're changing behavior
4. **Run the test suite** and ensure all tests pass
5. **Run the linter** and fix any issues
6. **Submit a pull request** with a clear description

### Commit Messages

Use clear, descriptive commit messages:
- `feat: add Polygon.io data adapter`
- `fix: handle missing volume in QC checks`
- `docs: update README with dashboard instructions`
- `test: add edge case tests for spike detection`

### PR Description Template

```markdown
## Summary
Brief description of changes.

## Changes
- Change 1
- Change 2

## Testing
Describe how you tested the changes.

## Checklist
- [ ] Tests pass (`make test`)
- [ ] Linter passes (`make lint`)
- [ ] Documentation updated (if applicable)
```

## Reporting Issues

When reporting bugs, please include:
- Python version
- Operating system
- Steps to reproduce
- Expected vs actual behavior
- Relevant log output or error messages

## Questions?

Open a GitHub issue for questions about contributing.
