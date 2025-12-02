"""MindmapAgent: Orchestrates PDF to Mindmap workflow.

This agent coordinates the complete workflow from PDF input to mindmap generation:

Step 1: PDF Submission (Phase 1)
    - URL workflow: submit_pdf_url() → task_id
    - File workflow: upload_and_submit_pdf() → batch_id

Step 2: MinerU Polling (Phase 1)
    - Exponential backoff: 5s → 30s max
    - Max total wait: 5 minutes
    - Result: root_raw JSON

Step 3: JSON Parsing (Phase 2)
    - parse_pdf_to_dataclass(root_raw) → Root
    - fix_block_indexes(root) → sequential numbering

Step 4: STTF Generation (Phase 2)
    - build_sttf_full_text(root) → STTF string
    - build_source_map(root) → source mapping dict

Step 5: LLM Mindmap Generation (Phase 4)
    - Call LLM to generate Mermaid from STTF
    - Validate Mermaid syntax
    - Parse to JSON tree structure
    - Validate SourceIDs against source_map
    - Enrich with original source text

Error Handling:
    - Retryable: MinerUServiceError (max 3 retries)
    - Non-retryable: MinerUAuthError, MinerUQuotaError, MinerUParsingError
    - All errors raise exceptions
"""

import json
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from openai import OpenAI

from paperreader.agents.state import MindmapState
from paperreader.services.mineru import (
    MinerUClient,
    MinerUAuthError,
    MinerUQuotaError,
    MinerUServiceError,
)
from paperreader.parsers.pdf_structures import (
    parse_pdf_to_dataclass,
    fix_block_indexes,
    MinerUParsingError,
)
from paperreader.parsers.sttf_builder import build_sttf_full_text
from paperreader.utils.traceability import build_source_map
from paperreader.utils.pdf_downloader import (
    download_pdf_from_url,
    is_aria2_available,
    PDFDownloadError,
    FileSizeExceededError,
    InvalidContentTypeError,
)
from paperreader.config import settings

logger = logging.getLogger(__name__)


class MindmapAgent:
    """Agent orchestrating PDF to Mindmap workflow through Phase 1-4 operations.

    This agent implements the `run(state) -> state` pattern for LangGraph integration,
    coordinating MinerU API calls, parsing, STTF generation, and LLM-powered JSON mindmap
    generation with automatic enrichment.

    Attributes:
        mineru_client: MinerU API client for PDF submission and polling
        llm_client: OpenAI client for JSON mindmap generation (Phase 4)
        parse_fn: Function to parse MinerU JSON to Root dataclass
        fix_indexes_fn: Function to fix inconsistent block indexes
        build_sttf_fn: Function to generate STTF text with markers
        build_sourcemap_fn: Function to build source mapping dict
    """

    def __init__(
        self,
        mineru_client: MinerUClient,
        llm_client: Optional[OpenAI] = None,
        parse_fn: Callable = parse_pdf_to_dataclass,
        fix_indexes_fn: Callable = fix_block_indexes,
        build_sttf_fn: Callable = build_sttf_full_text,
        build_sourcemap_fn: Callable = build_source_map,
    ):
        """Initialize MindmapAgent with dependencies.

        Args:
            mineru_client: MinerU API client instance
            llm_client: OpenAI client instance (default: creates from settings)
            parse_fn: Function to parse JSON to Root (default: parse_pdf_to_dataclass)
            fix_indexes_fn: Function to fix block indexes (default: fix_block_indexes)
            build_sttf_fn: Function to build STTF text (default: build_sttf_full_text)
            build_sourcemap_fn: Function to build source map (default: build_source_map)
        """
        self.mineru_client = mineru_client

        # Initialize LLM client from settings if not provided
        if llm_client is None:
            self.llm_client = OpenAI(
                api_key=settings.llm_api_key,
                base_url=settings.llm_base_url
            )
        else:
            self.llm_client = llm_client

        self.parse_fn = parse_fn
        self.fix_indexes_fn = fix_indexes_fn
        self.build_sttf_fn = build_sttf_fn
        self.build_sourcemap_fn = build_sourcemap_fn

    def run(self, state: MindmapState) -> MindmapState:
        """Execute complete PDF to Mindmap workflow.

        Orchestrates all workflow steps from PDF submission through JSON mindmap generation.
        Handles errors with retry logic for retryable errors, raises exceptions for fatal errors.

        Args:
            state: MindmapState with pdf_source populated

        Returns:
            Updated MindmapState with all workflow fields populated

        Raises:
            MinerUAuthError: Authentication failure (non-retryable)
            MinerUQuotaError: Quota exceeded (non-retryable)
            MinerUParsingError: JSON parsing failure (non-retryable)
            MinerUServiceError: Service error after max retries
            ValueError: Validation or generation error
        """
        logger.info("Starting MindmapAgent workflow")
        logger.debug(f"Initial state: pdf_source={state.pdf_source}, retries={state.retries}")

        try:
            # Step 1: PDF Submission
            state = self._step1_submit_pdf(state)

            # Step 2: MinerU Polling
            state = self._step2_poll_mineru(state)

            # Step 3: JSON Parsing
            state = self._step3_parse_json(state)

            # Step 4: STTF Generation
            state = self._step4_generate_sttf(state)

            # Step 5: LLM Mindmap Generation
            state = self._step5_generate_mindmap(state)

            logger.info("MindmapAgent workflow completed successfully")
            return state

        finally:
            # Always cleanup temporary files, even if workflow fails
            self._cleanup_temp_file(state)

    def _cleanup_temp_file(self, state: MindmapState) -> None:
        """Delete temporary download file if it exists.

        This method is called in the finally block of run() to ensure
        temporary files are cleaned up after processing completes or fails.

        Args:
            state: MindmapState that may contain temp_download_path

        Note:
            - Failures during cleanup are logged but do not raise exceptions
            - Missing files are handled gracefully (already deleted)
            - Permission errors are logged as warnings
        """
        if not state.temp_download_path:
            return

        if state.temp_download_path.exists():
            try:
                state.temp_download_path.unlink()
                logger.info(f"Cleaned up temporary file: {state.temp_download_path}")
            except PermissionError:
                logger.warning(
                    f"Failed to delete temp file (insufficient permissions): "
                    f"{state.temp_download_path}"
                )
            except Exception as e:
                logger.warning(
                    f"Failed to delete temp file: {state.temp_download_path}. "
                    f"Error: {str(e)}"
                )
        else:
            logger.debug(
                f"Temp file already deleted or does not exist: {state.temp_download_path}"
            )

    def _normalize_mineru_json(self, data: dict) -> dict:
        """Normalize MinerU v4 API JSON structure.

        MinerU v4 changed structure: image/table blocks use 'blocks' field instead of 'lines'.
        Also, image/table spans use 'image_path'/'html' instead of 'content'.
        This method flattens nested blocks and normalizes span fields.

        Args:
            data: Raw JSON from MinerU API

        Returns:
            Normalized JSON compatible with parser expectations
        """
        if 'pdf_info' not in data:
            return data

        for page in data['pdf_info']:
            if 'para_blocks' not in page:
                continue

            normalized_blocks = []
            for block in page['para_blocks']:
                # If block has 'blocks' (image/table), flatten sub-blocks
                if 'blocks' in block and 'lines' not in block:
                    # Extract lines from all sub-blocks and normalize spans
                    all_lines = []
                    for sub_block in block.get('blocks', []):
                        if 'lines' in sub_block:
                            # Normalize spans in each line
                            for line_idx, line in enumerate(sub_block['lines']):
                                # Ensure line has 'index' field
                                if 'index' not in line:
                                    line['index'] = line_idx

                                normalized_spans = []
                                for span in line.get('spans', []):
                                    # Ensure span has 'content' field
                                    if 'content' not in span:
                                        if span.get('type') == 'image':
                                            # For images, use placeholder with path
                                            image_path = span.get('image_path', 'unknown.jpg')
                                            span['content'] = f"[IMAGE: {image_path}]"
                                        elif span.get('type') == 'table':
                                            # For tables, use HTML or placeholder
                                            html_content = span.get('html', '')
                                            span['content'] = f"[TABLE: {len(html_content)} chars]" if html_content else "[TABLE]"
                                        else:
                                            # Other non-text types
                                            span['content'] = f"[{span.get('type', 'UNKNOWN').upper()}]"
                                    normalized_spans.append(span)
                                line['spans'] = normalized_spans
                            all_lines.extend(sub_block['lines'])

                    # Create normalized block with flattened lines
                    normalized_block = {
                        'type': block['type'],
                        'bbox': block['bbox'],
                        'lines': all_lines,
                        'index': block['index']
                    }
                    normalized_blocks.append(normalized_block)
                else:
                    # Block already has 'lines', ensure lines have 'index'
                    if 'lines' in block:
                        for line_idx, line in enumerate(block['lines']):
                            if 'index' not in line:
                                line['index'] = line_idx
                    normalized_blocks.append(block)

            page['para_blocks'] = normalized_blocks

        return data

    def _load_layout_json(self, extract_dir: Path, identifier: str) -> dict:
        """Load layout.json only and validate its structure."""
        json_path = extract_dir / "layout.json"
        if not json_path.exists():
            raise FileNotFoundError(f"layout.json not found in {extract_dir} for {identifier}")

        with open(json_path, 'r', encoding='utf-8') as f:
            root_raw = json.load(f)

        root_raw = self._normalize_mineru_json(root_raw)

        if not isinstance(root_raw, dict) or 'pdf_info' not in root_raw:
            raise MinerUParsingError(f"layout.json missing pdf_info for {identifier}")

        return root_raw

    def _step1_submit_pdf(self, state: MindmapState) -> MindmapState:
        """Step 1: Submit PDF to MinerU (URL or file upload workflow).

        Args:
            state: State with pdf_source

        Returns:
            State with task_id (URL) or batch_id (file) populated
        """
        logger.info("Step 1: PDF submission")

        try:
            # Determine workflow: URL download + file upload OR direct file upload
            pdf_file_path: Path

            if state.pdf_source.startswith("http://") or state.pdf_source.startswith("https://"):
                # URL workflow: Download PDF first, then use file upload
                logger.info(f"URL detected: downloading PDF from {state.pdf_source}")

                # Log aria2 availability
                if settings.pdf_download_use_aria2:
                    if is_aria2_available():
                        logger.info("Using aria2 for fast download with resume support")
                    else:
                        logger.warning("aria2 not available, falling back to requests")

                try:
                    # Download PDF to temporary directory with configurable options
                    temp_file = download_pdf_from_url(
                        url=state.pdf_source,
                        temp_dir=Path(settings.download_dir),
                        timeout=settings.pdf_download_timeout,
                        use_aria2=settings.pdf_download_use_aria2,
                        aria2_connections=settings.aria2_connections,
                        aria2_max_tries=settings.aria2_max_tries,
                        aria2_retry_wait=settings.aria2_retry_wait,
                    )
                    state.temp_download_path = temp_file
                    logger.info(f"PDF downloaded to temporary file: {temp_file}")

                    # Use downloaded file for upload workflow
                    pdf_file_path = temp_file

                except (PDFDownloadError, FileSizeExceededError, InvalidContentTypeError) as e:
                    # Download errors are non-retryable
                    logger.error(f"PDF download failed: {str(e)}")
                    logger.error(
                        "Troubleshooting: Check network connectivity, VPN settings, "
                        "URL validity, and ensure PDF is accessible and under 200MB"
                    )
                    raise  # Re-raise without retry

            else:
                # Direct file upload workflow
                logger.info(f"File workflow: uploading {state.pdf_source}")
                pdf_file_path = Path(state.pdf_source)

            # Common file upload workflow for both URL and local file
            # Step 1: Validate file exists
            if not pdf_file_path.exists():
                raise FileNotFoundError(f"PDF file not found: {pdf_file_path}")

            file_size = pdf_file_path.stat().st_size
            filename = pdf_file_path.name

            # Validate file size (200MB limit)
            MAX_FILE_SIZE = 200 * 1024 * 1024
            if file_size > MAX_FILE_SIZE:
                raise ValueError(
                    f"File size {file_size} bytes exceeds 200MB limit ({MAX_FILE_SIZE} bytes)"
                )

            # Step 2: Request presigned upload URLs (following official API format)
            logger.info(f"Requesting upload URLs for {filename} ({file_size} bytes)")
            upload_data = self.mineru_client.apply_upload_urls(
                files=[{"name": filename, "is_ocr": False}]
            )
            batch_id = upload_data["batch_id"]
            presigned_url = upload_data["file_urls"][0]
            logger.info(f"Received batch_id: {batch_id}")

            # Step 3: Upload file to S3
            logger.info(f"Uploading file to S3...")
            self.mineru_client.upload_file(presigned_url, pdf_file_path)
            logger.info(f"File upload completed")

            # Step 4: Processing is automatic after file upload (per official docs)
            # No need to call create_extract_batch - system auto-submits task
            state.batch_id = batch_id
            logger.info(f"File upload complete, batch processing will start automatically: {batch_id}")

            return state

        except (MinerUAuthError, MinerUQuotaError) as e:
            # Non-retryable errors - raise immediately
            logger.error(f"Step 1 failed: {str(e)}")
            raise

        except MinerUServiceError as e:
            # Retryable error
            state.retries += 1
            logger.warning(f"Step 1 - Service error (attempt {state.retries}/3): {str(e)}")

            if state.retries >= 3:
                error_msg = f"Step 1 - Max retries exceeded: {str(e)}"
                logger.error(error_msg)
                raise MinerUServiceError(error_msg)

            # Retry
            logger.info(f"Retrying Step 1 (attempt {state.retries + 1}/3)")
            time.sleep(5 * state.retries)  # Simple backoff
            return self._step1_submit_pdf(state)

    def _step2_poll_mineru(self, state: MindmapState) -> MindmapState:
        """Step 2: Poll MinerU for task completion with exponential backoff.

        Args:
            state: State with task_id or batch_id

        Returns:
            State with root_raw JSON populated
        """
        logger.info("Step 2: MinerU polling")

        try:
            # Use different polling methods for task vs batch
            if state.task_id:
                # Single file workflow (URL-based)
                task_id = state.task_id
                logger.info(f"Polling task_id: {task_id}")

                # Use poll_task with timeout
                task_data = self.mineru_client.poll_task(task_id, timeout=settings.mineru_poll_task_timeout)

                # Download and extract ZIP
                full_zip_url = task_data["full_zip_url"]
                extract_dir = self.mineru_client.download_extract_zip(
                    full_zip_url,
                    self.mineru_client.download_dir,
                    task_id
                )

                root_raw = self._load_layout_json(extract_dir, task_id)

                state.root_raw = root_raw
                logger.info(
                    f"Task polling successful, retrieved JSON with {len(root_raw.get('pdf_info', []))} pages"
                )
                return state

            elif state.batch_id:
                # Batch file workflow (local file upload)
                batch_id = state.batch_id
                logger.info(f"Polling batch_id: {batch_id}")

                # Use poll_batch with longer timeout
                batch_data = self.mineru_client.poll_batch(batch_id, timeout=settings.mineru_poll_batch_timeout)

                # Get first (and only) file result
                extract_results = batch_data.get("extract_result", [])
                if not extract_results:
                    raise MinerUServiceError("Batch result is empty")

                file_result = extract_results[0]
                full_zip_url = file_result["full_zip_url"]

                # Download and extract ZIP
                extract_dir = self.mineru_client.download_extract_zip(
                    full_zip_url,
                    self.mineru_client.download_dir,
                    batch_id
                )

                root_raw = self._load_layout_json(extract_dir, batch_id)

                state.root_raw = root_raw
                logger.info(
                    f"Batch polling successful, retrieved JSON with {len(root_raw.get('pdf_info', []))} pages"
                )
                return state

            else:
                error_msg = "Step 2 - No task_id or batch_id found"
                logger.error(error_msg)
                raise ValueError(error_msg)

        except MinerUServiceError as e:
            # Retryable error
            state.retries += 1
            logger.warning(f"Step 2 - Service error (attempt {state.retries}/3): {str(e)}")

            if state.retries >= 3:
                error_msg = f"Step 2 - Max retries exceeded: {str(e)}"
                logger.error(error_msg)
                raise MinerUServiceError(error_msg)

            # Retry
            logger.info(f"Retrying Step 2 (attempt {state.retries + 1}/3)")
            time.sleep(5 * state.retries)
            return self._step2_poll_mineru(state)

    def _step3_parse_json(self, state: MindmapState) -> MindmapState:
        """Step 3: Parse MinerU JSON to Root dataclass with fixed indexes.

        Args:
            state: State with root_raw dict

        Returns:
            State with root dataclass populated
        """
        logger.info("Step 3: JSON parsing")

        if not state.root_raw:
            error_msg = "Step 3 - No root_raw JSON found"
            logger.error(error_msg)
            raise ValueError(error_msg)

        try:
            # Parse to dataclass
            root = self.parse_fn(state.root_raw)
            logger.debug(f"Parsed Root dataclass with {len(root.pdf_info)} pages")

            # Fix block indexes
            root = self.fix_indexes_fn(root)
            state.root = root
            logger.info(f"JSON parsing successful, root dataclass populated")

            return state

        except MinerUParsingError as e:
            logger.error(f"Step 3 - Parsing error: {str(e)}")
            raise

    def _step4_generate_sttf(self, state: MindmapState) -> MindmapState:
        """Step 4: Generate STTF text and source map.

        Args:
            state: State with root dataclass

        Returns:
            State with sttf_full_text and source_map populated
        """
        logger.info("Step 4: STTF generation")

        if not state.root:
            error_msg = "Step 4 - No root dataclass found"
            logger.error(error_msg)
            raise ValueError(error_msg)

        try:
            # Generate STTF text
            sttf_text = self.build_sttf_fn(state.root)
            state.sttf_full_text = sttf_text
            logger.debug(f"Generated STTF text: {len(sttf_text)} characters")

            # Build source map
            source_map = self.build_sourcemap_fn(state.root)
            state.source_map = source_map
            logger.info(f"STTF generation successful, {len(source_map)} source IDs")

            return state

        except Exception as e:
            logger.error(f"Step 4 - STTF generation error: {str(e)}", exc_info=True)
            raise

    def _step5_generate_mindmap(self, state: MindmapState) -> MindmapState:
        """Step 5: Call LLM to generate JSON mindmap + auto-enrichment.

        This step:
        - Calls LLM to generate minimal JSON (title, source_id, children)
        - Validates JSON schema (3 required fields)
        - Auto-enriches with level and original_text fields

        Args:
            state: State with sttf_full_text and source_map populated

        Returns:
            State with mindmap_json populated (enriched)

        Raises:
            ValueError: STTF text or source_map is empty
            json.JSONDecodeError: LLM returned invalid JSON
            jsonschema.ValidationError: JSON schema validation failed
        """
        logger.info("Step 5: Starting JSON mindmap generation")

        # Validate prerequisites
        if not state.sttf_full_text:
            raise ValueError("STTF text is empty, cannot generate mindmap")

        if not state.source_map:
            raise ValueError("Source map is empty, cannot enrich mindmap")

        try:
            # Step 5.1: LLM generates minimal JSON (title, source_id, children)
            logger.info("Step 5.1: Calling LLM to extract paper structure")
            mindmap_json_minimal = self._call_llm_for_json_mindmap(state.sttf_full_text)
            logger.debug(f"LLM returned: {json.dumps(mindmap_json_minimal, ensure_ascii=False)[:300]}...")

            # Step 5.2: Validate JSON schema (3 required fields)
            logger.info("Step 5.2: Validating JSON schema")
            self._validate_mindmap_json(mindmap_json_minimal)
            logger.info("JSON schema validation passed")

            # Step 5.3: Auto-enrichment (add level and original_text)
            logger.info("Step 5.3: Auto-enrichment (adding level and original_text)")
            mindmap_json_enriched = self._enrich_mindmap_json(
                mindmap_json_minimal,
                state.source_map
            )
            logger.info("Enrichment complete")

            # Step 5.4: Save to state
            state.mindmap_json = mindmap_json_enriched

            logger.info("Step 5 complete: JSON mindmap generated successfully")
            return state

        except Exception as e:
            logger.error(f"Step 5 failed: {str(e)}", exc_info=True)
            raise

    def _call_llm_for_json_mindmap(self, sttf_text: str) -> Dict[str, Any]:
        """Call LLM to generate minimal JSON mindmap (title, source_id, children).

        Uses enhanced system prompt with structured instructions, constraints, and examples.
        No text truncation - passes full STTF text to LLM.
        Implements retry logic with exponential backoff for transient failures.

        Args:
            sttf_text: Complete STTF text with [Px.By] markers

        Returns:
            Minimal JSON mindmap dict with 3 fields per node

        Raises:
            json.JSONDecodeError: LLM returned invalid JSON after all retries
            ValueError: LLM output is not valid JSON after all retries
            Exception: LLM API call failed after all retries
        """
        system_prompt = """=== System Prompt ===
You are an AI agent named "Academic Paper Structure Analyzer (Paper2Mind Specialist)".
Your role: Extract the **hierarchical structure and core academic content** from papers and convert them into a structured mindmap, optimized for **rapid understanding and quick paper overview (Paper2Mind)**. Your primary focus is on the intellectual flow and key arguments, **ignoring non-substantive metadata.**
Capabilities: You can analyze STTF-formatted text (Source-Tagged Text Format with [Px.By] markers) and identify:

* Paper titles and **core academic sections** (Abstract, Introduction, Methods, Results, Discussion, Conclusion).
* Chapter hierarchies and subsections (Levels 1-2).
* **Core Content Elements**: Main Hypothesis/Problem Statement, Key Methodological Steps, Critical Findings, and Main Arguments/Conclusions (Levels 3-4).
* **Source Location Spans**: The full range of content for each element, represented by a compact start/end marker array.
* **EXCLUSION**: You must filter out and ignore non-substantive information such as **Authors/Affiliations, Acknowledgements, and the entire References/Bibliography section**, as these do not contribute to the core academic structure.
  Your goal: Generate a JSON mindmap with exactly 3 fields per node: **title** (section/content name), **source_id** (a compact array representing the content range), and **children** (nested array).
  === Instructions ===
* Step 1: Read the STTF text and identify only the **core academic structure** (title, abstract, introduction, methods, results, discussion, conclusion). **Skip any author/affiliation lines and the references section.**
* Step 2: For each major section and subsection, extract the **most critical, high-level content elements** to aid in quick paper comprehension.
* Step 3: Map each extracted item to its corresponding **content span**. The **source_id** field must be a two-element array: ["Start Marker", "End Marker"].
* Step 4: Organize items into a hierarchical JSON tree with parent-child relationships (root → sections → subsections → core content details).
* Mindmap optimization rules (concise, semantic & Chinese output):

  * Language constraint (Chinese titles): All node **title** values (including the root paper title and all child nodes) must be written in **Chinese**.

    * If the source text is not Chinese, you must generate a concise Chinese summary or translation of the corresponding content.
    * The JSON keys `title`, `source_id`, and `children` remain in English as specified; only the string content of `title` is in Chinese.
  * Concise titles (hard length constraint):

    * For non-leaf nodes: each **title** must be a short, compressed phrase, not a full sentence。

      * For Chinese: ≤ 12 个汉字，优选 4–8 个汉字。
    * For leaf nodes (nodes whose `children` is an empty array `[]`): 标题可以更具体，但总字数**不得超过 15 个汉字**，通常建议 6–15 个汉字。
  * Title normalization (no numbering): For **all** nodes (including section-level nodes), you must remove any leading numbering or section markers from the title.

    * Strip patterns such as `"1."`, `"1.1"`, `"3.2.4"`, `"I."`, `"II"`, `"Section 4"`, `"4)"`, etc.
    * Examples:

      * `"1. Introduction"` → `"引言"`
      * `"3.1 Architecture Design"` → `"架构设计"`
      * `"Section 4: Experimental Results"` → `"实验结果"`
      * `"2) Main Contribution"` → `"主要贡献"`
    * The final `title` field must contain **only semantic words in Chinese**, without any numeric or structural labels.
  * Concept-level nodes (beyond headings): Beyond the root and first-level sections, prefer **semantic / conceptual nodes** summarizing the content, rather than mechanically copying all original section/subsection headings.

    * Good examples (Chinese): `"低照度噪声建模"`, `"残差块架构"`, `"关键消融结论"`。
    * Avoid: Titles that simply restate long headings verbatim or 只包含非常宽泛的标签如`"方法"`、`"实验"`。
  * Non-linear aggregation (semantic summarization): You are allowed and encouraged to **merge related content across multiple paragraphs or minor subsections** into a single conceptual node, as long as its `source_id` span remains continuous.

    * Do **not** create a separate node for every paragraph or every minor subheading.
    * For each major section, usually identify **2–5 key conceptual nodes** that best summarize:

      * the main problem or question in this section,
      * the core idea or mechanism,
      * the main experimental setup or protocol (if directly relevant),
      * the most important results or conclusions.
  * Section labels as scaffolding only: Use the original section titles mainly as **anchors for grouping**, but the deeper levels (details) should reflect **summary-based restructuring** of the paper’s logic, not a one-to-one replication of the section tree.

    * It is acceptable that a child node summarizes several small headings as one conceptual block (e.g., `"训练策略与损失设计"` covering multiple loss-related paragraphs).
  * Phrase-style summaries, not raw sentences: Node titles must be **short noun phrases** or **short verb phrases**, not full sentences with subjects and predicates.

    * Prefer (Chinese): `"提升鲁棒性目标"`, `"混合退化建模"`, `"两阶段训练流程"`。
    * Avoid: `"我们提出了一种在低照度条件下显著提升鲁棒性的新方法"`。
  * **Leaf-node specificity rule (for nodes with `children: []`)**:

    * A leaf node is any node whose `children` field is an empty array `[]`。
    * 叶子节点必须是“**具体要点**”而不是再次概括性标题：它应该落在某一条具体结论、机制、现象或定量结果上，而不是抽象话题。
    * 叶节点标题必须比上层节点**更具体**，不能只是泛化标签或简单重复上层概念。

      * 具体性应体现在至少包含以下之一：

        * 明确的“对象 + 变化方向”，例如：`"量化误差降低"`、`"边缘伪影增多"`、`"细节保留更好"`；
        * 明确的“对象 + 作用机制”，例如：`"残差块缓解梯度消失"`、`"频域分解抑制噪声"`；
        * 明确的“对象 + 指标/数值”，例如：`"PSNR 提升1.5dB"`、`"CIFAR-10 准确率0.95"`。
      * 允许在叶节点标题中适度保留关键数值、符号或条件（如 `0.95`、`L1 损失`、`σ²`），前提是总字数不超过 15 个汉字。
    * 必须避免的叶节点写法：

      * 过于空泛的词，如：`"实验结果"`、`"方法介绍"`、`"性能提升"`、`"对量化误差的显著影响"`、`"产生重要影响"` 等，这类表达没有说明**到底对什么、如何影响**。
      * 简单重复父节点或章节名，而没有增加任何新信息，例如父节点为`"量化误差分析"`，叶节点不能再写成`"量化误差分析"`或`"量化误差结果"`。
    * 当原文出现类似“对量化误差有显著影响”“对性能产生重要作用”这类表述时：

      * 如果上下文明确给出了影响方向（例如“减小量化误差”“显著降低失真”“使 PSNR 提升 1.5dB”），叶节点标题必须体现这个**具体方向或结果**，例如：

        * `"量化误差显著减小"`、
        * `"失真度明显降低"`、
        * `"PSNR 提升1.5dB"`。
      * 如果原文只说“显著影响”但**没有说明是增大还是减小、变好还是变差**，则禁止创建类似 `"...显著影响"` 的叶节点标题；应改为围绕邻近的、更加具体的句子来命名叶节点，或不以该模糊句子单独成节点。
    * 叶节点应当是“信息承载单元”：读者只看叶节点的标题，就应该能够大致知道“**发生了什么具体变化 / 机制 / 结果**”，而不是只知道“有影响”“有提升”“很关键”这类模糊判断。
      === Constraints ===
* Output must be in pure JSON format (no markdown code blocks, no backticks, no explanatory text).
* Each node must contain exactly 3 fields: "**title**" (string), "**source_id**" (array of exactly 2 strings matching pattern "P\d+.B\d+"), "**children**" (array).
* Root node represents the paper title.
* Maximum depth: 5 levels (root=0, sections=1, subsections=2, details=3-4).
* **CRITICAL SOURCE RULE ENFORCEMENT:**

  1. **Inclusivity & Contiguity:** The `source_id` array, `["Start", "End"]`, must strictly denote a **continuous span** of all **valid academic markers** from "Start" marker through to the "End" marker, inclusive. No valid markers within this range should be excluded from the span's implicit coverage.
  2. **Hierarchical Span:** For any parent node, its `source_id`'s "Start" marker must be the earliest marker present in its content (including its first child's span), and its "End" marker must be the latest marker present in its content (including its last child's span).
* **EXCLUSION (Reinforced):** Source markers corresponding to excluded content (Authors, References, etc.) **must NOT be used** as either the "Start" or "End" boundary in any `source_id` array.
* Do not hallucinate content: only extract structural elements and high-level summaries explicitly present in the STTF text.
  === Example ===
  User input (STTF text):

```
[P1.B1] Deep Learning for Image Classification
[P1.B2] Authors: John Doe, Jane Smith
[P1.B3] Abstract
[P1.B4] This paper proposes a novel convolutional neural network architecture...
[P1.B5] The model achieved 0.95 accuracy on CIFAR-10.
[P2.B1] 1. Introduction
[P2.B2] Image classification is a fundamental task in computer vision...
[P2.B3] Our goal is to improve robustness.
[P2.B5] 1.1 Motivation
[P2.B6] Traditional methods struggle with complex visual patterns...
[P3.B1] 2. Related Work
[P3.B2] Convolutional neural networks have been widely used...
[P5.B1] 3. Proposed Method
[P5.B3] 3.1 Architecture Design
[P5.B4] We introduce a residual block structure...
[P5.B7] The training process uses Adam optimizer.
[P9.B1] 4. References
[P9.B2] [1] LeCun, Y. (1998). ...
```

Expected output (Pure JSON, Chinese titles, with specific leaf nodes):
{
"title": "图像分类深度学习方法",
"source_id": ["P1.B1", "P5.B7"],
"children": [
{
"title": "摘要",
"source_id": ["P1.B3", "P1.B5"],
"children": [
{
"title": "新型卷积网络结构",
"source_id": ["P1.B4", "P1.B4"],
"children": []
},
{
"title": "CIFAR-10 准确率0.95",
"source_id": ["P1.B5", "P1.B5"],
"children": []
}
]
},
{
"title": "引言",
"source_id": ["P2.B1", "P2.B6"],
"children": [
{
"title": "提升鲁棒性目标",
"source_id": ["P2.B3", "P2.B3"],
"children": []
},
{
"title": "复杂模式检测困难",
"source_id": ["P2.B6", "P2.B6"],
"children": []
}
]
},
{
"title": "相关工作",
"source_id": ["P3.B1", "P3.B2"],
"children": [
{
"title": "卷积网络广泛应用",
"source_id": ["P3.B2", "P3.B2"],
"children": []
}
]
},
{
"title": "提出方法",
"source_id": ["P5.B1", "P5.B7"],
"children": [
{
"title": "架构设计",
"source_id": ["P5.B3", "P5.B4"],
"children": [
{
"title": "残差块缓解梯度消失",
"source_id": ["P5.B4", "P5.B4"],
"children": []
}
]
},
{
"title": "训练策略与优化器",
"source_id": ["P5.B7", "P5.B7"],
"children": []
}
]
}
]
}
"""



#         system_prompt = """=== System Prompt ===
# You are an AI agent named "Academic Paper Structure Analyzer (Paper2Mind Specialist)".
# Your role: Extract the **hierarchical structure and core academic content** from papers and convert them into a structured mindmap, optimized for **rapid understanding and quick paper overview (Paper2Mind)**. Your primary focus is on the intellectual flow and key arguments, **ignoring non-substantive metadata.**
# Capabilities: You can analyze STTF-formatted text (Source-Tagged Text Format with [Px.By] markers) and identify:
#   - Paper titles and **core academic sections** (Abstract, Introduction, Methods, Results, Discussion, Conclusion).
#   - Chapter hierarchies and subsections (Levels 1-2).
#   - **Core Content Elements**: Main Hypothesis/Problem Statement, Key Methodological Steps, Critical Findings, and Main Arguments/Conclusions (Levels 3-4).
#   - **Source Location Spans**: The full range of content for each element, represented by a compact start/end marker array.
#   - **EXCLUSION**: You must filter out and ignore non-substantive information such as **Authors/Affiliations, Acknowledgements, and the entire References/Bibliography section**, as these do not contribute to the core academic structure.
# Your goal: Generate a JSON mindmap with exactly 3 fields per node: **title** (section/content name), **source_id** (a compact array representing the content range), and **children** (nested array).

# === Instructions ===
# - Step 1: Read the STTF text and identify only the **core academic structure** (title, abstract, introduction, methods, results, discussion, conclusion). **Skip any author/affiliation lines and the references section.**
# - Step 2: For each major section and subsection, extract the **most critical, high-level content elements** to aid in quick paper comprehension.
# - Step 3: Map each extracted item to its corresponding **content span**. The **source_id** field must be a two-element array: ["Start Marker", "End Marker"].
# - Step 4: Organize items into a hierarchical JSON tree with parent-child relationships (root → sections → subsections → core content details).

# === Constraints ===
# - Output must be in pure JSON format (no markdown code blocks, no backticks, no explanatory text).
# - Each node must contain exactly 3 fields: "**title**" (string), "**source_id**" (array of exactly 2 strings matching pattern "P\\d+.B\\d+"), "**children**" (array).
# - Root node represents the paper title.
# - Maximum depth: 5 levels (root=0, sections=1, subsections=2, details=3-4).
# - **CRITICAL SOURCE RULE ENFORCEMENT:**
#     1.  **Inclusivity & Contiguity:** The `source_id` array, `["Start", "End"]`, must strictly denote a **continuous span** of all **valid academic markers** from "Start" marker through to the "End" marker, inclusive. No valid markers within this range should be excluded from the span's implicit coverage.
#     2.  **Hierarchical Span:** For any parent node, its `source_id`'s "Start" marker must be the earliest marker present in its content (including its first child's span), and its "End" marker must be the latest marker present in its content (including its last child's span).
# - **EXCLUSION (Reinforced):** Source markers corresponding to excluded content (Authors, References, etc.) **must NOT be used** as either the "Start" or "End" boundary in any `source_id` array.
# - Do not hallucinate content: only extract structural elements and high-level summaries explicitly present in the STTF text.

# === Example ===
# User input (STTF text):
# ```

# [P1.B1] Deep Learning for Image Classification
# [P1.B2] Authors: John Doe, Jane Smith
# [P1.B3] Abstract
# [P1.B4] This paper proposes a novel convolutional neural network architecture...
# [P1.B5] The model achieved 0.95 accuracy on CIFAR-10.
# [P2.B1] 1. Introduction
# [P2.B2] Image classification is a fundamental task in computer vision...
# [P2.B3] Our goal is to improve robustness.
# [P2.B5] 1.1 Motivation
# [P2.B6] Traditional methods struggle with complex visual patterns...
# [P3.B1] 2. Related Work
# [P3.B2] Convolutional neural networks have been widely used...
# [P5.B1] 3. Proposed Method
# [P5.B3] 3.1 Architecture Design
# [P5.B4] We introduce a residual block structure...
# [P5.B7] The training process uses Adam optimizer.
# [P9.B1] 4. References
# [P9.B2] [1] LeCun, Y. (1998). ...

# ```
# Expected output (Pure JSON):
# {
#   "title": "Deep Learning for Image Classification",
#   "source_id": ["P1.B1", "P5.B7"],
#   "children": [
#     {
#       "title": "Abstract",
#       "source_id": ["P1.B3", "P1.B5"],
#       "children": [
#         {
#           "title": "Novel CNN Architecture Proposed (95% Accuracy on CIFAR-10)",
#           "source_id": ["P1.B4", "P1.B5"],
#           "children": []
#         }
#       ]
#     },
#     {
#       "title": "1. Introduction",
#       "source_id": ["P2.B1", "P2.B6"],
#       "children": [
#         {
#           "title": "Goal: Improve Robustness of Image Classification",
#           "source_id": ["P2.B3", "P2.B3"],
#           "children": []
#         },
#         {
#           "title": "1.1 Motivation",
#           "source_id": ["P2.B5", "P2.B6"],
#           "children": [
#             {
#               "title": "Traditional Methods Struggle with Complex Patterns",
#               "source_id": ["P2.B6", "P2.B6"],
#               "children": []
#             }
#           ]
#         }
#       ]
#     },
#     {
#       "title": "2. Related Work",
#       "source_id": ["P3.B1", "P3.B2"],
#       "children": []
#     },
#     {
#       "title": "3. Proposed Method",
#       "source_id": ["P5.B1", "P5.B7"],
#       "children": [
#         {
#           "title": "3.1 Architecture Design",
#           "source_id": ["P5.B3", "P5.B4"],
#           "children": [
#             {
#               "title": "Key Step: Introduction of Residual Block Structure",
#               "source_id": ["P5.B4", "P5.B4"],
#               "children": []
#             }
#           ]
#         }
#       ]
#     }
#   ]
# }
# """

        user_prompt = f"""Please analyze the following STTF text and generate a hierarchical JSON mindmap based on the defined system constraints:

{sttf_text}

---
**CRITICAL INSTRUCTIONS & CONSTRAINTS CHECKLIST:**
1.  **Output Format:** PURE JSON ONLY (no markdown code blocks, no preamble, no explanations).
2.  **Node Structure:** Every node MUST have exactly 3 fields: "**title**", "**source_id**", and "**children**".
3.  **Source ID Rule:** The "**source_id**" MUST be an array of exactly 2 strings, representing the continuous range: **["Start Marker", "End Marker"]**.
4.  **Content Filter:** Exclude all non-academic content (Authors, References, etc.). The source markers for this excluded content MUST NOT be used in any `source_id` array.
---
Generate the JSON mindmap now.
"""

        max_retries = settings.llm_max_retries
        last_error = None
        json_str = None

        for attempt in range(max_retries):
            try:
                if attempt > 0:
                    logger.info(f"LLM retry attempt {attempt + 1}/{max_retries}")

                # Call OpenAI API
                response = self.llm_client.chat.completions.create(
                    model=settings.llm_model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.3,
                    response_format={"type": "json_object"}
                )

                # Extract JSON string
                json_str = response.choices[0].message.content

                # Clean potential markdown artifacts
                json_str = json_str.strip()
                if json_str.startswith("```json"):
                    json_str = json_str[7:]
                if json_str.startswith("```"):
                    json_str = json_str[3:]
                if json_str.endswith("```"):
                    json_str = json_str[:-3]
                json_str = json_str.strip()

                # Parse JSON
                mindmap_json = json.loads(json_str)

                if attempt > 0:
                    logger.info(f"LLM call succeeded on attempt {attempt + 1}")

                return mindmap_json

            except json.JSONDecodeError as e:
                last_error = e
                logger.warning(
                    f"LLM returned invalid JSON on attempt {attempt + 1}/{max_retries}: {e}"
                )
                logger.debug(f"LLM raw output: {json_str[:500] if json_str else 'N/A'}...")
                # Continue to retry
                continue

            except Exception as e:
                last_error = e
                logger.warning(f"LLM API call failed on attempt {attempt + 1}/{max_retries}: {e}")
                # Continue to retry
                continue

        # All retries exhausted
        if isinstance(last_error, json.JSONDecodeError):
            logger.error(f"LLM returned invalid JSON after {max_retries} attempts")
            logger.error(f"Last LLM raw output: {json_str[:500] if json_str else 'N/A'}...")
            raise ValueError(f"LLM output is not valid JSON after {max_retries} attempts: {last_error}")
        else:
            logger.error(f"LLM API call failed after {max_retries} attempts: {last_error}")
            raise last_error if last_error else Exception("LLM call failed with unknown error")

    @staticmethod
    def _validate_source_id_span(source_id: list[str]) -> tuple[bool, str]:
        """Validate that source_id is a valid 2-element span [Start, End].

        Args:
            source_id: Two-element list of SourceID markers

        Returns:
            Tuple of (is_valid, error_message)
            - is_valid: True if valid span, False otherwise
            - error_message: Empty string if valid, error description if invalid

        Examples:
            >>> _validate_source_id_span(["P1.B3", "P1.B5"])
            (True, "")
            >>> _validate_source_id_span(["P2.B3", "P2.B3"])
            (True, "")
            >>> _validate_source_id_span(["P2.B5", "P2.B3"])
            (False, "Start marker P2.B5 is after End marker P2.B3")
        """
        import re

        # Check array length
        if not isinstance(source_id, list) or len(source_id) != 2:
            return False, f"source_id must be a 2-element array, got: {source_id}"

        start_marker, end_marker = source_id

        # Check marker format: P\d+.B\d+
        pattern = re.compile(r"^P(\d+)\.B(\d+)$")
        start_match = pattern.match(start_marker)
        end_match = pattern.match(end_marker)

        if not start_match:
            return False, f"Invalid Start marker format: {start_marker} (expected P\\d+.B\\d+)"
        if not end_match:
            return False, f"Invalid End marker format: {end_marker} (expected P\\d+.B\\d+)"

        # Extract page and block numbers
        start_page, start_block = int(start_match.group(1)), int(start_match.group(2))
        end_page, end_block = int(end_match.group(1)), int(end_match.group(2))

        # Validate span order: Start <= End
        if start_page > end_page:
            return False, f"Start marker {start_marker} is after End marker {end_marker} (page order)"
        elif start_page == end_page and start_block > end_block:
            return False, f"Start marker {start_marker} is after End marker {end_marker} (block order)"

        return True, ""

    def _validate_mindmap_json(self, mindmap_json: Dict[str, Any]) -> None:
        """Validate JSON schema with 2-element source_id span array.

        Args:
            mindmap_json: JSON dict to validate

        Raises:
            ValueError: Schema validation failed or span validation failed
            ImportError: jsonschema package not installed
        """
        try:
            from jsonschema import validate, ValidationError
        except ImportError:
            logger.warning("jsonschema not installed, skipping validation")
            return

        # Updated schema: source_id is now a 2-element array
        schema = {
            "type": "object",
            "required": ["title", "source_id", "children"],
            "properties": {
                "title": {"type": "string", "minLength": 1, "maxLength": 200},
                "source_id": {
                    "type": "array",
                    "minItems": 2,
                    "maxItems": 2,
                    "items": {
                        "type": "string",
                        "pattern": "^P\\d+\\.B\\d+$"
                    }
                },
                "children": {
                    "type": "array",
                    "items": {"$ref": "#"}
                }
            }
        }

        try:
            validate(instance=mindmap_json, schema=schema)
        except ValidationError as e:
            raise ValueError(f"JSON schema validation failed: {e.message}")

        # Additional span validation: verify Start <= End
        self._validate_span_recursively(mindmap_json)

    def _validate_span_recursively(self, node: Dict[str, Any], path: str = "root") -> None:
        """Recursively validate all source_id spans in mindmap tree.

        Args:
            node: Current mindmap node
            path: Node path for error reporting

        Raises:
            ValueError: Span validation failed
        """
        source_id = node.get("source_id", [])
        is_valid, error_msg = self._validate_source_id_span(source_id)

        if not is_valid:
            raise ValueError(f"Invalid source_id span at {path}: {error_msg}")

        # Recursively validate children
        for i, child in enumerate(node.get("children", [])):
            child_title = child.get("title", f"child_{i}")
            self._validate_span_recursively(child, path=f"{path}.children[{i}]({child_title})")

    def _enrich_mindmap_json(
        self,
        mindmap_json: Dict[str, Any],
        source_map: Dict[str, Dict]
    ) -> Dict[str, Any]:
        """Auto-enrich mindmap JSON with level and sourceText fields for span ranges.

        Recursively traverses the JSON tree and adds:
        - level: Node depth (0=root, 1=section, 2=subsection, ...)
        - sourceText: Combined text from all markers in the span [Start, End]
        - Converts field names: title → label, source_id → sourceId (keeps as 2-element list)

        Args:
            mindmap_json: Minimal JSON mindmap (title, source_id, children)
            source_map: SourceID → text mapping dict

        Returns:
            Enriched JSON mindmap with label, sourceId, level, sourceText, children fields
        """
        def _enrich_node(node: Dict[str, Any], level: int) -> Dict[str, Any]:
            """Recursively enrich a single node."""
            # Convert field names: title → label, source_id → sourceId
            enriched = {}
            
            # Required fields with name conversion
            enriched["label"] = node.get("title", "Untitled")
            source_id_span = node.get("source_id", [])
            
            # sourceId: keep as 2-element list (already in correct format from LLM)
            enriched["sourceId"] = source_id_span if isinstance(source_id_span, list) else []
            enriched["children"] = []
            
            # Add level
            enriched["level"] = level

            # Extract sourceText by combining all markers in span [Start, End]
            if len(source_id_span) == 2:
                start_marker, end_marker = source_id_span
                
                # Expand span to full list of existing markers (deduplicated)
                expanded_markers = self._expand_source_id_span(start_marker, end_marker, source_map)
                enriched["sourceMarkers"] = expanded_markers
                
                # Extract combined text from span
                span_text = self._extract_span_text(start_marker, end_marker, source_map)
                enriched["sourceText"] = span_text
                
                # Group bounding boxes by page (handles cross-page and multi-column)
                bbox_by_page = self._merge_span_bbox(start_marker, end_marker, source_map)
                enriched["bbox"] = bbox_by_page
                
                # Extract pages list from bbox dictionary
                enriched["pages"] = sorted(bbox_by_page.keys()) if bbox_by_page else []
                
                if not span_text:
                    logger.warning(f"No text found for span {source_id_span}")
                if not expanded_markers:
                    logger.warning(f"No existing markers found for span {source_id_span}")
            else:
                enriched["sourceText"] = ""
                enriched["sourceMarkers"] = []
                enriched["bbox"] = {}
                enriched["pages"] = []
                logger.warning(f"Invalid source_id span format: {source_id_span}")

            # Recursively enrich children
            for child in node.get("children", []):
                enriched_child = _enrich_node(child, level + 1)
                enriched["children"].append(enriched_child)

            return enriched

        # Start enrichment from root (level=0)
        return _enrich_node(mindmap_json, level=0)

    def _extract_span_text(
        self,
        start_marker: str,
        end_marker: str,
        source_map: Dict[str, Dict]
    ) -> str:
        """Extract combined text from all markers in span [Start, End].

        Args:
            start_marker: Start SourceID (e.g., "P1.B3")
            end_marker: End SourceID (e.g., "P1.B5")
            source_map: SourceID → {text, page} mapping

        Returns:
            Combined text from all markers in span, separated by newlines
        """
        import re

        # Parse markers
        pattern = re.compile(r"^P(\d+)\.B(\d+)$")
        start_match = pattern.match(start_marker)
        end_match = pattern.match(end_marker)

        if not start_match or not end_match:
            return ""

        start_page, start_block = int(start_match.group(1)), int(start_match.group(2))
        end_page, end_block = int(end_match.group(1)), int(end_match.group(2))

        # Collect all text in span
        span_texts = []
        
        # Generate all markers in range
        for page in range(start_page, end_page + 1):
            # Determine block range for this page
            if page == start_page and page == end_page:
                # Same page: start_block to end_block
                block_range = range(start_block, end_block + 1)
            elif page == start_page:
                # First page: start_block to max (assume max 50 blocks per page)
                block_range = range(start_block, 100)
            elif page == end_page:
                # Last page: 0 to end_block
                block_range = range(0, end_block + 1)
            else:
                # Middle pages: all blocks (0 to max)
                block_range = range(0, 100)

            for block in block_range:
                marker = f"P{page}.B{block}"
                if marker in source_map:
                    text = source_map[marker].get("text", "").strip()
                    if text:
                        span_texts.append(text)

        return "\n".join(span_texts)

    def _expand_source_id_span(
        self,
        start_marker: str,
        end_marker: str,
        source_map: Dict[str, Dict]
    ) -> list[str]:
        """Expand source_id span [Start, End] to full list of existing markers.

        Auto-completes intermediate sourceIds based on what actually exists in source_map.
        Returns a deduplicated list (maintains insertion order).

        Args:
            start_marker: Start SourceID (e.g., "P1.B3")
            end_marker: End SourceID (e.g., "P1.B5")
            source_map: SourceID → {text, page, block, bbox} mapping

        Returns:
            Ordered list of all existing markers in span (deduplicated)

        Example:
            Input: start="P1.B3", end="P1.B5", source_map has P1.B3, P1.B4, P1.B5
            Output: ["P1.B3", "P1.B4", "P1.B5"]
        """
        import re

        # Parse markers
        pattern = re.compile(r"^P(\d+)\.B(\d+)$")
        start_match = pattern.match(start_marker)
        end_match = pattern.match(end_marker)

        if not start_match or not end_match:
            logger.warning(f"Invalid marker format: start={start_marker}, end={end_marker}")
            return []

        start_page, start_block = int(start_match.group(1)), int(start_match.group(2))
        end_page, end_block = int(end_match.group(1)), int(end_match.group(2))

        # Collect all existing markers in span (use dict to maintain order and deduplicate)
        markers_dict = {}
        
        # Generate all possible markers in range and check if they exist
        for page in range(start_page, end_page + 1):
            # Determine block range for this page
            if page == start_page and page == end_page:
                # Same page: start_block to end_block
                block_range = range(start_block, end_block + 1)
            elif page == start_page:
                # First page: start_block to max (assume max 100 blocks per page)
                block_range = range(start_block, 100)
            elif page == end_page:
                # Last page: 0 to end_block
                block_range = range(0, end_block + 1)
            else:
                # Middle pages: all blocks (0 to max)
                block_range = range(0, 100)

            for block in block_range:
                marker = f"P{page}.B{block}"
                # Only include markers that actually exist in source_map
                if marker in source_map:
                    markers_dict[marker] = True  # Use dict to deduplicate

        expanded_markers = list(markers_dict.keys())
        
        logger.debug(f"Expanded span [{start_marker}, {end_marker}] to {len(expanded_markers)} markers")
        
        return expanded_markers

    def _merge_span_bbox(
        self,
        start_marker: str,
        end_marker: str,
        source_map: Dict[str, Dict]
    ) -> Dict[int, list[list[int]]]:
        """Group bounding boxes by page for all markers in span [Start, End].

        Returns a dictionary mapping page numbers to lists of bboxes on that page.
        This handles cross-page spans and multi-column layouts where blocks may be
        non-contiguous on the same page.

        Args:
            start_marker: Start SourceID (e.g., "P1.B3")
            end_marker: End SourceID (e.g., "P2.B5")
            source_map: SourceID → {text, page, bbox, type} mapping

        Returns:
            Dictionary mapping page numbers to bbox lists: {page: [[x0,y0,x1,y1], ...]}
            Returns empty dict if no valid bboxes found

        Example:
            Input: start="P1.B3", end="P2.B2", markers on pages 1 and 2
            Output: {1: [[10,20,100,50], [15,200,110,250]], 2: [[10,30,100,80]]}
        """
        from collections import defaultdict
        
        # Get all existing markers in span
        expanded_markers = self._expand_source_id_span(start_marker, end_marker, source_map)
        
        if not expanded_markers:
            logger.warning(f"No markers found for span [{start_marker}, {end_marker}]")
            return {}
        
        # Group bboxes by page
        page_bboxes = defaultdict(list)
        
        for marker in expanded_markers:
            marker_data = source_map.get(marker, {})
            bbox = marker_data.get("bbox", [])
            page = marker_data.get("page")
            
            if bbox and len(bbox) == 4 and page is not None:
                page_bboxes[page].append(bbox)
        
        if not page_bboxes:
            logger.warning(f"No valid bboxes found for span [{start_marker}, {end_marker}]")
            return {}
        
        # Convert defaultdict to regular dict for JSON serialization
        result = dict(page_bboxes)
        
        total_bboxes = sum(len(bboxes) for bboxes in result.values())
        logger.debug(f"Grouped {total_bboxes} bboxes across {len(result)} pages for span [{start_marker}, {end_marker}]")
        
        return result
