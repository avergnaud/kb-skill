#!/usr/bin/env python3
"""
KB Initializer — creates a new knowledge base with a root node.

Usage:
    python kb_init.py <kb-folder> [--title "My Knowledge Base"]
"""

import argparse
import os
import sys
from datetime import date


def main():
    parser = argparse.ArgumentParser(description="Initialize a new KB")
    parser.add_argument("kb_folder", nargs="?", default=None, help="Path to the KB folder (default: kb/ next to scripts/)")
    parser.add_argument("--title", default="Knowledge Base", help="Title for the root node")
    args = parser.parse_args()

    if args.kb_folder is None:
        args.kb_folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "kb")

    os.makedirs(args.kb_folder, exist_ok=True)

    root_path = os.path.join(args.kb_folder, "root.md")
    if os.path.exists(root_path):
        print(f"KB already initialized: {root_path} exists.")
        sys.exit(1)

    today = date.today().isoformat()
    content = f"""---
title: "{args.title}"
parent: null
children: []
created: "{today}"
modified: "{today}"
---

Root node of the knowledge base.
"""
    with open(root_path, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"KB initialized at {args.kb_folder}")
    print(f"Root node created: {root_path}")


if __name__ == "__main__":
    main()
