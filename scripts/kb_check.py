#!/usr/bin/env python3
"""
KB Consistency Checker — validates parent/child link integrity.

Usage:
    python kb_check.py <kb-folder>
    python kb_check.py <kb-folder> --fix    # auto-fix issues where possible
"""

import argparse
import os
import re
import sys
import yaml


def parse_node(filepath):
    """Extract frontmatter and raw content from a markdown file."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
    except (IOError, UnicodeDecodeError):
        return None, None

    if not content.startswith("---"):
        return None, content

    end = content.find("---", 3)
    if end == -1:
        return None, content

    try:
        fm = yaml.safe_load(content[3:end])
        body = content[end + 3:].strip()
        return (fm if isinstance(fm, dict) else None), body
    except yaml.YAMLError:
        return None, content


def write_node(filepath, frontmatter, body):
    """Write a node back with updated frontmatter."""
    fm_str = yaml.dump(frontmatter, default_flow_style=False, allow_unicode=True).strip()
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f"---\n{fm_str}\n---\n\n{body}\n")


def load_kb(kb_folder):
    """Load all nodes. Returns dict of slug -> (frontmatter, body, filepath)."""
    nodes = {}
    for filename in os.listdir(kb_folder):
        if not filename.endswith(".md"):
            continue
        slug = filename[:-3]
        filepath = os.path.join(kb_folder, filename)
        fm, body = parse_node(filepath)
        if fm and "title" in fm:
            nodes[slug] = (fm, body or "", filepath)
    return nodes


def check_kb(kb_folder, fix=False):
    """Run all consistency checks. Returns list of issues."""
    nodes = load_kb(kb_folder)
    issues = []
    fixes_applied = []

    if not nodes:
        print("No KB nodes found.")
        return issues

    # Check 1: Every node (except root) has a parent that exists
    for slug, (fm, body, path) in nodes.items():
        parent = fm.get("parent")
        if slug == "root":
            if parent is not None:
                issues.append(f"ROOT_HAS_PARENT: root.md has parent '{parent}' (should be null)")
                if fix:
                    fm["parent"] = None
                    write_node(path, fm, body)
                    fixes_applied.append(f"Set root.parent to null")
        else:
            if parent is None:
                issues.append(f"ORPHAN: '{slug}' has no parent")
            elif parent not in nodes:
                issues.append(f"MISSING_PARENT: '{slug}' references parent '{parent}' which doesn't exist")

    # Check 2: Every child reference points to an existing node
    for slug, (fm, body, path) in nodes.items():
        children = fm.get("children") or []
        for child in children:
            if child not in nodes:
                issues.append(f"MISSING_CHILD: '{slug}' lists child '{child}' which doesn't exist")
                if fix:
                    fm["children"] = [c for c in children if c in nodes]
                    write_node(path, fm, body)
                    fixes_applied.append(f"Removed missing child '{child}' from '{slug}'")

    # Check 3: Bidirectional consistency
    for slug, (fm, body, path) in nodes.items():
        parent = fm.get("parent")
        children = fm.get("children") or []

        # If I have a parent, my parent should list me as a child
        if parent and parent in nodes:
            parent_children = nodes[parent][0].get("children") or []
            if slug not in parent_children:
                issues.append(f"PARENT_MISSING_CHILD: '{parent}' doesn't list '{slug}' as a child, but '{slug}' claims '{parent}' as parent")
                if fix:
                    parent_fm, parent_body, parent_path = nodes[parent]
                    if "children" not in parent_fm or parent_fm["children"] is None:
                        parent_fm["children"] = []
                    parent_fm["children"].append(slug)
                    write_node(parent_path, parent_fm, parent_body)
                    fixes_applied.append(f"Added '{slug}' to '{parent}' children list")

        # If I list a child, that child should claim me as parent
        for child in children:
            if child in nodes:
                child_parent = nodes[child][0].get("parent")
                if child_parent != slug:
                    issues.append(f"CHILD_WRONG_PARENT: '{slug}' lists '{child}' as child, but '{child}' has parent '{child_parent}'")

    # Check 4: Cycle detection
    def has_cycle(slug, visited=None, path=None):
        if visited is None:
            visited = set()
        if path is None:
            path = []
        if slug in visited:
            cycle_start = path.index(slug) if slug in path else 0
            cycle = " -> ".join(path[cycle_start:] + [slug])
            issues.append(f"CYCLE: {cycle}")
            return True
        if slug not in nodes:
            return False
        visited.add(slug)
        path.append(slug)
        for child in (nodes[slug][0].get("children") or []):
            if has_cycle(child, visited.copy(), path.copy()):
                return True
        return False

    if "root" in nodes:
        has_cycle("root")

    # Check 5: Duplicate children entries
    for slug, (fm, body, path) in nodes.items():
        children = fm.get("children") or []
        seen = set()
        dupes = []
        for child in children:
            if child in seen:
                dupes.append(child)
            seen.add(child)
        if dupes:
            issues.append(f"DUPLICATE_CHILDREN: '{slug}' has duplicate children: {dupes}")
            if fix:
                fm["children"] = list(dict.fromkeys(children))  # preserve order, remove dupes
                write_node(path, fm, body)
                fixes_applied.append(f"Removed duplicate children from '{slug}'")

    # Report
    if issues:
        print(f"Found {len(issues)} issue(s):\n")
        for issue in issues:
            print(f"  - {issue}")
        if fixes_applied:
            print(f"\nApplied {len(fixes_applied)} fix(es):")
            for fix_msg in fixes_applied:
                print(f"  + {fix_msg}")
    else:
        print("All checks passed. KB is consistent.")

    return issues


def main():
    parser = argparse.ArgumentParser(description="KB Consistency Checker")
    parser.add_argument("kb_folder", nargs="?", default=None, help="Path to the KB folder (default: kb/ next to scripts/)")
    parser.add_argument("--fix", action="store_true", help="Auto-fix issues where possible")
    args = parser.parse_args()

    if args.kb_folder is None:
        args.kb_folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "kb")

    if not os.path.isdir(args.kb_folder):
        print(f"Error: '{args.kb_folder}' is not a directory.")
        sys.exit(1)

    issues = check_kb(args.kb_folder, fix=args.fix)
    sys.exit(1 if issues else 0)


if __name__ == "__main__":
    main()
