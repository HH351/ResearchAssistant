# Proposal: Setup Environment Baseline

## Overview

Establish the foundational Python environment, dependency management, configuration system, and logging infrastructure for the PaperReader project. This is **Phase 0** - the prerequisite for all subsequent development phases.

## Motivation

Before implementing any features (PDF parsing, mindmap generation, etc.), we need a stable, reproducible development environment with:
- **Dependency management**: Clear, versioned dependencies installable on any machine
- **Configuration system**: Secure handling of API tokens and runtime settings via environment variables
- **Logging infrastructure**: Standardized logging for debugging and monitoring across all modules
- **Project structure**: Proper Python package layout for imports and distribution

Without this baseline:
- Developers cannot install and run the project consistently
- API credentials would be hardcoded or ad-hoc
- Debugging would be difficult without structured logging
- Future phases would lack necessary infrastructure

## Scope

### In Scope

**Dependency Management:**
- Create `pyproject.toml` with core dependencies (langgraph, pydantic, httpx, pytest, etc.)
- Support installation via `pip install -e .` (editable mode)
- Define development dependencies separately

**Configuration System:**
- Implement `config.py` with Pydantic settings for environment variable loading
- Support `.env` file for local development
- Provide `.env.example` template with required variables
- Secure handling of sensitive credentials (never commit to git)

**Logging Infrastructure:**
- Standardized logging format across all modules
- Configurable log level (default: INFO)
- Module-level loggers using `__name__` pattern

**Project Structure:**
- Create `paperreader/` package directory with `__init__.py`
- Create `data/` directories for downloads and uploads
- Update `.gitignore` to exclude sensitive and temporary files

**Basic CLI:**
- Implement minimal `demo.py` with `--help` support
- Validate configuration loading on startup

### Out of Scope

- Web UI or API server (future phases)
- Database setup (not needed for MVP)
- Docker containerization (optional later enhancement)
- CI/CD pipeline configuration (separate effort)
- Production deployment configuration (Phase 5)
- Specific feature implementation (Phases 1-5)

### Related Changes

This change is **Phase 0** - the foundation for:
- **Phase 1** (depends on Phase 0): MinerU API client implementation
- **Phase 2** (depends on Phase 1): Parsing & traceability
- **Phase 3** (depends on Phase 2): MindmapAgent + LangGraph pipeline
- **Phase 4** (depends on Phase 3): LLM prompting & Mermaid validation
- **Phase 5** (depends on Phase 4): CLI interface & acceptance testing

## Success Criteria

1. **Installable**: `pip install -e .` succeeds without errors
2. **Configurable**: Environment variables load correctly into Settings
3. **Runnable**: `python demo.py --help` displays usage information
4. **Observable**: Logging works with standardized format
5. **Secure**: No credentials in version control, `.env` in `.gitignore`
6. **Documented**: Clear setup instructions in README or docs

## Rollout Plan

**Development Order:**
1. Create minimal `pyproject.toml` with dependencies
2. Implement `config.py` with Pydantic Settings
3. Create `.env.example` template
4. Implement logging setup in `utils/logging_config.py`
5. Update `demo.py` to load config and setup logging
6. Create necessary directories (`data/downloads`, `data/uploads`)
7. Update `.gitignore` with exclusions
8. Test installation and configuration loading

**Validation Gates:**
- Installation completes successfully
- CLI runs without errors
- Configuration loads from `.env`
- Logging outputs with correct format
- Git ignores sensitive files

**Rollback Strategy:**
Phase 0 has no runtime dependencies - rollback is simply reverting commits. No data migration or cleanup needed.

## Open Questions

1. **Package manager preference**: Should we support Poetry in addition to pip?
   - *Recommendation*: Start with pip + pyproject.toml (PEP 621), add Poetry support if requested

2. **Python version requirement**: 3.10+ or 3.8+ for wider compatibility?
   - *Recommendation*: Python 3.10+ for better type hints and match statements

3. **Logging destination**: Console only or also file output?
   - *Recommendation*: Console for MVP, add file handler in Phase 5 if needed

4. **Configuration override**: Support both `.env` and CLI arguments?
   - *Recommendation*: Phase 0 supports `.env` only, CLI overrides in Phase 5

## References

- [Phase 0 Implementation Guide](../../../doc/phases/phase0_env_setup.md)
- [Project Plan](../../../doc/pdf_to_mindmap_plan.md)
- [Pydantic Settings Documentation](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
