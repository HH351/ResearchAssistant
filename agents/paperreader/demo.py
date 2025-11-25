#!/usr/bin/env python3
"""PaperReader CLI demo and validation."""
import argparse
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from paperreader import __version__
from paperreader.config import Settings, settings, validate_config
from paperreader.pipelines.pdf_to_mindmap import run_pipeline
from paperreader.utils.console_output import (
    count_mindmap_nodes,
    format_error_output,
    format_success_output,
)
from paperreader.utils.error_mapping import (
    get_diagnostic_info,
    map_error_to_message,
)
from paperreader.utils.logging_config import setup_logging
from paperreader.utils.output_writers import (
    write_json_mindmap,
    write_metadata,
    write_source_map,
)
from rich.console import Console
from rich.tree import Tree
from rich import print as rprint
from paperreader.utils.title_extraction import extract_title

logger = logging.getLogger(__name__)


def mask_sensitive(value: str, show_last: int = 4) -> str:
    """Mask sensitive string showing only last N characters.

    Args:
        value: Sensitive string to mask
        show_last: Number of trailing characters to show

    Returns:
        Masked string like '***abc1'
    """
    if not value or len(value) <= show_last:
        return "***" + value if value else "NOT SET"
    return "***" + value[-show_last:]


def create_override_settings(args, base_settings: Settings) -> tuple[Settings, dict]:
    """Create Settings object with CLI overrides applied.

    Args:
        args: Parsed command-line arguments
        base_settings: Base settings from environment

    Returns:
        Tuple of (override_settings, sources_dict) where sources_dict maps
        config keys to their source ('CLI', 'env', 'default')
    """
    sources = {}

    # Build override dict with CLI values taking precedence
    overrides = {}

    # LLM configuration
    if args.llm_base_url:
        overrides["llm_base_url"] = args.llm_base_url
        sources["llm_base_url"] = "CLI"
    else:
        sources["llm_base_url"] = "env" if base_settings.llm_base_url != Settings().llm_base_url else "default"

    if args.llm_api_key:
        overrides["llm_api_key"] = args.llm_api_key
        sources["llm_api_key"] = "CLI"
    else:
        sources["llm_api_key"] = "env" if base_settings.llm_api_key else "default"

    if args.model:
        overrides["llm_model"] = args.model
        sources["llm_model"] = "CLI"
    else:
        sources["llm_model"] = "env" if base_settings.llm_model != Settings().llm_model else "default"

    # Create new Settings with overrides
    # Pydantic will merge with existing env values
    if overrides:
        override_settings = Settings(**overrides)
    else:
        override_settings = base_settings

    return override_settings, sources


def perform_dry_run(pdf_source: str, output_dir: str | None) -> tuple[bool, list[str]]:
    """Perform dry-run validation without API calls.

    Args:
        pdf_source: PDF file path or URL
        output_dir: Optional output directory path

    Returns:
        Tuple of (success, messages) where messages contains validation results
    """
    messages = []
    success = True

    # Determine if input is URL or local file
    parsed_url = urlparse(pdf_source)
    is_url = parsed_url.scheme in ("http", "https")

    if is_url:
        # Validate URL format
        messages.append(f"✓ Valid URL format: {pdf_source}")
        logger.info("Dry-run: URL validation passed")
    else:
        # Validate local file
        pdf_path = Path(pdf_source)

        # Check file existence
        if not pdf_path.exists():
            messages.append(f"✗ File not found: {pdf_source}")
            success = False
        elif not pdf_path.is_file():
            messages.append(f"✗ Path is not a file: {pdf_source}")
            success = False
        else:
            messages.append(f"✓ File exists: {pdf_source}")

            # Check file readability
            if not os.access(pdf_path, os.R_OK):
                messages.append(f"✗ File not readable: {pdf_source}")
                success = False
            else:
                messages.append("✓ File is readable")

            # Check file size (<200MB)
            file_size_mb = pdf_path.stat().st_size / (1024 * 1024)
            if file_size_mb > 200:
                messages.append(f"✗ File too large: {file_size_mb:.1f}MB (limit: 200MB)")
                success = False
            else:
                messages.append(f"✓ File size OK: {file_size_mb:.1f}MB")

            # Estimate page count (<600 pages)
            try:
                import pypdf
                with open(pdf_path, "rb") as f:
                    pdf_reader = pypdf.PdfReader(f)
                    page_count = len(pdf_reader.pages)
                    if page_count > 600:
                        messages.append(f"✗ Too many pages: {page_count} (limit: 600)")
                        success = False
                    else:
                        messages.append(f"✓ Page count OK: {page_count} pages")
            except ImportError:
                messages.append("⚠ Cannot estimate page count (pypdf not installed)")
                logger.warning("pypdf not available for page count estimation")
            except Exception as e:
                messages.append(f"⚠ Cannot estimate page count: {e}")
                logger.warning("Failed to read PDF for page count: %s", e)

    # Validate configuration completeness
    if not settings.mineru_token:
        messages.append("✗ MINERU_TOKEN not configured")
        success = False
    else:
        messages.append("✓ MINERU_TOKEN configured")

    if not settings.llm_api_key:
        messages.append("✗ LLM_API_KEY not configured")
        success = False
    else:
        messages.append("✓ LLM_API_KEY configured")

    # Validate output directory writability
    if output_dir:
        out_path = Path(output_dir)
        try:
            # Create directory if it doesn't exist (with parents)
            out_path.mkdir(parents=True, exist_ok=True)
            # Test write permission
            test_file = out_path / ".write_test"
            test_file.touch()
            test_file.unlink()
            messages.append(f"✓ Output directory writable: {output_dir}")
        except PermissionError:
            messages.append(f"✗ Output directory not writable: {output_dir}")
            success = False
        except Exception as e:
            messages.append(f"✗ Cannot access output directory: {e}")
            success = False
    else:
        # Check default artifacts/ directory
        artifacts_dir = Path("artifacts")
        try:
            artifacts_dir.mkdir(exist_ok=True)
            test_file = artifacts_dir / ".write_test"
            test_file.touch()
            test_file.unlink()
            messages.append("✓ Default output directory writable: artifacts/")
        except Exception as e:
            messages.append(f"✗ Cannot write to artifacts/: {e}")
            success = False

    return success, messages


def create_output_directory(custom_dir: str | None = None) -> Path:
    """Create and validate output directory.

    Args:
        custom_dir: Optional custom output directory path

    Returns:
        Path object for the output directory

    Raises:
        PermissionError: If directory is not writable
        OSError: If directory creation fails
    """
    if custom_dir:
        output_dir = Path(custom_dir)
        logger.info("Using custom output directory: %s", output_dir)
    else:
        # Generate timestamp-based directory name: YYYY-MM-DD_HH-MM-SS
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        output_dir = Path("artifacts") / timestamp
        logger.info("Generated output directory: %s", output_dir)

    # Create directory with parents and appropriate permissions
    try:
        output_dir.mkdir(parents=True, exist_ok=True, mode=0o755)
        logger.info("Output directory created: %s", output_dir)
    except PermissionError as e:
        logger.error("Permission denied creating directory: %s", output_dir)
        raise PermissionError(
            f"Cannot create output directory: {output_dir}\n"
            f"  Reason: Permission denied\n"
            f"  Fix: Check directory permissions or use --output-dir with writable location"
        ) from e
    except OSError as e:
        logger.error("Failed to create directory: %s", e)
        raise OSError(
            f"Cannot create output directory: {output_dir}\n"
            f"  Reason: {e}\n"
            f"  Fix: Verify path is valid and parent directories exist"
        ) from e

    # Validate writability
    try:
        test_file = output_dir / ".write_test"
        test_file.touch()
        test_file.unlink()
        logger.debug("Output directory write test passed")
    except PermissionError as e:
        logger.error("Output directory not writable: %s", output_dir)
        raise PermissionError(
            f"Output directory exists but is not writable: {output_dir}\n"
            f"  Fix: Check directory permissions (chmod 755) or use different location"
        ) from e

    # Warn if directory already contains files
    existing_files = list(output_dir.glob("*"))
    if existing_files:
        logger.warning("Output directory already contains %d file(s)", len(existing_files))
        logger.warning("Existing files may be overwritten")

    return output_dir


def build_rich_tree(mindmap_json: dict, parent_tree: Tree = None) -> Tree:
    """Build a rich Tree visualization from JSON mindmap.

    Args:
        mindmap_json: JSON mindmap dictionary with label, sourceId, children
        parent_tree: Optional parent Tree node for recursion

    Returns:
        Rich Tree object for console display
    """
    # Extract node information (using new field names)
    label_text = mindmap_json.get("label", "Untitled")
    source_ids = mindmap_json.get("sourceId", [])
    level = mindmap_json.get("level", 0)

    # Create label with sourceId annotation
    if source_ids and len(source_ids) > 0:
        source_id_str = source_ids[0] if len(source_ids) == 1 else ", ".join(source_ids)
        label = f"[bold]{label_text}[/bold] [dim]({source_id_str})[/dim]"
    else:
        label = f"[bold]{label_text}[/bold]"

    # Create or add to tree
    if parent_tree is None:
        tree = Tree(label)
    else:
        tree = parent_tree.add(label)

    # Recursively add children
    for child in mindmap_json.get("children", []):
        build_rich_tree(child, tree)

    return tree


def main() -> int:
    """Main entry point.

    Returns:
        Exit code (0 for success, 1 for error, 2 for user input error, 130 for interrupt).
    """
    parser = argparse.ArgumentParser(
        description="PaperReader: Academic paper analysis with traceable mindmaps",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Process PDF from URL
  %(prog)s --pdf https://example.com/paper.pdf

  # Process local PDF file
  %(prog)s --pdf /path/to/paper.pdf

  # Override LLM configuration
  %(prog)s --pdf paper.pdf --llm-base-url https://api.openai.com --model gpt-4

  # Dry-run validation without API calls
  %(prog)s --pdf paper.pdf --dry-run

  # Custom output directory
  %(prog)s --pdf paper.pdf --output-dir ./results

  # Validate configuration only (legacy mode)
  %(prog)s --validate
        """,
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"PaperReader {__version__}",
    )

    # PDF input (required for pipeline execution)
    parser.add_argument(
        "--pdf",
        type=str,
        metavar="PATH_OR_URL",
        help="Input PDF file path or URL (http/https). Supports both local files and remote URLs.",
        required=False,  # Will be validated manually to allow --validate mode
        default='/mnt/f/mywork/arxiv_proj/research-assistant/agents/paperreader/sample_pdf/2505.16938v3.pdf',
    )

    # Output configuration
    parser.add_argument(
        "--output-dir",
        type=str,
        metavar="DIR",
        help="Output directory for generated files (default: artifacts/<timestamp>)",
    )

    # LLM configuration overrides
    parser.add_argument(
        "--llm-base-url",
        type=str,
        metavar="URL",
        help="Override LLM base URL from configuration",
    )
    parser.add_argument(
        "--llm-api-key",
        type=str,
        metavar="KEY",
        help="Override LLM API key from configuration",
    )
    parser.add_argument(
        "--model",
        type=str,
        metavar="NAME",
        help="Override LLM model name from configuration",
    )

    # Execution modes
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate inputs without calling external APIs",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Validate configuration and exit (legacy mode)",
    )

    # Logging configuration
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose (DEBUG) logging output",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress INFO messages, show only WARNING and ERROR",
    )

    args = parser.parse_args()

    # Validate argument combinations
    if args.verbose and args.quiet:
        parser.error("--verbose and --quiet are mutually exclusive")

    # Determine if we're running in legacy validation mode or pipeline mode
    legacy_mode = args.validate and not args.pdf

    # In pipeline mode, --pdf is required
    if not legacy_mode and not args.pdf:
        parser.error("--pdf argument is required (or use --validate for legacy mode)")

    # Initialize logging with appropriate level
    if args.verbose:
        log_level = "DEBUG"
    elif args.quiet:
        log_level = "WARNING"
    else:
        log_level = settings.log_level

    setup_logging(log_level)

    logger.info("PaperReader v%s", __version__)
    logger.info("Configuration loaded from environment")

    # Apply configuration overrides from CLI arguments
    override_settings, config_sources = create_override_settings(args, settings)

    # Log configuration sources for transparency
    if args.llm_base_url or args.llm_api_key or args.model:
        logger.info("Configuration overrides applied from CLI")
        if args.llm_base_url:
            logger.info("  LLM Base URL: %s (CLI override)", args.llm_base_url)
        if args.llm_api_key:
            logger.info("  LLM API Key: %s (CLI override)", mask_sensitive(args.llm_api_key))
        if args.model:
            logger.info("  LLM Model: %s (CLI override)", args.model)

    # Create data directories
    try:
        settings.ensure_directories()
        logger.info("Data directories verified")
    except Exception as e:
        logger.error("Failed to create directories: %s", e)
        return 1

    # Dry-run validation mode
    if args.dry_run:
        logger.info("Running dry-run validation (no API calls)")
        success, messages = perform_dry_run(args.pdf, args.output_dir)

        print("\n🔍 Dry-Run Validation Results\n")
        for message in messages:
            print(f"  {message}")

        if success:
            print("\n✅ All validation checks passed")
            print("   Ready to process PDF (run without --dry-run)")
            return 0
        else:
            print("\n❌ Validation failed")
            print("   Fix the issues above before processing")
            return 2

    # Legacy validation mode
    if legacy_mode:
        is_valid, errors = validate_config()
        if not is_valid:
            logger.error("Configuration validation failed:")
            for error in errors:
                logger.error("  - %s", error)
            logger.info("Set environment variables or create .env file")
            logger.info("See .env.example for template")
            return 1

        print("✅ Environment setup complete")
        print("✅ Configuration loaded successfully")
        print("✅ Logging initialized")
        print("✅ Data directories created")
        print()
        print("Configuration:")
        print(f"  MinerU Token: {mask_sensitive(settings.mineru_token)}")
        print(f"  LLM API Key: {mask_sensitive(override_settings.llm_api_key)} (source: {config_sources.get('llm_api_key', 'env')})")
        print(f"  LLM Base URL: {override_settings.llm_base_url} (source: {config_sources.get('llm_base_url', 'env')})")
        print(f"  LLM Model: {override_settings.llm_model} (source: {config_sources.get('llm_model', 'env')})")
        print(f"  Log Level: {log_level}")
        return 0

    # Pipeline execution mode
    is_valid, errors = validate_config()
    if not is_valid:
        logger.error("Configuration validation failed:")
        for error in errors:
            logger.error("  - %s", error)
        logger.info("Set environment variables or create .env file")
        logger.info("See .env.example for template")
        return 1

    # Create output directory
    try:
        output_dir = create_output_directory(args.output_dir)
        logger.info("Output directory ready: %s", output_dir)
    except (PermissionError, OSError) as e:
        logger.error("Output directory error: %s", e)
        print(f"\n❌ {e}")
        return 1

    # Execute pipeline with error handling
    try:
        # Capture start timestamp
        timestamp_start = datetime.utcnow().isoformat() + "Z"
        start_time = datetime.now()

        logger.info("Starting PDF processing: %s", args.pdf)
        print(f"\n🚀 Processing PDF: {args.pdf}")
        print(f"   Output: {output_dir}\n")

        # Run pipeline (Phases 1-4: MinerU → Parsing → LLM → Enrichment)
        state = run_pipeline(args.pdf)

        # Calculate execution duration
        end_time = datetime.now()
        duration_seconds = (end_time - start_time).total_seconds()

        # Pipeline succeeded - generate all output files
        logger.info("Pipeline completed successfully")

        # Extract title from parsed PDF
        title = extract_title(state.root, args.pdf)
        logger.info("Extracted title: %s", title)

        # Write output files
        files_written = {}

        files_written["mindmap.json"] = write_json_mindmap(
            output_dir, state.mindmap_json
        )
        files_written["source_map.json"] = write_source_map(
            output_dir, state.source_map
        )

        # Count nodes for metadata
        node_count = count_mindmap_nodes(state.mindmap_json)

        files_written["metadata.json"] = write_metadata(
            output_dir=output_dir,
            pdf_source=args.pdf,
            timestamp_start=timestamp_start,
            duration_seconds=duration_seconds,
            model=override_settings.llm_model,
            llm_base_url=override_settings.llm_base_url,
            node_count=node_count,
            success=True,
            task_id=state.task_id,
            batch_id=state.batch_id,
        )

        # Display success output with traditional format
        success_output = format_success_output(
            title=title,
            node_count=node_count,
            output_dir=output_dir,
            files_written=files_written,
        )
        print(success_output)

        # Display rich tree visualization of mindmap
        console = Console()
        console.print("\n📊 [bold cyan]Mindmap Structure:[/bold cyan]\n")
        tree = build_rich_tree(state.mindmap_json)
        console.print(tree)
        console.print("")  # Empty line for spacing

        logger.info("Processing complete in %.2f seconds", duration_seconds)
        return 0

    except KeyboardInterrupt:
        logger.warning("Processing interrupted by user (Ctrl+C)")
        print("\n\n⚠️  Processing interrupted by user")
        return 130

    except Exception as e:
        logger.exception("Error during pipeline execution")

        # Map error to user-friendly message
        error_message, troubleshooting = map_error_to_message(
            e,
            default_message=f"{type(e).__name__}: {str(e)}",
        )

        # Extract diagnostic information from state if available
        validation_report = None
        if 'state' in locals() and state and hasattr(state, 'validation_report'):
            validation_report = state.validation_report
        
        diagnostic_info = get_diagnostic_info(
            validation_report,
            state_data={"error_type": type(e).__name__, "details": str(e)},
        )

        # Display error output with troubleshooting
        error_output = format_error_output(
            error_message=error_message,
            output_dir=output_dir,
            diagnostic_info=diagnostic_info,
            troubleshooting=troubleshooting,
        )
        print(error_output)

        return 1


if __name__ == "__main__":
    sys.exit(main())
