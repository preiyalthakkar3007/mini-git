# Mini-Git

Mini-Git is a minimal, educational reimplementation of core Git internals built from scratch in Python.  
The project focuses on understanding how Git works internally rather than reproducing Git’s full feature set.

It implements content-addressed storage, staging, commits, history traversal, checkout, and object inspection using the same fundamental ideas as real Git, but in a form that is small enough to understand end-to-end.

---

## Motivation

Git is used everywhere, but its internal model (objects, hashes, staging, commits, HEAD) is often treated as a black box.

This project was built to answer questions such as:
- How does Git store files efficiently?
- What exactly happens during git add?
- What is a commit internally?
- How does checkout reconstruct files from history?

Mini-Git answers these questions by implementing the core mechanisms directly.

---

## High-Level Design

Mini-Git follows Git’s original object model:

- Content-addressed storage  
  Files are stored by the SHA-1 hash of their contents, not by filename.

- Staging area (index)  
  A separate structure records which file versions are staged for the next commit.

- Commits as snapshots  
  Each commit stores metadata and a snapshot mapping file paths to content hashes.

- History via parent pointers  
  Commits form a linked list through parent references.

- HEAD pointer  
  HEAD tracks the currently checked-out commit.

All data is stored locally inside a .mini-git/ directory.

---

## Repository Structure

mini-git/  
├── mini_git.py  
├── sample.txt  
└── .mini-git/  
    ├── objects/  
    ├── commits/  
    ├── index  
    ├── HEAD  
    └── config.json  

---

## Core Concepts Implemented

### Objects (Content-Addressed Storage)

Each file’s contents are hashed using SHA-1.  
The hash becomes the filename inside .mini-git/objects/.

Identical content is stored only once, mirroring Git’s blob object model.

---

### Staging Area (Index)

The index stores mappings of:

    file_path → object_hash

Files are staged independently of commits, allowing precise control over what goes into each commit.

---

### Commits

Each commit contains:
- Commit message
- UTC timestamp
- Parent commit hash
- Snapshot of staged files

Commit hashes are computed from canonical JSON to ensure stability.

After a successful commit:
- HEAD is updated
- The staging index is cleared

---

### History Traversal

Commit history is traversed by following parent pointers starting from HEAD, recreating Git’s log mechanism.

---

### Checkout (Detached HEAD)

Checkout reconstructs the working directory from a commit snapshot by replaying stored objects back into files.

HEAD is moved directly to the selected commit, placing the repository in a detached HEAD state.

---

## Commands

### Initialize a repository

    python mini_git.py init

### Hash a file into the object store

    python mini_git.py hash-object sample.txt

### Stage files

    python mini_git.py add sample.txt

### Commit staged files

    python mini_git.py commit -m "initial commit"

### View commit history

    python mini_git.py log

### Check repository status

    python mini_git.py status

### Checkout a commit

    python mini_git.py checkout <full-commit-hash>

### Read a stored object

    python mini_git.py cat-object <object-hash>

---

## Design Decisions

- SHA-1 hashing is used to mirror classic Git behavior.
- JSON is used for commits and the index for transparency and readability.
- Only full hash matching is supported to prioritize correctness over convenience.
- Branches are intentionally omitted to focus on core mechanics.

---

## Limitations

This project is intentionally minimal:
- No branches or merges
- No diff or conflict detection
- No short-hash resolution
- No remote repositories

---

## What This Project Demonstrates

- Systems-level thinking
- File system manipulation
- Hashing and data integrity
- Version control internals
- Clear separation of working directory, staging area, and commit history
- Clean command-line interface design

---

## Purpose

Mini-Git is not meant to replace Git.  
It exists to demystify Git by rebuilding its core ideas from first principles.

---

## Requirements

- Python 3.10 or newer  
- No external dependencies

    python mini_git.py --help

---

## Author Notes

This project was built incrementally with correctness prioritized over feature count.  
Every command maps directly to a real Git concept, making Mini-Git a compact but faithful model of how Git works internally.
