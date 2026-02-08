#!/usr/bin/env python3
"""
Constitutional Enforcement: Zero Skipped Tests

This script enforces the hard requirement that ALL tests must run.
Skipped tests are treated as hard failures.

Usage:
    # Parse pytest JUnit XML
    python scripts/ci/assert_zero_skips.py pytest artifacts/test_reports/pytest.xml
    
    # Parse Playwright JSON output
    python scripts/ci/assert_zero_skips.py playwright artifacts/test_reports/playwright.json

Exit codes:
    0 = No skipped tests found (pass)
    1 = Skipped tests found (hard fail)
    2 = Invalid arguments or file not found
"""

import sys
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Any, Tuple


def check_pytest_junit(xml_path: Path) -> Tuple[int, int, int, List[str]]:
    """Parse pytest JUnit XML report format."""
    tree = ET.parse(xml_path)
    root = tree.getroot()
    
    total = 0
    skipped_count = 0
    failed_count = 0
    skipped_tests = []
    
    # JUnit XML structure: <testsuites><testsuite><testcase>
    for testsuite in root.findall('.//testsuite'):
        for testcase in testsuite.findall('testcase'):
            total += 1
            
            # Check for skipped
            skipped = testcase.find('skipped')
            if skipped is not None:
                skipped_count += 1
                test_name = f"{testcase.get('classname', 'unknown')}.{testcase.get('name', 'unknown')}"
                reason = skipped.get('message', 'No reason given')
                skipped_tests.append(f"{test_name}: {reason}")
            
            # Check for failures (for completeness)
            failure = testcase.find('failure')
            if failure is not None:
                failed_count += 1
    
    return total, skipped_count, failed_count, skipped_tests


def check_playwright_json(json_path: Path) -> Tuple[int, int, int, int, int, List[str]]:
    """Parse Playwright JSON report format."""
    with open(json_path) as f:
        data = json.load(f)
    
    total = 0
    skipped_count = 0
    failed_count = 0
    flaky_count = 0
    unexpected_count = 0
    skipped_tests = []
    
    # Playwright reporter format
    if "suites" in data:
        def walk_suites(suite: Dict[str, Any], path: str = ""):
            nonlocal total, skipped_count, failed_count, flaky_count, unexpected_count
            
            current_path = f"{path}/{suite.get('title', '')}" if path else suite.get('title', '')
            
            for spec in suite.get("specs", []):
                for test in spec.get("tests", []):
                    for result in test.get("results", []):
                        total += 1
                        status = result.get("status")
                        
                        if status == "skipped":
                            skipped_count += 1
                            test_name = f"{current_path} > {test.get('title', 'unknown')}"
                            skipped_tests.append(f"{test_name}: Playwright skipped test")
                        
                        elif status == "failed" or status == "timedOut":
                            failed_count += 1
                    
                    # Check for flaky (passed after retry)
                    if test.get("outcome") == "flaky":
                        flaky_count += 1
                    
                    # Check for unexpected failures
                    if test.get("outcome") == "unexpected":
                        unexpected_count += 1
            
            for child_suite in suite.get("suites", []):
                walk_suites(child_suite, current_path)
        
        for suite in data["suites"]:
            walk_suites(suite)
    
    return total, skipped_count, failed_count, flaky_count, unexpected_count, skipped_tests


def main():
    if len(sys.argv) != 3:
        print("❌ Usage: assert_zero_skips.py <framework> <report-file>", file=sys.stderr)
        print("   Frameworks: pytest, playwright", file=sys.stderr)
        sys.exit(2)
    
    framework = sys.argv[1].lower()
    report_path = Path(sys.argv[2])
    
    if not report_path.exists():
        print(f"❌ Test report file not found: {report_path}", file=sys.stderr)
        sys.exit(2)
    
    # Parse based on framework
    if framework == "pytest":
        try:
            total, skipped, failed, skipped_tests = check_pytest_junit(report_path)
        except Exception as e:
            print(f"❌ Failed to parse pytest JUnit XML: {e}", file=sys.stderr)
            sys.exit(2)
        
        # Report results
        print(f"PYTEST: {total} total tests, {failed} failed, {skipped} skipped")
        
        if skipped == 0:
            print(f"✅ pytest: Zero skipped tests (constitution compliant)")
            sys.exit(0)
        else:
            print(f"❌ pytest: Found {skipped} skipped test(s) - HARD FAIL", file=sys.stderr)
            print(file=sys.stderr)
            print("Constitutional violation: All tests must run. Skipping is forbidden.", file=sys.stderr)
            print(file=sys.stderr)
            print("Skipped tests:", file=sys.stderr)
            for test in skipped_tests:
                print(f"  - {test}", file=sys.stderr)
            print(file=sys.stderr)
            print("Fix: Remove @pytest.mark.skip or skipif decorators.", file=sys.stderr)
            print("     Use Dockerized test harness for integration tests.", file=sys.stderr)
            sys.exit(1)
    
    elif framework == "playwright":
        try:
            total, skipped, failed, flaky, unexpected, skipped_tests = check_playwright_json(report_path)
        except Exception as e:
            print(f"❌ Failed to parse Playwright JSON: {e}", file=sys.stderr)
            sys.exit(2)
        
        # Report results
        print(f"PLAYWRIGHT: {total} total tests, {failed} failed, {skipped} skipped, {flaky} flaky, {unexpected} unexpected")
        
        violations = []
        if skipped > 0:
            violations.append(f"skipped={skipped}")
        if flaky > 0:
            violations.append(f"flaky={flaky} (retries detected)")
        if unexpected > 0:
            violations.append(f"unexpected={unexpected}")
        
        if not violations:
            print(f"✅ playwright: Zero skipped/flaky/unexpected tests (constitution compliant)")
            sys.exit(0)
        else:
            print(f"❌ playwright: Constitutional violations - HARD FAIL", file=sys.stderr)
            print(f"   {', '.join(violations)}", file=sys.stderr)
            print(file=sys.stderr)
            print("Constitutional requirements:", file=sys.stderr)
            print("  - No skipped tests (skipped=0)", file=sys.stderr)
            print("  - No flaky tests (retries=0)", file=sys.stderr)
            print("  - No unexpected failures", file=sys.stderr)
            print(file=sys.stderr)
            
            if skipped_tests:
                print("Skipped tests:", file=sys.stderr)
                for test in skipped_tests:
                    print(f"  - {test}", file=sys.stderr)
                print(file=sys.stderr)
            
            print("Fix:", file=sys.stderr)
            print("  - Remove test.skip() calls", file=sys.stderr)
            print("  - Ensure playwright.config.ts has retries: 0", file=sys.stderr)
            print("  - Fix flaky tests, don't mask with retries", file=sys.stderr)
            sys.exit(1)
    
    else:
        print(f"❌ Unknown framework: {framework}", file=sys.stderr)
        print("   Supported: pytest, playwright", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
