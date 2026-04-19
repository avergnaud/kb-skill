#!/usr/bin/env python3
"""
Import a large structured markdown file into the KB by splitting on headings.

Each heading (# through ######) becomes a node. The heading hierarchy maps to
the tree hierarchy. Content between headings becomes the node body.

Usage:
    python scripts/import_markdown.py <source.md> --parent <parent-slug> [--kb-folder <kb>] [--dry-run]
    python scripts/import_markdown.py <source.md> --parent root --min-level 1
"""

import argparse
import os
import re
import sys
from datetime import date

import yaml


def slugify(text):
    """Convert text to a slug, with proper accent handling."""
    import unicodedata
    # Remove markdown formatting
    text = re.sub(r"\*\*|__|`|~", "", text)
    # Remove special markers like ↓ and emoji
    text = re.sub(r"[↓↑→←]", "", text)
    # Remove content in parentheses if it makes the slug too long
    clean = re.sub(r"\([^)]*\)", "", text).strip()
    if len(clean) < 3:
        clean = text
    # Normalize unicode: decompose accents, then strip combining marks
    nfkd = unicodedata.normalize("NFKD", clean)
    ascii_text = "".join(c for c in nfkd if not unicodedata.combining(c))
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    # Truncate very long slugs at a word boundary
    if len(slug) > 60:
        slug = slug[:60].rsplit("-", 1)[0]
    return slug


def parse_sections(filepath, min_level=1, max_level=6):
    """
    Parse a markdown file into a tree of sections based on headings.
    Returns a list of section dicts: {level, title, slug, content, children[]}.
    """
    with open(filepath, "r", encoding="utf-8") as f:
        lines = f.readlines()

    sections = []
    current = None
    content_lines = []
    heading_re = re.compile(r"^(#{1,6})\s+(.+)$")

    # Skip table of contents (from start until first real heading at min_level)
    in_toc = True

    for line in lines:
        m = heading_re.match(line.strip())
        if m:
            level = len(m.group(1))
            title = m.group(2).strip()

            if level < min_level:
                continue
            if level > max_level:
                # Treat as content
                if current:
                    content_lines.append(line)
                continue

            # Skip TOC heading
            if in_toc and ("table des matières" in title.lower() or "table of contents" in title.lower()):
                continue

            # First real heading ends TOC
            if in_toc and level == min_level:
                in_toc = False

            if in_toc:
                continue

            # Save previous section's content
            if current:
                current["content"] = "\n".join(content_lines).strip()

            slug = slugify(title)
            current = {
                "level": level - min_level + 1,  # normalize so min_level = 1
                "title": title,
                "slug": slug,
                "content": "",
                "children": [],
            }
            sections.append(current)
            content_lines = []
        else:
            if current and not in_toc:
                content_lines.append(line)

    # Save last section
    if current:
        current["content"] = "\n".join(content_lines).strip()

    return sections


def build_tree(sections):
    """
    Build a tree from flat sections based on heading levels.
    Returns (root_children, all_nodes_flat).
    """
    # Stack-based tree building
    # stack[i] = the most recent section at level i
    stack = {}
    all_nodes = []
    root_children = []

    # Ensure unique slugs
    slug_counts = {}

    def unique_slug(base):
        if base not in slug_counts:
            slug_counts[base] = 0
            return base
        slug_counts[base] += 1
        return f"{base}-{slug_counts[base]}"

    for section in sections:
        section["slug"] = unique_slug(section["slug"])
        level = section["level"]
        stack[level] = section

        # Find parent: nearest section at a lower level
        parent = None
        for l in range(level - 1, 0, -1):
            if l in stack and stack[l] is not section:
                parent = stack[l]
                break

        if parent:
            parent["children"].append(section["slug"])
            section["parent_slug"] = parent["slug"]
        else:
            root_children.append(section["slug"])
            section["parent_slug"] = None  # will be set to the --parent argument

        all_nodes.append(section)

    return root_children, all_nodes


def write_node(kb_folder, slug, title, parent_slug, children_slugs, content, today):
    """Write a KB node .md file. Merges if the file already exists."""
    filepath = os.path.join(kb_folder, f"{slug}.md")

    if os.path.exists(filepath):
        # Merge: append content to existing node
        with open(filepath, "r", encoding="utf-8") as f:
            existing = f.read()
        end = existing.find("---", 3)
        if end != -1:
            fm = yaml.safe_load(existing[3:end])
            old_body = existing[end + 3:].strip()
            # Merge children
            existing_children = fm.get("children") or []
            for c in children_slugs:
                if c not in existing_children:
                    existing_children.append(c)
            fm["children"] = existing_children
            fm["modified"] = today
            # Append content
            if content:
                new_body = f"{old_body}\n\n---\n\n{content}" if old_body else content
            else:
                new_body = old_body

            children_yaml = "\n".join(f'  - "{c}"' for c in fm["children"]) if fm["children"] else ""
            children_block = f"\nchildren:\n{children_yaml}" if children_yaml else "\nchildren: []"
            parent_val = f'"{fm["parent"]}"' if fm.get("parent") else "null"

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(f'---\ntitle: "{fm["title"]}"\nparent: {parent_val}{children_block}\n')
                f.write(f'created: "{fm["created"]}"\nmodified: "{today}"\n---\n\n{new_body}\n')
            return filepath

    # Create new
    children_yaml = "\n".join(f'  - "{c}"' for c in children_slugs) if children_slugs else ""
    children_block = f"\nchildren:\n{children_yaml}" if children_yaml else "\nchildren: []"
    parent_val = f'"{parent_slug}"' if parent_slug else "null"

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f'---\ntitle: "{title}"\nparent: {parent_val}{children_block}\n')
        f.write(f'created: "{today}"\nmodified: "{today}"\n---\n\n{content}\n')
    return filepath


def main():
    parser = argparse.ArgumentParser(description="Import structured markdown into KB")
    parser.add_argument("source", help="Source markdown file")
    parser.add_argument("--parent", required=True, help="Parent slug for top-level sections")
    parser.add_argument("--kb-folder", default=None, help="KB folder (default: kb/)")
    parser.add_argument("--min-level", type=int, default=1, help="Min heading level to start splitting (default: 1 = #)")
    parser.add_argument("--max-level", type=int, default=4, help="Max heading level to split on (default: 4 = ####). Deeper headings become content.")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be created")
    args = parser.parse_args()

    if args.kb_folder is None:
        args.kb_folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "kb")

    if not os.path.isfile(args.source):
        print(f"Error: source '{args.source}' not found.")
        sys.exit(1)

    today = date.today().isoformat()

    print(f"Parsing {args.source} (splitting on h{args.min_level}-h{args.max_level})...")
    sections = parse_sections(args.source, min_level=args.min_level, max_level=args.max_level)
    print(f"Found {len(sections)} sections.")

    root_children, all_nodes = build_tree(sections)

    # Set parent for top-level sections
    for node in all_nodes:
        if node["parent_slug"] is None:
            node["parent_slug"] = args.parent

    if args.dry_run:
        def print_tree(nodes, root_slugs, indent=0):
            for slug in root_slugs:
                node = next((n for n in nodes if n["slug"] == slug), None)
                if node:
                    content_marker = f" [{len(node['content'])} chars]" if node["content"] else ""
                    print(f"{'  ' * indent}{node['slug']}{content_marker}")
                    print_tree(nodes, node["children"], indent + 1)
        print_tree(all_nodes, root_children)
        print(f"\nWould attach to parent: {args.parent}")
        print(f"Top-level children: {root_children}")
        return

    # Write all nodes
    written = 0
    for node in all_nodes:
        write_node(
            args.kb_folder, node["slug"], node["title"],
            node["parent_slug"], node["children"],
            node["content"], today,
        )
        written += 1

    # Update parent node to include new children
    parent_path = os.path.join(args.kb_folder, f"{args.parent}.md")
    if os.path.exists(parent_path):
        with open(parent_path, "r", encoding="utf-8") as f:
            content = f.read()
        end = content.find("---", 3)
        if end != -1:
            fm = yaml.safe_load(content[3:end])
            body = content[end + 3:].strip()
            existing_children = fm.get("children") or []
            for c in root_children:
                if c not in existing_children:
                    existing_children.append(c)
            fm["children"] = existing_children
            fm["modified"] = today

            children_yaml = "\n".join(f'  - "{c}"' for c in fm["children"])
            parent_val = f'"{fm["parent"]}"' if fm.get("parent") else "null"
            with open(parent_path, "w", encoding="utf-8") as f:
                f.write(f'---\ntitle: "{fm["title"]}"\nparent: {parent_val}\nchildren:\n{children_yaml}\n')
                f.write(f'created: "{fm["created"]}"\nmodified: "{today}"\n---\n\n{body}\n')

    print(f"Wrote {written} nodes to {args.kb_folder}")
    print(f"Parent '{args.parent}' updated with {len(root_children)} new children: {', '.join(root_children)}")


if __name__ == "__main__":
    main()
