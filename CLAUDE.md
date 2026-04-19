# CISSP Knowledge Base

This project is a **knowledge base (KB)** structured as a deep logical tree (mindmap).
All knowledge nodes live as flat `.md` files in the `kb/` folder, linked via YAML frontmatter.

## Project Structure

```
cissp-kb/
├── CLAUDE.md          ← you are here
├── scripts/
│   ├── kb_tree.py     ← visualize tree, show paths
│   ├── kb_check.py    ← validate link consistency
│   └── kb_init.py     ← initialize a new KB
└── kb/
    ├── root.md        ← tree root
    ├── security-and-risk-management.md
    ├── kerberos.md
    └── ...            ← all nodes, flat
```

## Node Format

Every `.md` file in `kb/` follows this format:

```yaml
---
title: "Human-readable title"
parent: "parent-slug"        # null for root only
children:
  - "child-slug-1"
  - "child-slug-2"
created: "YYYY-MM-DD"
modified: "YYYY-MM-DD"
---
```

Filename = slugified title (lowercase, hyphens, no special chars) + `.md`.

## Bidirectional Links — Critical Rule

Parent/child links MUST be consistent in both directions. When creating or moving a node:
1. Set the node's `parent` field
2. Add the node's slug to the parent's `children` list
3. If moving, remove the slug from the old parent's `children` list

After any bulk operation, run: `python scripts/kb_check.py`

## Scripts (all default to `kb/` when no folder argument is given)

### Tree Visualization
```bash
python scripts/kb_tree.py                          # full tree
python scripts/kb_tree.py --depth 3                # limit depth
python scripts/kb_tree.py --root some-node         # subtree from a node
python scripts/kb_tree.py --path-to some-node      # breadcrumb path root → node
python scripts/kb_tree.py --stats                  # node count, depth stats
```

### Consistency Check
```bash
python scripts/kb_check.py                         # report issues
python scripts/kb_check.py --fix                   # auto-fix what's possible
```

### Initialize KB
```bash
python scripts/kb_init.py --title "CISSP Study Notes"
```

## How to Work With This KB

### Importing new content
1. Run `python scripts/kb_tree.py --depth 2` to see where things stand
2. Identify where the new content fits in the tree
3. If a relevant node exists, merge the new knowledge into it (rewrite, don't append)
4. If it's new, create a `.md` file with correct frontmatter and update the parent
5. Run `python scripts/kb_check.py` to verify consistency

### Creating a node
1. Pick a parent
2. Create `kb/my-new-node.md` with frontmatter (`parent`, `children: []`, dates)
3. Add `"my-new-node"` to the parent's `children` list
4. Update the parent's `modified` date

### Deleting a node
1. Decide: reparent children to grandparent, or delete entire subtree
2. Update the parent's `children` list (remove the deleted slug)
3. If reparenting, update each child's `parent` field
4. Delete the `.md` file
5. Run `python scripts/kb_check.py`

### Renaming a node
1. Choose new slug (new filename)
2. Rename the file
3. Update the node's `title` in frontmatter
4. Update parent's `children` (old slug → new slug)
5. Update each child's `parent` (old slug → new slug)
