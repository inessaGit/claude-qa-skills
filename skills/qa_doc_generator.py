#!/usr/bin/env python3
"""
qa_doc_generator.py

Generate a comprehensive test plan document for a given feature or module
using the Anthropic Claude API. Outputs a structured Markdown file.

Usage:
    python skills/qa_doc_generator.py \\
        --feature "User Authentication" \\
        --output output/auth_test_plan.md

    python skills/qa_doc_generator.py \\
        --feature "ManageXR Device Enrollment" \\
        --context "MDM platform for XR headsets; enrollment via QR code and PIN" \\
        --output output/device_enrollment_test_plan.md

    python skills/qa_doc_generator.py \\
        --feature "Payment Checkout Flow" \\
        --output output/checkout_test_plan.md
"""

import argparse
import sys
from datetime import date
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

load_dotenv()

console = Console()

SYSTEM_PROMPT = """You are a senior QA lead with extensive experience writing test plans for complex software systems.

Given a feature or module name and optional context, produce a comprehensive test plan document in Markdown format.

The document must include these sections in order:

# Test Plan: {feature name}

## 1. Overview
Brief description of the feature and its purpose in the system.

## 2. Scope
### 2.1 In Scope
Bullet list of what will be tested.

### 2.2 Out of Scope
Bullet list of what will NOT be tested (and why, briefly).

## 3. Test Strategy
Paragraph describing the overall testing approach, methodology, and rationale.

## 4. Test Types
For each relevant test type, include a brief description and example scenarios:
- Functional Testing
- Integration Testing
- Negative / Error Handling Testing
- Edge Case Testing
- Performance / Load Testing (if applicable)
- Security Testing (if applicable)
- Regression Testing

## 5. Entry Criteria
Bullet list of conditions that must be met before testing begins.

## 6. Exit Criteria
Bullet list of conditions that must be met before testing is considered complete.

## 7. Risks and Mitigations
Table with columns: Risk | Likelihood | Impact | Mitigation

## 8. Test Environment Requirements
Bullet list of environment, tools, and data prerequisites.

## 9. Test Deliverables
Bullet list of documents and artifacts produced during testing.

Use professional language appropriate for an engineering team. Be specific and actionable.
Include realistic, domain-appropriate examples. Return only the Markdown document — no extra commentary."""


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Generate a QA test plan document for a feature using Claude AI"
    )
    parser.add_argument(
        "--feature",
        required=True,
        type=str,
        help="Name of the feature or module to generate a test plan for",
    )
    parser.add_argument(
        "--context",
        type=str,
        default=None,
        help="Optional additional context about the feature (architecture, constraints, etc.)",
    )
    parser.add_argument(
        "--output",
        required=True,
        type=str,
        help="Path to save the generated Markdown test plan",
    )
    return parser.parse_args()


def generate_test_plan(feature: str, context: str | None) -> str:
    """
    Call the Claude API to generate a structured test plan document.

    Args:
        feature: Name of the feature or module to plan testing for.
        context: Optional extra context to guide Claude's output.

    Returns:
        Markdown string containing the full test plan document.

    Raises:
        anthropic.APIError: On API communication failures.
    """
    client = anthropic.Anthropic()

    user_content = f"Generate a test plan for the following feature: **{feature}**"
    if context:
        user_content += f"\n\nAdditional context:\n{context}"

    today = date.today().isoformat()
    user_content += f"\n\nToday's date: {today}"

    console.print("[bold cyan]Calling Claude API to generate test plan...[/bold cyan]")

    message = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_content}],
    )

    return message.content[0].text.strip()


def save_document(content: str, output_path: str) -> Path:
    """
    Save the generated Markdown document to a file.

    Args:
        content: Markdown content to write.
        output_path: Target file path.

    Returns:
        Resolved Path object of the saved file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path.resolve()


def main() -> None:
    """Entry point: generate test plan document and save it."""
    args = parse_args()

    context_display = args.context if args.context else "[dim]none[/dim]"
    console.print(
        Panel(
            f"[bold]Feature:[/bold]  {args.feature}\n"
            f"[bold]Context:[/bold]  {context_display}\n"
            f"[bold]Output:[/bold]   {args.output}",
            title="[bold]QA Test Plan Generator[/bold]",
            border_style="blue",
            padding=(1, 2),
        )
    )

    try:
        plan_markdown = generate_test_plan(args.feature, args.context)
    except anthropic.APIConnectionError as e:
        console.print(f"[red]Connection error:[/red] {e}")
        sys.exit(1)
    except anthropic.AuthenticationError:
        console.print(
            "[red]Authentication error:[/red] Check your ANTHROPIC_API_KEY."
        )
        sys.exit(1)
    except anthropic.RateLimitError:
        console.print("[red]Rate limit exceeded.[/red] Please wait and try again.")
        sys.exit(1)
    except anthropic.APIError as e:
        console.print(f"[red]API error:[/red] {e}")
        sys.exit(1)

    # Preview the first portion in the console
    console.print()
    preview_lines = plan_markdown.splitlines()[:30]
    preview_text = "\n".join(preview_lines)
    if len(plan_markdown.splitlines()) > 30:
        preview_text += "\n\n[dim]... (truncated — full document saved to file)[/dim]"

    console.print(
        Panel(
            Markdown(preview_text),
            title="[bold]Document Preview[/bold]",
            border_style="dim",
            padding=(1, 2),
        )
    )

    saved_path = save_document(plan_markdown, args.output)
    console.print()
    console.print(
        f"[bold green]Test plan saved:[/bold green] {saved_path}"
    )
    console.print(
        f"[dim]Document length: {len(plan_markdown.splitlines())} lines, "
        f"{len(plan_markdown)} characters[/dim]"
    )


if __name__ == "__main__":
    main()
