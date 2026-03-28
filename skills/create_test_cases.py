#!/usr/bin/env python3
"""
create_test_cases.py

Generate structured QA test cases from a feature description using the
Anthropic Claude API. Outputs JSON test cases suitable for direct import
into TestRail or other test management tools.

Usage:
    python skills/create_test_cases.py --feature "User login with MFA"
    echo "Feature description" | python skills/create_test_cases.py
    python skills/create_test_cases.py --feature "..." --output test_cases.json
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import anthropic
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

load_dotenv()

console = Console()

SYSTEM_PROMPT = """You are a senior QA engineer with 10+ years of experience in software testing.
Your task is to generate comprehensive, well-structured test cases from a feature description.

For each test case, produce a JSON object with these exact fields:
- id: sequential string identifier (TC-001, TC-002, ...)
- title: concise, action-oriented test case title
- preconditions: array of strings describing required setup state (can be empty array)
- steps: array of strings — each step is a clear user action
- expected_result: string describing the single expected outcome after all steps
- priority: one of "high", "medium", or "low"
- type: one of "positive", "negative", or "edge"

Rules:
1. Generate between 5 and 8 test cases total
2. Always include at least 2 positive test cases covering the happy path and key success scenarios
3. Always include at least 2 negative test cases covering invalid input, unauthorized access, or error states
4. Always include at least 1 edge case covering boundary conditions, empty states, or unusual but valid inputs
5. Keep steps concise and independently verifiable
6. Expected results must be specific and measurable — avoid vague outcomes like "works correctly"
7. Assign priority based on business impact: high = core functionality, medium = important feature, low = edge/nice-to-have

Return ONLY a valid JSON array of test case objects. Do not include any explanation, markdown formatting, or text outside the JSON array."""


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Generate QA test cases from a feature description using Claude AI"
    )
    parser.add_argument(
        "--feature",
        type=str,
        help="Feature description to generate test cases for",
    )
    parser.add_argument(
        "--output",
        type=str,
        help="Path to save the generated test cases JSON file",
    )
    return parser.parse_args()


def get_feature_description(args: argparse.Namespace) -> str:
    """Get feature description from CLI flag or stdin."""
    if args.feature:
        return args.feature.strip()

    if not sys.stdin.isatty():
        description = sys.stdin.read().strip()
        if description:
            return description

    console.print(
        "[red]Error:[/red] Provide a feature description via --feature flag or stdin."
    )
    sys.exit(1)


def generate_test_cases(feature_description: str) -> list[dict[str, Any]]:
    """
    Call the Claude API to generate structured test cases.

    Args:
        feature_description: Plain-text description of the feature to test.

    Returns:
        List of test case dicts with id, title, preconditions, steps,
        expected_result, priority, and type fields.

    Raises:
        anthropic.APIError: On API communication failures.
        json.JSONDecodeError: If Claude returns malformed JSON.
    """
    client = anthropic.Anthropic()

    console.print("[bold cyan]Calling Claude API...[/bold cyan]")

    message = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Generate test cases for the following feature:\n\n{feature_description}",
            }
        ],
    )

    raw_content = message.content[0].text.strip()

    # Strip any accidental markdown code fences if present
    if raw_content.startswith("```"):
        lines = raw_content.splitlines()
        raw_content = "\n".join(
            line for line in lines if not line.startswith("```")
        ).strip()

    test_cases: list[dict[str, Any]] = json.loads(raw_content)
    return test_cases


def print_test_cases(test_cases: list[dict[str, Any]]) -> None:
    """Render test cases in a rich-formatted table and detail panels."""
    console.print()

    # Summary table
    table = Table(
        title=f"Generated Test Cases ({len(test_cases)} total)",
        show_lines=True,
        header_style="bold magenta",
    )
    table.add_column("ID", style="cyan", width=8)
    table.add_column("Title", style="white")
    table.add_column("Type", style="yellow", width=10)
    table.add_column("Priority", style="green", width=10)

    priority_colors = {"high": "red", "medium": "yellow", "low": "green"}
    type_icons = {"positive": "✓", "negative": "✗", "edge": "◈"}

    for tc in test_cases:
        priority = tc.get("priority", "medium")
        tc_type = tc.get("type", "positive")
        icon = type_icons.get(tc_type, "")
        color = priority_colors.get(priority, "white")

        table.add_row(
            tc.get("id", ""),
            tc.get("title", ""),
            f"{icon} {tc_type}",
            f"[{color}]{priority}[/{color}]",
        )

    console.print(table)
    console.print()

    # Detail panels for each test case
    for tc in test_cases:
        tc_id = tc.get("id", "N/A")
        title = tc.get("title", "Untitled")
        preconditions = tc.get("preconditions", [])
        steps = tc.get("steps", [])
        expected = tc.get("expected_result", "")

        content_lines = []

        if preconditions:
            content_lines.append("[bold]Preconditions:[/bold]")
            for pre in preconditions:
                content_lines.append(f"  • {pre}")
            content_lines.append("")

        content_lines.append("[bold]Steps:[/bold]")
        for i, step in enumerate(steps, start=1):
            content_lines.append(f"  {i}. {step}")

        content_lines.append("")
        content_lines.append(f"[bold]Expected Result:[/bold] {expected}")

        panel_content = "\n".join(content_lines)
        console.print(
            Panel(
                panel_content,
                title=f"[bold cyan]{tc_id}[/bold cyan] — {title}",
                border_style="dim",
                padding=(1, 2),
            )
        )

    console.print()


def save_test_cases(test_cases: list[dict[str, Any]], output_path: str) -> None:
    """
    Save test cases to a JSON file.

    Args:
        test_cases: List of test case dicts.
        output_path: File path to write to.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(test_cases, indent=2))
    console.print(
        f"[bold green]Saved {len(test_cases)} test cases to:[/bold green] {path.resolve()}"
    )


def main() -> None:
    """Entry point: parse args, call Claude, display and optionally save results."""
    args = parse_args()
    feature_description = get_feature_description(args)

    console.print(
        Panel(
            f"[white]{feature_description}[/white]",
            title="[bold]Feature Description[/bold]",
            border_style="blue",
            padding=(1, 2),
        )
    )

    try:
        test_cases = generate_test_cases(feature_description)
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
    except json.JSONDecodeError as e:
        console.print(f"[red]Failed to parse Claude response as JSON:[/red] {e}")
        sys.exit(1)

    print_test_cases(test_cases)

    if args.output:
        save_test_cases(test_cases, args.output)
    else:
        console.print(
            "[dim]Tip: Use --output <file.json> to save these test cases.[/dim]"
        )


if __name__ == "__main__":
    main()
