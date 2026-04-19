#!/usr/bin/env python3
"""
Import a folder hierarchy of .md files into the KB as flat nodes with frontmatter.

The folder structure becomes the tree structure:
    source/Part I/Chapter 1/Section/file.md
    → nodes: part-i → chapter-1 → section → file

Usage:
    python scripts/import_folder.py <source-folder> [--kb-folder <kb>] [--dry-run]
"""

import argparse
import os
import re
import sys
from datetime import date


def slugify(name):
    """Convert a name to a slug: lowercase, hyphens, no special chars."""
    # Remove leading numbering like "1. " or "1 - "
    name = re.sub(r"^\d+\.\s*", "", name)
    name = re.sub(r"^\d+\s*-\s*", "", name)
    # Remove .md extension
    name = re.sub(r"\.md$", "", name, flags=re.IGNORECASE)
    # Lowercase and replace non-alphanumeric with hyphens
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower())
    # Strip leading/trailing hyphens
    slug = slug.strip("-")
    return slug


def extract_title(filepath, fallback_name):
    """Extract title from a markdown file (first # heading or fallback)."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("# "):
                    return line[2:].strip()
    except (IOError, UnicodeDecodeError):
        pass
    # Fallback: clean up the filename/dirname
    title = re.sub(r"^\d+\.\s*", "", fallback_name)
    title = re.sub(r"^\d+\s*-\s*", "", title)
    title = re.sub(r"\.md$", "", title, flags=re.IGNORECASE)
    return title


def extract_content(filepath):
    """Extract content from a markdown file, skipping the first # heading."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except (IOError, UnicodeDecodeError):
        return ""

    # Skip leading blank lines and the first # heading
    content_lines = []
    found_heading = False
    for line in lines:
        if not found_heading and line.strip().startswith("# "):
            found_heading = True
            continue
        if found_heading or not line.strip().startswith("# "):
            content_lines.append(line)

    content = "".join(content_lines).strip()
    return content


def write_node(kb_folder, slug, title, parent_slug, children_slugs, content, today):
    """Write a KB node .md file."""
    children_yaml = "\n".join(f'  - "{c}"' for c in children_slugs) if children_slugs else ""
    children_block = f"\nchildren:\n{children_yaml}" if children_yaml else "\nchildren: []"

    parent_val = f'"{parent_slug}"' if parent_slug else "null"

    node_content = f"""---
title: "{title}"
parent: {parent_val}{children_block}
created: "{today}"
modified: "{today}"
---

{content}
"""
    filepath = os.path.join(kb_folder, f"{slug}.md")
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(node_content)
    return filepath


# Folders to skip during import
SKIP_FOLDERS = {"1. Front Matter", "10. Appendices", "_adam_gordon", "_thorteaches", "docs",
                 ".git", ".claude", ".github", "__pycache__", "node_modules"}
SKIP_FILES = {"INDEX.md", "README.md", "CISSP_Risk_Management_FilConducteur.md",
              "create_structure.py", "nist_sp_800_37.png"}


def walk_and_collect(source_folder):
    """
    Walk the folder hierarchy and collect a tree of entries.
    Returns a list of (slug, title, parent_slug, content, children_slugs).
    """
    nodes = []  # list of dicts
    slug_map = {}  # path -> slug (to avoid collisions)
    slug_counts = {}  # track duplicates

    def unique_slug(base_slug):
        """Ensure slug uniqueness by appending a counter if needed."""
        if base_slug not in slug_counts:
            slug_counts[base_slug] = 0
            return base_slug
        slug_counts[base_slug] += 1
        return f"{base_slug}-{slug_counts[base_slug]}"

    def process_dir(dirpath, parent_slug):
        """Process a directory: create a node for it, then recurse into contents."""
        entries = sorted(os.listdir(dirpath))

        # Separate subdirs and files
        subdirs = []
        files = []
        for entry in entries:
            full = os.path.join(dirpath, entry)
            if entry in SKIP_FOLDERS or entry in SKIP_FILES:
                continue
            if os.path.isdir(full):
                subdirs.append(entry)
            elif entry.endswith(".md"):
                files.append(entry)

        children = []

        # Process subdirectories
        for subdir in subdirs:
            subdir_slug = unique_slug(slugify(subdir))
            subdir_path = os.path.join(dirpath, subdir)
            slug_map[subdir_path] = subdir_slug
            subdir_title = re.sub(r"^\d+\.\s*", "", subdir)
            subdir_title = re.sub(r"^\d+\s*-\s*", "", subdir_title)

            children.append(subdir_slug)
            process_dir(subdir_path, parent_slug=slug_map.get(dirpath, parent_slug))

        # Process files
        for filename in files:
            filepath = os.path.join(dirpath, filename)
            file_slug = unique_slug(slugify(filename))
            file_title = extract_title(filepath, filename)
            content = extract_content(filepath)
            slug_map[filepath] = file_slug

            current_parent = slug_map.get(dirpath, parent_slug)
            children.append(file_slug)
            nodes.append({
                "slug": file_slug,
                "title": file_title,
                "parent": current_parent,
                "children": [],
                "content": content,
            })

        # Now create the node for this directory itself (if it's not the source root)
        if dirpath != source_folder:
            dir_slug = slug_map.get(dirpath)
            if dir_slug:
                # Check if there's a README or index file for content
                dir_content = ""
                for candidate in ["README.md", "index.md"]:
                    cpath = os.path.join(dirpath, candidate)
                    if os.path.exists(cpath):
                        dir_content = extract_content(cpath)
                        break

                dir_title = os.path.basename(dirpath)
                dir_title = re.sub(r"^\d+\.\s*", "", dir_title)
                dir_title = re.sub(r"^\d+\s*-\s*", "", dir_title)

                current_parent = slug_map.get(os.path.dirname(dirpath), parent_slug)
                nodes.append({
                    "slug": dir_slug,
                    "title": dir_title,
                    "parent": current_parent,
                    "children": children,
                    "content": dir_content,
                })

        return children

    # Start walking from source
    top_children = process_dir(source_folder, parent_slug="root")
    return nodes, top_children


def main():
    parser = argparse.ArgumentParser(description="Import folder hierarchy into KB")
    parser.add_argument("source_folder", help="Source folder with .md files in subfolders")
    parser.add_argument("--kb-folder", default=None, help="KB output folder (default: kb/ next to scripts/)")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be created without writing")
    args = parser.parse_args()

    if args.kb_folder is None:
        args.kb_folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "kb")

    if not os.path.isdir(args.source_folder):
        print(f"Error: source '{args.source_folder}' not found.")
        sys.exit(1)

    os.makedirs(args.kb_folder, exist_ok=True)
    today = date.today().isoformat()

    print(f"Scanning {args.source_folder}...")
    nodes, top_children = walk_and_collect(args.source_folder)

    print(f"Found {len(nodes)} nodes to import.")

    if args.dry_run:
        for node in nodes:
            depth = "  " if node["children"] else "    "
            content_marker = " [has content]" if node["content"] else ""
            print(f"{depth}{node['slug']} (parent: {node['parent']}){content_marker}")
        print(f"\nRoot children would be: {top_children}")
        return

    # Write all nodes
    written = 0
    for node in nodes:
        write_node(
            args.kb_folder,
            node["slug"], node["title"], node["parent"],
            node["children"], node["content"], today,
        )
        written += 1

    # Update root.md to include top-level children
    root_path = os.path.join(args.kb_folder, "root.md")
    if os.path.exists(root_path):
        # Read existing root
        import yaml
        with open(root_path, "r") as f:
            content = f.read()
        end = content.find("---", 3)
        fm = yaml.safe_load(content[3:end])
        body = content[end + 3:].strip()

        existing_children = fm.get("children") or []
        fm["children"] = existing_children + [c for c in top_children if c not in existing_children]
        fm["modified"] = today

        children_yaml = "\n".join(f'  - "{c}"' for c in fm["children"])
        with open(root_path, "w") as f:
            f.write(f'---\ntitle: "{fm["title"]}"\nparent: null\nchildren:\n{children_yaml}\n')
            f.write(f'created: "{fm["created"]}"\nmodified: "{fm["modified"]}"\n---\n\n{body}\n')

    print(f"Wrote {written} nodes to {args.kb_folder}")
    print(f"Root updated with {len(top_children)} top-level children: {', '.join(top_children)}")


if __name__ == "__main__":
    main()
