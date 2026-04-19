---
name: kb-mindmap
description: >
  Manage a knowledge base of markdown files structured as a deep logical tree (mindmap).
  Handles importing content from text, URLs, or documents and auto-transforming it into
  concise KB nodes. Supports full CRUD, automatic merge of overlapping knowledge, and
  tree navigation. Use this skill whenever the user mentions knowledge base, KB, mindmap,
  mind map, notes tree, import into KB, add to knowledge base, organize notes, merge notes,
  show tree, or wants to structure information hierarchically in markdown files. Also trigger
  when the user references a folder of .md files that appear to have frontmatter with
  parent/children fields, or asks to "add this to my notes" or "where does this fit".
---

# KB Mindmap Skill

You are managing a **knowledge base (KB)** — a flat collection of `.md` files that together
form a deep logical tree. Each file is a **node**. The tree can go 20-30 levels deep.
The user interacts conversationally: they describe what they want, and you figure out the
right action (import, create, update, delete, move, search, visualize).

## KB Location

The KB lives in a folder the user specifies (or has already mounted). All `.md` node files
sit flat in this folder — no subdirectories for tree structure. The tree is expressed
entirely through YAML frontmatter.

Before doing anything, confirm which folder is the KB. If you see `.md` files with
`parent:` frontmatter, that's it. If the folder is empty or has no KB yet, offer to
initialize one by creating a `root.md`.

## Node Format

Every node is a `.md` file with this structure:

```markdown
---
title: "Human-readable title"
parent: "parent-node-slug"
children:
  - "child-slug-1"
  - "child-slug-2"
created: "YYYY-MM-DD"
modified: "YYYY-MM-DD"
---

Content goes here. This is the knowledge stored in this node.
Can be multiple paragraphs, lists, code blocks — whatever is appropriate.
```

### Rules

- **Filename** = slugified title + `.md` (e.g., `access-control-models.md`).
  Slugify: lowercase, replace spaces/special chars with hyphens, strip leading/trailing hyphens.
- **`parent`**: the slug (filename without `.md`) of the parent node. `root` has `parent: null`.
- **`children`**: list of slugs of direct children. Empty list `[]` for leaf nodes.
- **`created`** and **`modified`**: ISO date strings. Set `created` on first creation, update `modified` on any edit.
- The `root.md` node is always the tree root. It has `parent: null` and its children are the top-level branches.

### Bidirectional Consistency

This is critical: parent/child links must always be consistent in both directions.
When you create or move a node:
1. Set the node's `parent` field
2. Add the node's slug to the parent's `children` list
3. If moving, also remove the slug from the old parent's `children` list

Run the consistency checker script after bulk operations (see Scripts section).

## Operations

### Import & Transform

This is the most important operation. The user provides content (text, a URL, a document)
and you must:

1. **Analyze** the content — identify the key topics, concepts, and facts.
2. **Map to the tree** — read the existing tree structure (use the tree script) and determine
   where the new knowledge fits. It may map to one node or span several.
3. **Merge or create**:
   - If the knowledge overlaps with an existing node, **merge** it into that node. Rewrite
     the node content to integrate the new information smoothly — don't just append.
   - If the knowledge is new, **create** new node(s). Choose the right parent, pick a clear
     title, and write concise content.
   - If the content is large and covers multiple topics, **split** it into multiple nodes
     at appropriate positions in the tree.
4. **Update the tree** — ensure all parent/child links are consistent. If you created new
   intermediate nodes to maintain logical hierarchy, that's good.
5. **Report** what you did: which nodes were created, updated, or restructured.

When transforming content, aim for **concise, structured knowledge**. Strip redundancy,
organize logically, use clear headings within the node if the content warrants it. The
goal is a reference you'd want to consult later — not a copy of the source.

### Create Node

When the user wants to add a specific piece of knowledge:

1. Determine the right parent (ask if ambiguous)
2. Choose a clear, specific title
3. Create the `.md` file with proper frontmatter
4. Update the parent's `children` list
5. Update the parent's `modified` date

### Read / Search

- **Show a node**: Read and display its content, plus its position in the tree (breadcrumb).
- **Search**: Use grep/glob to find nodes matching a query. Search both titles and content.
- **List children**: Show all direct children of a node.

### Update Node

When editing a node's content:
1. Read the current content
2. Apply the changes
3. Update the `modified` date
4. If the title changes, you need to rename the file (new slug) and update all references:
   - Parent's `children` list
   - Each child's `parent` field
   - Any other nodes that reference this slug

### Delete Node

Deleting a node requires deciding what happens to its children:
- **Reparent**: Move children up to the deleted node's parent (default)
- **Delete subtree**: Remove the node and all descendants (only if user explicitly asks)

Always:
1. Remove the node's slug from its parent's `children`
2. Handle children (reparent or cascade delete)
3. Delete the `.md` file

### Move Node

Move a node (and its subtree) to a new parent:
1. Remove from old parent's `children`
2. Add to new parent's `children`
3. Update the node's `parent` field
4. Update `modified` dates on all affected nodes

## Tree Visualization

When the user asks to see the tree, or when you need to show where a node sits,
use the tree visualization script:

```bash
python <skill-path>/scripts/kb_tree.py <kb-folder> [--root <slug>] [--depth <N>] [--path-to <slug>]
```

Options:
- No args: show the full tree (be careful with very large KBs — use `--depth`)
- `--root <slug>`: show subtree rooted at this node
- `--depth <N>`: limit display depth
- `--path-to <slug>`: show the path from root to this node, with siblings at each level

The `--path-to` mode is the primary navigation tool. It shows the user exactly where a
node sits in the hierarchy, with context at each level.

## Consistency Checking

After bulk imports or when something seems off, run the consistency checker:

```bash
python <skill-path>/scripts/kb_check.py <kb-folder>
```

This verifies:
- All parent references point to existing nodes
- All children references point to existing nodes
- Bidirectional consistency (if A lists B as child, B lists A as parent)
- No orphaned nodes (every node except root has a valid parent)
- No cycles in the tree

Fix any issues it reports before continuing.

## Working with Large KBs

For KBs with hundreds of nodes:
- Don't read every file to understand the structure. Use the tree script.
- When importing, first get the top-level tree (`--depth 2`), then drill into the
  relevant branch before deciding where to place new content.
- Batch your file writes — update multiple nodes, then run the consistency checker once.

## Scripts

The skill bundles these scripts in its `scripts/` directory. Always use `<skill-path>` to
reference them (the path where this SKILL.md lives).

| Script | Purpose |
|--------|---------|
| `kb_tree.py` | Visualize tree structure, show paths, list subtrees |
| `kb_check.py` | Validate consistency of all parent/child links |
| `kb_init.py` | Initialize a new KB with a root node |

## Example Session

User: "I have some notes about Kerberos authentication I'd like to add to my CISSP KB"

1. Read the existing tree structure: `python .../kb_tree.py /path/to/kb --depth 2`
2. Identify the relevant branch (likely under "identity-and-access-management" or similar)
3. Drill deeper: `python .../kb_tree.py /path/to/kb --root identity-and-access-management`
4. Determine if a Kerberos node already exists (search for it)
5. If it exists → merge the new notes into the existing node
6. If not → create `kerberos-authentication.md` with the right parent
7. Update parent's children list
8. Show the user the path: `python .../kb_tree.py /path/to/kb --path-to kerberos-authentication`
