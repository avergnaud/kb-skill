#!/usr/bin/env python3
"""
KB Tree Visualizer — displays the knowledge base tree structure.

Usage:
    python kb_tree.py <kb-folder>                        # full tree
    python kb_tree.py <kb-folder> --depth 3              # limit depth
    python kb_tree.py <kb-folder> --root some-node       # subtree
    python kb_tree.py <kb-folder> --path-to some-node    # path from root to node
"""

import argparse
import os
import sys
import yaml


def parse_frontmatter(filepath):
    """Extract YAML frontmatter from a markdown file."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
    except (IOError, UnicodeDecodeError):
        return None

    if not content.startswith("---"):
        return None

    end = content.find("---", 3)
    if end == -1:
        return None

    try:
        fm = yaml.safe_load(content[3:end])
        return fm if isinstance(fm, dict) else None
    except yaml.YAMLError:
        return None


def load_kb(kb_folder):
    """Load all nodes from the KB folder. Returns dict of slug -> frontmatter."""
    nodes = {}
    for filename in os.listdir(kb_folder):
        if not filename.endswith(".md"):
            continue
        slug = filename[:-3]
        filepath = os.path.join(kb_folder, filename)
        fm = parse_frontmatter(filepath)
        if fm and "title" in fm:
            nodes[slug] = fm
    return nodes


def print_tree(nodes, root_slug, max_depth=None, indent=0, prefix="", is_last=True):
    """Recursively print the tree structure."""
    if root_slug not in nodes:
        print(f"{prefix}{'└── ' if is_last else '├── '}[MISSING: {root_slug}]")
        return

    node = nodes[root_slug]
    title = node.get("title", root_slug)

    if indent == 0:
        connector = ""
        child_prefix = ""
    else:
        connector = "└── " if is_last else "├── "
        child_prefix = "    " if is_last else "│   "

    print(f"{prefix}{connector}{title} ({root_slug})")

    if max_depth is not None and indent >= max_depth:
        children = node.get("children") or []
        if children:
            new_prefix = prefix + child_prefix
            print(f"{new_prefix}└── ... ({len(children)} children)")
        return

    children = node.get("children") or []
    for i, child_slug in enumerate(children):
        is_child_last = (i == len(children) - 1)
        print_tree(
            nodes, child_slug, max_depth,
            indent=indent + 1,
            prefix=prefix + child_prefix,
            is_last=is_child_last,
        )


def print_path_to(nodes, target_slug):
    """Print the path from root to target node, showing siblings at each level."""
    if target_slug not in nodes:
        print(f"Node '{target_slug}' not found.")
        return

    # Build path from target to root
    path = []
    current = target_slug
    visited = set()
    while current is not None:
        if current in visited:
            print(f"Cycle detected at '{current}'!")
            return
        visited.add(current)
        path.append(current)
        if current not in nodes:
            print(f"Broken link: '{current}' not found.")
            return
        current = nodes[current].get("parent")

    path.reverse()  # root -> ... -> target

    # Print each level
    for depth, slug in enumerate(path):
        indent = "  " * depth
        node = nodes[slug]
        title = node.get("title", slug)

        # Find siblings (other children of same parent)
        parent_slug = node.get("parent")
        if parent_slug and parent_slug in nodes:
            siblings = nodes[parent_slug].get("children") or []
        else:
            siblings = [slug]

        # Print this node (highlighted) and its siblings
        for sib in siblings:
            sib_title = nodes.get(sib, {}).get("title", sib) if sib in nodes else sib
            if sib == slug:
                marker = ">> " if sib == target_slug else "* "
                print(f"{indent}{marker}{sib_title} ({sib})")
            else:
                print(f"{indent}  {sib_title} ({sib})")

    # Show target's children if any
    target_children = nodes[target_slug].get("children") or []
    if target_children:
        indent = "  " * len(path)
        for child in target_children:
            child_title = nodes.get(child, {}).get("title", child) if child in nodes else child
            print(f"{indent}  {child_title} ({child})")


def main():
    parser = argparse.ArgumentParser(description="KB Tree Visualizer")
    parser.add_argument("kb_folder", nargs="?", default=None, help="Path to the KB folder (default: kb/ next to scripts/)")
    parser.add_argument("--root", default="root", help="Root node slug (default: root)")
    parser.add_argument("--depth", type=int, default=None, help="Max display depth")
    parser.add_argument("--path-to", dest="path_to", default=None, help="Show path from root to this node")
    parser.add_argument("--stats", action="store_true", help="Show KB statistics")
    args = parser.parse_args()

    if args.kb_folder is None:
        args.kb_folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "kb")

    if not os.path.isdir(args.kb_folder):
        print(f"Error: '{args.kb_folder}' is not a directory.")
        sys.exit(1)

    nodes = load_kb(args.kb_folder)

    if not nodes:
        print("No KB nodes found in this folder.")
        sys.exit(1)

    if args.stats:
        leaf_count = sum(1 for n in nodes.values() if not (n.get("children") or []))
        print(f"Total nodes: {len(nodes)}")
        print(f"Leaf nodes: {leaf_count}")
        print(f"Branch nodes: {len(nodes) - leaf_count}")

        # Calculate max depth
        def get_depth(slug, visited=None):
            if visited is None:
                visited = set()
            if slug in visited or slug not in nodes:
                return 0
            visited.add(slug)
            children = nodes[slug].get("children") or []
            if not children:
                return 1
            return 1 + max(get_depth(c, visited.copy()) for c in children)

        if "root" in nodes:
            print(f"Max depth: {get_depth('root')}")
        return

    if args.path_to:
        print_path_to(nodes, args.path_to)
    else:
        print_tree(nodes, args.root, max_depth=args.depth)


if __name__ == "__main__":
    main()
