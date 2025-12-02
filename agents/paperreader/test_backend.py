#!/usr/bin/env python3
"""FastAPI Backend Testing Tool for PaperReader.

This tool provides systematic testing of the FastAPI service endpoints,
supporting both local PDF file uploads and remote URL submissions.

Usage Examples:
    # Test local PDF file upload
    python test_backend.py --test-mode upload --local-pdf sample.pdf

    # Test remote PDF URL submission
    python test_backend.py --test-mode url --pdf-url https://arxiv.org/pdf/2301.12345.pdf

    # Test both endpoints sequentially
    python test_backend.py --test-mode both --local-pdf sample.pdf --pdf-url https://example.com/paper.pdf

    # Configure custom API URL
    python test_backend.py --api-url http://localhost:9000 --test-mode url --pdf-url https://example.com/test.pdf

    # Disable polling (just submit and exit)
    python test_backend.py --test-mode upload --local-pdf sample.pdf --no-poll

Requirements:
    - requests library (pip install requests)
    - FastAPI service running on configured URL (default: http://localhost:8000)
"""

import argparse
import sys
import time
from pathlib import Path
from typing import Optional, Dict, Any

try:
    import requests
except ImportError:
    print("Error: requests library not found. Install with: pip install requests")
    sys.exit(1)


class BackendTester:
    """Test harness for PaperReader FastAPI service."""

    def __init__(self, api_url: str, verbose: bool = True):
        """Initialize tester with API base URL.

        Args:
            api_url: Base URL of FastAPI service (e.g., http://localhost:8000)
            verbose: Enable verbose output
        """
        self.api_url = api_url.rstrip('/')
        self.verbose = verbose

    def print_section(self, title: str):
        """Print formatted section header."""
        if self.verbose:
            print(f"\n{'=' * 60}")
            print(f"  {title}")
            print('=' * 60)

    def print_info(self, message: str):
        """Print info message."""
        if self.verbose:
            print(f"ℹ️  {message}")

    def print_success(self, message: str):
        """Print success message."""
        print(f"✅ {message}")

    def print_error(self, message: str):
        """Print error message."""
        print(f"❌ {message}", file=sys.stderr)

    def print_warning(self, message: str):
        """Print warning message."""
        print(f"⚠️  {message}")

    def test_upload_endpoint(self, pdf_path: str, poll: bool = True) -> Optional[str]:
        """Test local PDF file upload endpoint.

        Args:
            pdf_path: Path to local PDF file
            poll: Whether to poll task status after submission

        Returns:
            Task ID if successful, None otherwise
        """
        self.print_section("Testing Local PDF Upload")

        # Validate file exists
        file_path = Path(pdf_path)
        if not file_path.exists():
            self.print_error(f"Local PDF file not found: {pdf_path}")
            return None

        if not file_path.is_file():
            self.print_error(f"Path is not a file: {pdf_path}")
            return None

        self.print_info(f"File: {file_path.absolute()}")
        self.print_info(f"Size: {file_path.stat().st_size / 1024:.2f} KB")

        # Prepare multipart/form-data request
        endpoint = f"{self.api_url}/api/v1/mindmap/upload"
        self.print_info(f"Endpoint: POST {endpoint}")

        try:
            with open(file_path, 'rb') as f:
                files = {'file': (file_path.name, f, 'application/pdf')}
                self.print_info("Sending request...")
                response = requests.post(endpoint, files=files, timeout=30)

            self.print_info(f"Status Code: {response.status_code}")

            if response.status_code == 202:
                data = response.json()
                task_id = data.get('task_id')
                self.print_success(f"Upload successful! Task ID: {task_id}")
                self.print_info(f"Message: {data.get('message', 'N/A')}")

                if poll:
                    self.poll_task_status(task_id)

                return task_id
            else:
                self.print_error(f"Upload failed with status {response.status_code}")
                try:
                    error_data = response.json()
                    self.print_error(f"Error: {error_data.get('error', 'unknown')}")
                    self.print_error(f"Message: {error_data.get('message', response.text)}")
                except Exception:
                    self.print_error(f"Response: {response.text}")
                return None

        except requests.exceptions.ConnectionError:
            self.print_error(f"Failed to connect to API at {self.api_url}")
            self.print_error("Ensure FastAPI service is running.")
            return None
        except requests.exceptions.Timeout:
            self.print_error("Request timed out after 30 seconds")
            return None
        except Exception as e:
            self.print_error(f"Unexpected error: {type(e).__name__}: {e}")
            return None

    def test_url_endpoint(self, pdf_url: str, poll: bool = True) -> Optional[str]:
        """Test remote PDF URL submission endpoint.

        Args:
            pdf_url: Remote PDF URL
            poll: Whether to poll task status after submission

        Returns:
            Task ID if successful, None otherwise
        """
        self.print_section("Testing PDF URL Submission")

        # Validate URL format
        if not (pdf_url.startswith('http://') or pdf_url.startswith('https://')):
            self.print_warning("URL does not start with http:// or https://")
            self.print_warning("Server will validate - attempting request anyway...")

        self.print_info(f"PDF URL: {pdf_url}")

        # Prepare JSON request
        endpoint = f"{self.api_url}/api/v1/mindmap/url"
        self.print_info(f"Endpoint: POST {endpoint}")

        try:
            payload = {"url": pdf_url}
            self.print_info("Sending request...")
            response = requests.post(
                endpoint,
                json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=30
            )

            self.print_info(f"Status Code: {response.status_code}")

            if response.status_code == 202:
                data = response.json()
                task_id = data.get('task_id')
                self.print_success(f"URL submission successful! Task ID: {task_id}")
                self.print_info(f"Message: {data.get('message', 'N/A')}")

                if poll:
                    self.poll_task_status(task_id)

                return task_id
            else:
                self.print_error(f"URL submission failed with status {response.status_code}")
                try:
                    error_data = response.json()
                    self.print_error(f"Error: {error_data.get('error', 'unknown')}")
                    self.print_error(f"Message: {error_data.get('message', response.text)}")
                except Exception:
                    self.print_error(f"Response: {response.text}")
                return None

        except requests.exceptions.ConnectionError:
            self.print_error(f"Failed to connect to API at {self.api_url}")
            self.print_error("Ensure FastAPI service is running.")
            return None
        except requests.exceptions.Timeout:
            self.print_error("Request timed out after 30 seconds")
            return None
        except Exception as e:
            self.print_error(f"Unexpected error: {type(e).__name__}: {e}")
            return None

    def poll_task_status(self, task_id: str, timeout: int = 300):
        """Poll task status endpoint until completion or timeout.

        Args:
            task_id: Task identifier
            timeout: Maximum time to poll in seconds (default: 5 minutes)
        """
        self.print_section(f"Polling Task Status: {task_id}")

        endpoint = f"{self.api_url}/api/v1/tasks/{task_id.strip()}"
        self.print_info(f"Endpoint: GET {endpoint}")

        # Exponential backoff intervals: 2s, 4s, 8s, 10s, 15s, 20s, max 30s
        intervals = [2, 4, 8, 10, 15, 20, 30]
        interval_index = 0
        elapsed = 0
        start_time = time.time()

        try:
            while elapsed < timeout:
                # Determine current interval
                current_interval = intervals[min(interval_index, len(intervals) - 1)]

                self.print_info(f"Polling... (elapsed: {elapsed}s)")

                try:
                    response = requests.get(endpoint, timeout=10)

                    if response.status_code == 200:
                        data = response.json()
                        status = data.get('status', 'unknown')
                        self.print_info(f"Status: {status}")

                        if status == 'completed':
                            self.print_success("Task completed successfully!")
                            self._display_results(data)
                            return
                        elif status == 'failed':
                            self.print_error("Task failed!")
                            error_msg = data.get('error_message', 'No error message provided')
                            self.print_error(f"Error: {error_msg}")
                            return
                        elif status in ('pending', 'running'):
                            # Continue polling
                            pass
                        else:
                            self.print_warning(f"Unknown status: {status}")

                    elif response.status_code == 404:
                        self.print_error(f"Task not found: {task_id}")
                        return
                    else:
                        self.print_error(f"Unexpected status code: {response.status_code}")
                        self.print_error(f"Response: {response.text}")
                        return

                except requests.exceptions.Timeout:
                    self.print_warning("Poll request timed out, retrying...")

                # Wait before next poll
                time.sleep(current_interval)
                elapsed = int(time.time() - start_time)
                interval_index += 1

            self.print_error(f"Polling timeout after {timeout} seconds")

        except KeyboardInterrupt:
            self.print_warning("\nPolling interrupted by user")
        except Exception as e:
            self.print_error(f"Polling error: {type(e).__name__}: {e}")

    def _display_results(self, task_data: Dict[str, Any]):
        """Display task completion results.

        Args:
            task_data: Task status response data
        """
        self.print_section("Task Results")

        # Display basic info
        self.print_info(f"Task ID: {task_data.get('task_id', 'N/A')}")
        self.print_info(f"Status: {task_data.get('status', 'N/A')}")
        self.print_info(f"Created: {task_data.get('created_at', 'N/A')}")
        self.print_info(f"Completed: {task_data.get('completed_at', 'N/A')}")

        # Display mindmap summary if available
        mindmap = task_data.get('mindmap_json')
        if mindmap:
            node_count = self._count_nodes(mindmap)
            self.print_success(f"Mindmap generated: {node_count} nodes")
            self.print_info(f"Root: {mindmap.get('label', 'N/A')}")
        else:
            self.print_info("Mindmap data not included (use ?detail=full for full results)")

        # Display validation report if available
        validation = task_data.get('validation_report')
        if validation:
            self.print_info(f"Validation: {validation.get('status', 'N/A')}")

    def _count_nodes(self, node: Dict[str, Any]) -> int:
        """Recursively count nodes in mindmap tree.

        Args:
            node: Mindmap node

        Returns:
            Total node count
        """
        count = 1  # Current node
        for child in node.get('children', []):
            count += self._count_nodes(child)
        return count


def main() -> int:
    """Main entry point.

    Returns:
        Exit code (0 for success, 1 for error)
    """
    parser = argparse.ArgumentParser(
        description="FastAPI Backend Testing Tool for PaperReader",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Test local PDF file upload
  %(prog)s --test-mode upload --local-pdf sample.pdf

  # Test remote PDF URL submission
  %(prog)s --test-mode url --pdf-url https://arxiv.org/pdf/2301.12345.pdf

  # Test both endpoints
  %(prog)s --test-mode both --local-pdf sample.pdf --pdf-url https://example.com/paper.pdf

  # Custom API URL
  %(prog)s --api-url http://localhost:9000 --test-mode url --pdf-url https://example.com/test.pdf

  # Disable polling
  %(prog)s --test-mode upload --local-pdf sample.pdf --no-poll
        """,
    )

    parser.add_argument(
        '--api-url',
        type=str,
        default='http://localhost:8000',
        help='FastAPI base URL (default: http://localhost:8000)',
    )

    parser.add_argument(
        '--test-mode',
        type=str,
        choices=['upload', 'url', 'both'],
        required=True,
        help='Test mode: upload (local file), url (remote URL), or both',
    )

    parser.add_argument(
        '--local-pdf',
        type=str,
        help='Path to local PDF file (required for upload/both modes)',
    )

    parser.add_argument(
        '--pdf-url',
        type=str,
        help='Remote PDF URL (required for url/both modes)',
    )

    parser.add_argument(
        '--no-poll',
        action='store_true',
        help='Disable task status polling (just submit and exit)',
    )

    parser.add_argument(
        '--quiet',
        action='store_true',
        help='Suppress verbose output (show only results and errors)',
    )

    args = parser.parse_args()

    # Validate arguments
    if args.test_mode in ('upload', 'both') and not args.local_pdf:
        parser.error("--local-pdf is required for upload/both modes")

    if args.test_mode in ('url', 'both') and not args.pdf_url:
        parser.error("--pdf-url is required for url/both modes")

    # Create tester
    tester = BackendTester(args.api_url, verbose=not args.quiet)
    poll = not args.no_poll

    print(f"\n🚀 FastAPI Backend Tester")
    print(f"API URL: {args.api_url}")
    print(f"Test Mode: {args.test_mode}")
    print(f"Polling: {'Enabled' if poll else 'Disabled'}")

    # Execute tests
    success = True

    try:
        if args.test_mode == 'upload':
            result = tester.test_upload_endpoint(args.local_pdf, poll=poll)
            success = result is not None

        elif args.test_mode == 'url':
            result = tester.test_url_endpoint(args.pdf_url, poll=poll)
            success = result is not None

        elif args.test_mode == 'both':
            # Test upload first
            result1 = tester.test_upload_endpoint(args.local_pdf, poll=poll)

            # Wait a bit before second test
            if poll:
                time.sleep(2)

            # Test URL
            result2 = tester.test_url_endpoint(args.pdf_url, poll=poll)

            success = (result1 is not None) and (result2 is not None)

    except KeyboardInterrupt:
        print("\n\n⚠️  Testing interrupted by user")
        return 130

    # Print final summary
    print("\n" + "=" * 60)
    if success:
        print("✅ All tests passed!")
        return 0
    else:
        print("❌ Some tests failed. Check output above for details.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
