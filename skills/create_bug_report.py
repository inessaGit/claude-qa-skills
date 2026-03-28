#!/usr/bin/env python3
"""
create_bug_report.py

Generate a structured bug report from a plain-text description using the
Anthropic Claude API, then optionally create the bug as a Linear issue.

Usage:
    python skills/create_bug_report.py \\
        --description "Login fails with HTTP 500 when email has plus sign" \\
        --severity-hint high

    python skills/create_bug_report.py \\
        --description "Cart total is wrong after promo code" \\
        --dry-run

    python skills/create_bug_report.py \\
        --title "[BUG] Search returns no results for accented characters" \\
        --description "Searching for café returns 0 results but it exists in DB" \\
        --severity-hint medium
"""

import argparse
import json
import os
import sys
from typing import Any

import anthropic
import requests
from dotenv import load_dotenv
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

load_dotenv()

console = Console()

LINEAR_API_URL = "https://api.linear.app/graphql"

SYSTEM_PROMPT = """You are a senior QA engineer writing a precise, actionable bug report for an engineering team.
Given a bug description, generate a structured bug report as a JSON object.

Return a JSON object with these exact fields:
- title: concise bug title under 80 characters, prefixed with [BUG]
- severity: one of "critical", "high", "medium", or "low"
- environment: string describing the environment (infer from context, default to "Production / Staging")
- steps_to_reproduce: array of strings — numbered steps that reliably reproduce the issue
- actual_result: string — what currently happens (observed behavior)
- expected_result: string — what should happen (correct behavior)
- impact: string — business/user impact of this bug
- suggested_fix: string — a hypothesis or suggested approach for developers to investigate

Severity guidelines:
- critical: system crash, data loss, security vulnerability, complete feature unusable
- high: major feature broken for all users, no reasonable workaround
- medium: feature partially broken or workaround exists
- low: cosmetic issue, minor inconvenience, edge-case users only

Return ONLY a valid JSON object. No explanation text, no markdown, no code fences."""

# Linear priority mapping: severity -> Linear priority int
# Linear API: 0=No priority, 1=Urgent, 2=High, 3=Medium, 4=Low
SEVERITY_TO_LINEAR_PRIORITY: dict[str, int] = {
    "critical": 1,
    "high": 2,
    "medium": 3,
    "low": 4,
}


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Generate a structured bug report and optionally create a Linear issue"
    )
    parser.add_argument(
        "--description",
        required=True,
        type=str,
        help="Plain-text description of the bug",
    )
    parser.add_argument(
        "--title",
        type=str,
        default=None,
        help="Override the generated bug title",
    )
    parser.add_argument(
        "--severity-hint",
        type=str,
        choices=["critical", "high", "medium", "low"],
        default=None,
        help="Hint Claude toward a specific severity level",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate and display the report without creating a Linear issue",
    )
    return parser.parse_args()


def generate_bug_report(
    description: str,
    severity_hint: str | None = None,
) -> dict[str, Any]:
    """
    Call the Claude API to generate a structured bug report.

    Args:
        description: Plain-text bug description from the reporter.
        severity_hint: Optional severity level to guide Claude's assessment.

    Returns:
        Bug report dict with title, severity, environment, steps_to_reproduce,
        actual_result, expected_result, impact, and suggested_fix fields.

    Raises:
        anthropic.APIError: On API communication failures.
        json.JSONDecodeError: If Claude returns malformed JSON.
    """
    client = anthropic.Anthropic()

    user_content = f"Bug description:\n\n{description}"
    if severity_hint:
        user_content += f"\n\nSeverity hint from reporter: {severity_hint}"

    console.print("[bold cyan]Calling Claude API to generate bug report...[/bold cyan]")

    message = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_content}],
    )

    raw_content = message.content[0].text.strip()

    # Strip accidental markdown code fences
    if raw_content.startswith("```"):
        lines = raw_content.splitlines()
        raw_content = "\n".join(
            line for line in lines if not line.startswith("```")
        ).strip()

    report: dict[str, Any] = json.loads(raw_content)
    return report


def build_linear_description(report: dict[str, Any]) -> str:
    """
    Convert our bug report dict into a Linear-compatible Markdown description.

    Args:
        report: Bug report dict from generate_bug_report().

    Returns:
        Markdown string suitable for Linear issue description.
    """
    steps = report.get("steps_to_reproduce", [])
    steps_md = "\n".join(f"{i}. {step}" for i, step in enumerate(steps, start=1))

    return f"""## Summary

{report.get("impact", "")}

## Environment

{report.get("environment", "Not specified")}

## Steps to Reproduce

{steps_md}

## Actual Result

{report.get("actual_result", "")}

## Expected Result

{report.get("expected_result", "")}

## Impact

{report.get("impact", "")}

## Suggested Fix

{report.get("suggested_fix", "No suggestion provided.")}
"""


def create_linear_issue(report: dict[str, Any], title: str) -> dict[str, Any]:
    """
    Create a Linear issue from the bug report using the Linear GraphQL API.

    Args:
        report: Bug report dict with at minimum title and severity fields.
        title: Issue title (may be overridden by CLI --title flag).

    Returns:
        Created Linear issue dict with id, identifier, url, and title.

    Raises:
        SystemExit: On missing credentials or API errors.
    """
    api_key = os.environ.get("LINEAR_API_KEY", "").strip()
    team_id = os.environ.get("LINEAR_TEAM_ID", "").strip()

    if not api_key:
        console.print(
            "[red]Error:[/red] LINEAR_API_KEY is not set. Check your .env file."
        )
        sys.exit(1)
    if not team_id:
        console.print(
            "[red]Error:[/red] LINEAR_TEAM_ID is not set. Check your .env file."
        )
        sys.exit(1)

    mutation = """
    mutation CreateIssue($input: IssueCreateInput!) {
      issueCreate(input: $input) {
        success
        issue {
          id
          identifier
          url
          title
        }
      }
    }
    """

    severity = report.get("severity", "medium")
    priority = SEVERITY_TO_LINEAR_PRIORITY.get(severity, 3)
    description_md = build_linear_description(report)

    variables = {
        "input": {
            "teamId": team_id,
            "title": title,
            "description": description_md,
            "priority": priority,
        }
    }

    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json",
    }

    try:
        resp = requests.post(
            LINEAR_API_URL,
            json={"query": mutation, "variables": variables},
            headers=headers,
            timeout=30,
        )
        resp.raise_for_status()
    except requests.exceptions.HTTPError as e:
        status = e.response.status_code if e.response else "?"
        console.print(f"[red]Linear API HTTP error ({status}):[/red] {e}")
        sys.exit(1)
    except requests.exceptions.RequestException as e:
        console.print(f"[red]Network error calling Linear API:[/red] {e}")
        sys.exit(1)

    data = resp.json()

    if "errors" in data:
        error_messages = "; ".join(
            err.get("message", "unknown") for err in data["errors"]
        )
        console.print(f"[red]Linear GraphQL error:[/red] {error_messages}")
        sys.exit(1)

    issue_create = data.get("data", {}).get("issueCreate", {})
    if not issue_create.get("success"):
        console.print("[red]Linear issue creation returned success=false.[/red]")
        sys.exit(1)

    return issue_create["issue"]


def print_bug_report(report: dict[str, Any]) -> None:
    """Display the bug report in a rich-formatted panel."""
    severity = report.get("severity", "unknown")
    severity_colors = {
        "critical": "bold red",
        "high": "red",
        "medium": "yellow",
        "low": "green",
    }
    color = severity_colors.get(severity, "white")

    steps = report.get("steps_to_reproduce", [])
    steps_md = "\n".join(f"{i}. {step}" for i, step in enumerate(steps, start=1))

    report_text = (
        f"[bold]Severity:[/bold] [{color}]{severity.upper()}[/{color}]\n"
        f"[bold]Environment:[/bold] {report.get('environment', 'N/A')}\n\n"
        f"[bold]Steps to Reproduce:[/bold]\n{steps_md}\n\n"
        f"[bold]Actual Result:[/bold] {report.get('actual_result', 'N/A')}\n\n"
        f"[bold]Expected Result:[/bold] {report.get('expected_result', 'N/A')}\n\n"
        f"[bold]Impact:[/bold] {report.get('impact', 'N/A')}\n\n"
        f"[bold]Suggested Fix:[/bold] {report.get('suggested_fix', 'N/A')}"
    )

    console.print()
    console.print(
        Panel(
            report_text,
            title=f"[bold red]{report.get('title', 'Bug Report')}[/bold red]",
            border_style="red",
            padding=(1, 2),
        )
    )
    console.print()


def main() -> None:
    """Entry point: generate bug report, display it, and optionally create Linear issue."""
    args = parse_args()

    console.print(
        Panel(
            f"[white]{args.description}[/white]",
            title="[bold]Bug Description[/bold]",
            border_style="blue",
            padding=(1, 2),
        )
    )

    try:
        report = generate_bug_report(args.description, args.severity_hint)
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

    # Allow CLI title to override the generated one
    if args.title:
        report["title"] = args.title

    print_bug_report(report)

    if args.dry_run:
        console.print(
            "[yellow]Dry run mode — Linear issue not created.[/yellow]\n"
            "[dim]Generated report printed above. Remove --dry-run to create the issue.[/dim]"
        )
        return

    console.print("[bold cyan]Creating Linear issue...[/bold cyan]")
    issue = create_linear_issue(report, report["title"])

    console.print(
        Panel(
            f"[bold green]Linear issue created successfully![/bold green]\n\n"
            f"[bold]Identifier:[/bold] {issue.get('identifier', 'N/A')}\n"
            f"[bold]Title:[/bold]      {issue.get('title', 'N/A')}\n"
            f"[bold]URL:[/bold]        [link={issue.get('url', '')}]{issue.get('url', 'N/A')}[/link]",
            title="[bold]Linear Issue Created[/bold]",
            border_style="green",
            padding=(1, 2),
        )
    )


if __name__ == "__main__":
    main()
