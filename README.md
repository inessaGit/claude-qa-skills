# Claude QA Skills — AI-Powered QA Documentation

> Four Claude-powered automation skills for QA teams: **generate test cases from specs**, **import into TestRail**, **create bug reports with Linear integration**, and **generate full test plan documents**. Each skill is a ready-to-deploy Python CLI tool built on the Anthropic Claude API.

---

## Table of Contents

- [Overview](#overview)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Skills](#skills)
  - [Skill 1: Create Test Cases](#skill-1-create-test-cases)
  - [Skill 2: Import into TestRail](#skill-2-import-into-testrail)
  - [Skill 3: Create Bug Report + Linear](#skill-3-create-bug-report--linear)
  - [Skill 4: QA Doc Generator](#skill-4-qa-doc-generator)
- [Integration Workflow](#integration-workflow)
- [CI/CD Integration](#cicd-integration)

---

## Overview

This repository contains four AI-powered QA documentation skills built on top of the Anthropic Claude API. Each skill:

1. Takes structured input (feature spec, test failure, bug description, or module name)
2. Calls Claude with a purpose-built QA-focused system prompt
3. Returns structured output ready for direct import or immediate use

All skills are Python CLI tools and can be wired into CI/CD pipelines or run locally as standalone commands.

---

## Tech Stack

| Layer | Technology |
|---|---|
| AI / LLM | Anthropic Claude API (`claude-opus-4-6`) |
| Language | Python 3.10+ |
| CLI Output | [rich](https://github.com/Textualize/rich) |
| HTTP Client | [requests](https://docs.python-requests.org/) |
| Env Config | [python-dotenv](https://github.com/theskumar/python-dotenv) |
| Test Management | TestRail REST API |
| Issue Tracking | Linear GraphQL API |

---

## Project Structure

```
claude-qa-skills/
├── skills/
│   ├── create_test_cases.py      # Feature spec → structured JSON test cases
│   ├── import_to_testrail.py     # JSON test cases → TestRail
│   ├── create_bug_report.py      # Bug description → Linear issue
│   └── qa_doc_generator.py       # Feature name → test plan Markdown
├── examples/
│   ├── feature_description.txt   # Sample feature spec (ManageXR Device Enrollment)
│   ├── sample_test_cases.json    # Sample output from create_test_cases.py
│   └── sample_bug_report.json    # Sample output from create_bug_report.py
├── output/                       # Generated files (git-ignored)
├── .env.example                  # Environment variable template
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Prerequisites

- Python 3.10+
- [Anthropic API key](https://console.anthropic.com/) (`ANTHROPIC_API_KEY`)
- TestRail account + API key (Skill 2 only)
- Linear account + API key (Skill 3 only)

---

## Installation

```bash
# 1. Clone
git clone https://github.com/inessaGit/claude-qa-skills.git
cd claude-qa-skills

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env with your API keys
```

---

## Configuration

Copy `.env.example` to `.env` and fill in your credentials:

```env
# Required for all skills
ANTHROPIC_API_KEY=sk-ant-...

# Required for Skill 2 (import_to_testrail.py)
TESTRAIL_URL=https://yourcompany.testrail.io
TESTRAIL_USER=you@company.com
TESTRAIL_API_KEY=your-testrail-key

# Required for Skill 3 (create_bug_report.py)
LINEAR_API_KEY=lin_api_...
LINEAR_TEAM_ID=your-team-id
```

---

## Skills

---

## Skill 1: Create Test Cases

**File:** `skills/create_test_cases.py`

**Input:** A feature specification, user story, or acceptance criteria (plain text)
**Output:** Structured JSON array of 5–8 test cases covering positive, negative, and edge scenarios

Claude acts as a senior QA engineer and generates test cases with these fields:
`id`, `title`, `preconditions`, `steps`, `expected_result`, `priority` (high/medium/low), `type` (positive/negative/edge)

### Usage

```bash
# From a --feature flag
python skills/create_test_cases.py \
  --feature "User can reset password via email link"

# From a spec file piped through stdin
cat examples/feature_description.txt | python skills/create_test_cases.py

# Save output to JSON file
python skills/create_test_cases.py \
  --feature "ManageXR Device Enrollment via QR code" \
  --output output/enrollment_test_cases.json

# Full pipeline: spec file → JSON
python skills/create_test_cases.py \
  --feature "$(cat examples/feature_description.txt)" \
  --output output/enrollment_test_cases.json
```

### Sample Output

```json
[
  {
    "id": "TC-001",
    "title": "Successful QR code enrollment with valid code on Meta Quest 3",
    "preconditions": [
      "Admin is logged into ManageXR portal",
      "Workspace has at least 1 available device license"
    ],
    "steps": [
      "Navigate to Devices > Enroll Device in the portal",
      "Select 'QR Code' enrollment method",
      "Scan the QR code on the headset"
    ],
    "expected_result": "Headset displays enrollment success, device appears as 'Pending' in portal",
    "priority": "high",
    "type": "positive"
  },
  {
    "id": "TC-002",
    "title": "Enrollment fails with expired QR code",
    "preconditions": ["Enrollment QR code was generated more than 24 hours ago"],
    "steps": [
      "Attempt to scan the expired QR code on a Meta Quest headset"
    ],
    "expected_result": "Headset shows expiry error; failed attempt logged in admin portal",
    "priority": "high",
    "type": "negative"
  }
]
```

---

## Skill 2: Import into TestRail

**File:** `skills/import_to_testrail.py`

**Input:** JSON file produced by `create_test_cases.py`
**Output:** Test cases created in TestRail, with per-case success/failure reporting

Reads your JSON test cases and maps them to the TestRail API format:
- `title` → TestRail title
- `preconditions` → `custom_preconds`
- `steps` → `custom_steps` (numbered)
- `expected_result` → `custom_expected`
- `priority` → `priority_id` (1–3)
- `type` → `type_id` (Functional / Error Handling)

Use `--dry-run` to validate mapping before making any API calls.

### Usage

```bash
# Import test cases (live)
python skills/import_to_testrail.py \
  --json-file output/enrollment_test_cases.json \
  --project-id 1 \
  --suite-id 10 \
  --section-id 42

# Dry run — validate without API calls
python skills/import_to_testrail.py \
  --json-file output/enrollment_test_cases.json \
  --project-id 1 \
  --suite-id 10 \
  --section-id 42 \
  --dry-run

# Full pipeline: generate → import
python skills/create_test_cases.py \
  --feature "$(cat examples/feature_description.txt)" \
  --output /tmp/tc.json && \
python skills/import_to_testrail.py \
  --json-file /tmp/tc.json \
  --project-id 1 \
  --suite-id 10 \
  --section-id 42
```

### Sample Output

```
Import Results (7 cases)
┌───────────┬──────────────────────────────────────────┬─────────────┬────────┐
│ Local ID  │ Title                                    │ TestRail ID │ Status │
├───────────┼──────────────────────────────────────────┼─────────────┼────────┤
│ TC-001    │ Successful QR code enrollment...         │ #1041       │ OK     │
│ TC-002    │ PIN enrollment completes successfully... │ #1042       │ OK     │
│ TC-003    │ Enrollment fails with expired QR code    │ #1043       │ OK     │
└───────────┴──────────────────────────────────────────┴─────────────┴────────┘

Import complete: 7 cases created successfully.
```

---

## Skill 3: Create Bug Report + Linear

**File:** `skills/create_bug_report.py`

**Input:** Plain-text bug description
**Output:** Structured bug report generated by Claude, then created as a Linear issue

Claude generates a JSON bug report with: `title`, `severity`, `environment`, `steps_to_reproduce`, `actual_result`, `expected_result`, `impact`, `suggested_fix`.

Severity maps to Linear priority: `critical` → Urgent (1), `high` → High (2), `medium` → Medium (3), `low` → Low (4).

Use `--dry-run` to generate and display the report without creating a Linear issue.

### Usage

```bash
# Generate and create Linear issue
python skills/create_bug_report.py \
  --description "Login fails with HTTP 500 when email contains a plus sign like user+test@example.com"

# With severity hint
python skills/create_bug_report.py \
  --description "Cart total is wrong after applying a promo code on the checkout page" \
  --severity-hint high

# With title override
python skills/create_bug_report.py \
  --title "[BUG] Checkout total miscalculates with promo code" \
  --description "After entering promo code SAVE20, the displayed total does not update" \
  --severity-hint medium

# Dry run — display report without creating Linear issue
python skills/create_bug_report.py \
  --description "Search returns 0 results for queries with accented characters like café" \
  --dry-run
```

### Sample Output

```
╭─────────────────────────────────────────────────────────────────────────╮
│  [BUG] Login fails with HTTP 500 when email contains plus sign          │
│                                                                         │
│  Severity:    HIGH                                                      │
│  Environment: Production — POST /api/login endpoint                     │
│                                                                         │
│  Steps to Reproduce:                                                    │
│    1. Send POST /api/login with email user+test@example.com             │
│    2. Include a valid password in the request body                      │
│    3. Observe the HTTP response code and body                           │
│                                                                         │
│  Actual Result:   HTTP 500 Internal Server Error                        │
│  Expected Result: HTTP 200 with valid auth token                        │
│                                                                         │
│  Suggested Fix: URL-decode the email parameter before validation        │
╰─────────────────────────────────────────────────────────────────────────╯

Linear issue created: ENG-1234
URL: https://linear.app/your-team/issue/ENG-1234
```

---

## Skill 4: QA Doc Generator

**File:** `skills/qa_doc_generator.py`

**Input:** Feature or module name + optional context
**Output:** Full test plan Markdown document saved to file

Claude generates a structured test plan with:
- Overview and scope (in scope / out of scope)
- Test strategy and methodology
- Test types: functional, integration, negative, edge, performance, security, regression
- Entry and exit criteria
- Risks and mitigations table
- Environment requirements
- Test deliverables

### Usage

```bash
# Basic usage
python skills/qa_doc_generator.py \
  --feature "User Authentication" \
  --output output/auth_test_plan.md

# With additional context
python skills/qa_doc_generator.py \
  --feature "ManageXR Device Enrollment" \
  --context "MDM platform for XR headsets; enrollment via QR code, PIN, and bulk CSV; 24-hour code expiry" \
  --output output/enrollment_test_plan.md

# Complex feature with architecture context
python skills/qa_doc_generator.py \
  --feature "Payment Checkout Flow" \
  --context "Stripe integration; supports credit card, Apple Pay, Google Pay; PCI DSS compliance required" \
  --output output/checkout_test_plan.md
```

### Sample Output Structure

```markdown
# Test Plan: ManageXR Device Enrollment

## 1. Overview
ManageXR Device Enrollment enables IT administrators to add XR headsets...

## 2. Scope
### 2.1 In Scope
- QR code enrollment on Meta Quest 2, 3, and Pro
- PIN enrollment flow
- Bulk CSV pre-registration
...

## 3. Test Strategy
Testing will focus on end-to-end enrollment flows across all supported...

## 4. Test Types
### Functional Testing
Verify each enrollment method (QR, PIN, CSV) completes successfully...

## 5. Entry Criteria
- Feature implementation complete and deployed to staging
- Test environment with at least 2 physical Meta Quest headsets available
...

## 7. Risks and Mitigations
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|-----------|
| Physical headsets unavailable | Medium | High | Reserve devices 1 week prior |
```

---

## Integration Workflow

```
Feature Spec / Bug Description
         │
         ▼
┌─────────────────────┐
│  Claude API         │  ← claude-opus-4-6
│  (system prompt)    │
└────────┬────────────┘
         │
         ├──── create_test_cases.py ──→ test_cases.json
         │              │
         │              ▼
         │     import_to_testrail.py ──→ TestRail Cases
         │
         ├──── create_bug_report.py ──→ Linear Issue
         │
         └──── qa_doc_generator.py  ──→ test_plan.md
```

---

## CI/CD Integration

Wire the skills into a GitHub Actions workflow for automated QA documentation:

```yaml
# .github/workflows/qa-documentation.yml
name: AI QA Documentation
on:
  workflow_dispatch:
    inputs:
      feature:
        description: 'Feature description for test case generation'
        required: true

jobs:
  generate-and-import:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.11' }
      - run: pip install -r requirements.txt

      - name: Generate test cases
        run: |
          python skills/create_test_cases.py \
            --feature "${{ github.event.inputs.feature }}" \
            --output /tmp/test-cases.json
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}

      - name: Import to TestRail
        run: |
          python skills/import_to_testrail.py \
            --json-file /tmp/test-cases.json \
            --project-id ${{ vars.TESTRAIL_PROJECT_ID }} \
            --suite-id ${{ vars.TESTRAIL_SUITE_ID }} \
            --section-id ${{ vars.TESTRAIL_SECTION_ID }}
        env:
          TESTRAIL_URL: ${{ secrets.TESTRAIL_URL }}
          TESTRAIL_USER: ${{ secrets.TESTRAIL_USER }}
          TESTRAIL_API_KEY: ${{ secrets.TESTRAIL_API_KEY }}

      - name: Generate test plan
        run: |
          python skills/qa_doc_generator.py \
            --feature "${{ github.event.inputs.feature }}" \
            --output output/test_plan.md
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}

      - uses: actions/upload-artifact@v4
        with:
          name: qa-documentation
          path: |
            /tmp/test-cases.json
            output/test_plan.md
```

---

*Part of a QA engineer portfolio. Demonstrates AI-assisted QA workflow automation using the Anthropic Claude API.*
